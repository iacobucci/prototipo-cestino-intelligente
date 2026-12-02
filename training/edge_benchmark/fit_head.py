"""Fit a linear classifier on frozen RF-DETR queries or rebuild the deployable ONNX."""
import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper
import onnxruntime as ort
from PIL import Image

from run import CACHE, as_tensor, corners, prediction, suppress
from score import measure

HERE = Path(__file__).resolve().parent
HEAD = HERE/"rf_waste_head.npz"


def graph():
    model = onnx.load(CACHE/"rf.onnx")
    nodes = {out:n for n in model.graph.node for out in n.output}
    bias = nodes["logits"]
    matmul = nodes[bias.input[1]]
    assert bias.op_type == "Add" and matmul.op_type == "MatMul"
    return model, bias, matmul


def export():
    model, bias, matmul = graph()
    with np.load(HEAD,allow_pickle=False) as head:
        weights, intercept = head["weights"], head["bias"]
        old_inputs = {bias.input[0], matmul.input[1]}
        model.graph.initializer.extend([numpy_helper.from_array(weights,"waste_w"),
                                        numpy_helper.from_array(intercept,"waste_b")])
        bias.input[0], matmul.input[1] = "waste_b", "waste_w"
        used = {name for node in model.graph.node for name in node.input}
        for item in list(model.graph.initializer):
            if item.name in old_inputs - used:
                model.graph.initializer.remove(item)
        for info in list(model.graph.output) + list(model.graph.value_info):
            if info.name in ("logits",matmul.output[0]):
                info.type.tensor_type.shape.dim[-1].dim_value = len(intercept)
    onnx.checker.check_model(model)
    onnx.save(model,CACHE/"adapted.onnx")


def overlaps(boxes, targets):
    a, b = boxes[:,None,:], targets[None,:,:]
    inter = np.maximum(0,np.minimum(a[...,2:],b[...,2:])-np.maximum(a[...,:2],b[...,:2])).prod(-1)
    area = (a[...,2:]-a[...,:2]).prod(-1)+(b[...,2:]-b[...,:2]).prod(-1)
    return inter / np.maximum(1e-8,area-inter)


def fit():
    from sklearn.linear_model import LogisticRegression
    data = json.loads((CACHE/"adapt.json").read_bytes())
    model, _, matmul = graph()
    feat = matmul.input[0]
    model.graph.output.append(helper.make_tensor_value_info(feat,TensorProto.FLOAT,[1,300,256]))
    opts = ort.SessionOptions()
    opts.intra_op_num_threads, opts.inter_op_num_threads = 4, 1
    session = ort.InferenceSession(model.SerializeToString(),opts,providers=["CPUExecutionProvider"])
    rng = np.random.default_rng(42)
    features, labels, calibrate = [], [], []
    mean = np.array([.485,.456,.406],np.float32)
    std = np.array([.229,.224,.225],np.float32)
    for row in data:
        with Image.open(CACHE/row["path"]) as im:
            rgb = np.asarray(im.convert("RGB").resize((384,384),Image.Resampling.BILINEAR),dtype=np.float32)
        emb, out, coco = session.run([feat,"pred_boxes","logits"],{"pixel_values":as_tensor((rgb/255-mean)/std)})
        boxes = np.clip(np.array([corners(b) for b in out[0]]),0,1)
        if row["split"] == "cal":
            calibrate.append((row,emb[0],boxes))
            continue
        gt = row["gt"]
        ids = np.array([g["obj"]+"|"+g["mat"] for g in gt])
        ious = overlaps(boxes,np.array([g["box"] for g in gt]))
        closest = ious.argmax(1)
        # Up to four matching queries per instance, plus hard and random background queries.
        for k, label in enumerate(ids):
            candidates = np.flatnonzero((closest == k) & (ious[:,k] >= .45))
            for idx in candidates[np.argsort(ious[candidates,k])[-4:]]:
                features.append(emb[0,idx])
                labels.append(label)
        bg = np.flatnonzero(ious.max(1)<.20)
        hard = bg[np.argsort(coco[0,bg].max(1))[-16:]]
        for idx in np.union1d(hard,rng.choice(bg,min(len(bg),16),replace=False)):
            features.append(emb[0,idx])
            labels.append("background")
    counts = Counter(labels)
    weight = {k:(max(counts.values())/v)**.35 for k,v in counts.items()}
    classifier = LogisticRegression(C=.05,class_weight=weight,max_iter=2000)
    classifier.fit(features,labels)
    classes = list(classifier.classes_)
    trial = {t:{} for t in (.15,.25,.35,.45,.55,.65,.75,.85)}
    for row,emb,boxes in calibrate:
        probs = classifier.predict_proba(emb)
        rows = []
        for i,k in enumerate(probs.argmax(1)):
            if classes[k] in ("other|other","background") or probs[i,k] < min(trial):
                continue
            obj,mat = classes[k].split("|")
            rows.append(prediction(boxes[i],probs[i,k],obj,mat))
        keep = suppress(rows)
        for t, predictions in trial.items():
            predictions[row["id"]] = [d for d in keep if d["score"] >= t]
    cal_cases = [row for row,_,_ in calibrate]
    def f1(predictions):
        m = measure(cal_cases,predictions,"mat",["paper","plastic"])["micro"]
        return 2*m["tp"] / max(1,2*m["tp"]+m["fp"]+m["fn"])
    scores = {t:f1(p) for t,p in trial.items()}
    threshold = max(scores,key=scores.get)
    np.savez(HEAD,weights=classifier.coef_.T.astype(np.float32),bias=classifier.intercept_.astype(np.float32))
    metadata = dict(classes=classes,threshold=threshold,calibration_f1=scores,queries=counts,
                    images={k:sum(r["split"]==k for r in data) for k in ("train","cal")},
                    training_batches=[2,7,10], calibration_batch=4,
                    solver_iterations=int(classifier.n_iter_.max()))
    (HERE/"rf_waste_labels.json").write_text(json.dumps(metadata,indent=2)+"\n")
    export()
    print(metadata,flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export-only",action="store_true")
    if parser.parse_args().export_only:
        export()
    else:
        fit()
