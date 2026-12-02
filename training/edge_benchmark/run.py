"""Offline, single-process CPU benchmark. Images enter the timed section as decoded RGB."""
import argparse
import json
import os
import platform
import sys
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image
if __package__:
    from .vocabulary import QUERIES
else:
    from vocabulary import QUERIES

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "training/data/raw/edge-bench"
MODELS = ("baseline", "waste", "bower", "rf", "owl", "world", "adapted")


def iou(a, b):
    w = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    intersection = w*h
    area = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1])
    return intersection / max(area-intersection, 1e-12)


def suppress(rows):
    kept = []
    for row in sorted(rows, key=lambda x: -x["score"]):
        if all(iou(row["box"], k["box"]) <= 0.5 for k in kept):
            kept.append(row)
    return kept


def as_tensor(arr):
    return np.ascontiguousarray(arr.transpose(2, 0, 1)[None], dtype=np.float32)


def prediction(box, score, obj, mat, **extra):
    return dict(box=np.clip(box, 0, 1).tolist(), score=float(score), obj=obj, mat=mat, **extra)


def corners(xywh):
    center, size = xywh[:2], xywh[2:] / 2
    return np.concatenate([center-size, center+size])


def predictor(key, *, model_path=None):
    opts = ort.SessionOptions()
    opts.intra_op_num_threads, opts.inter_op_num_threads = 2, 1
    model_path = model_path if model_path is not None else CACHE / (key + ".onnx")
    session = ort.InferenceSession(str(model_path), opts, providers=["CPUExecutionProvider"])
    inp = session.get_inputs()[0].name
    if key == "baseline":
        def baseline(im):
            w, h = im.size
            side = int(min(w,h)*0.75)
            x, y = (w-side)//2, (h-side)//2
            im = im.crop((x,y,x+side,y+side)).resize((128,128), Image.Resampling.BICUBIC)
            scores = session.run(None, {inp: as_tensor(np.asarray(im))})[0][0]
            return dict(zip(("paper","plastic","empty"), map(float, scores)))
        return baseline
    if key in ("waste", "bower", "world"):
        size = int(session.get_inputs()[0].shape[-1])
        labels = json.loads((CACHE/"bower-labels.json").read_bytes()) if key == "bower" else None
        bower_objects = {"Bottle":"bottle", "Paper Product":"paper", "Can/Tin/Cylinder":"can",
                         "Cup/Tub/Bowl/Bucket":"cup"}
        def yolo(im):
            w, h = im.size
            scale = size / max(w,h)
            width, height = round(w*scale), round(h*scale)
            left, top = (size-width)//2, (size-height)//2
            canvas = Image.new("RGB", (size,size), (114,114,114))
            canvas.paste(im.resize((width,height), Image.Resampling.BILINEAR), (left,top))
            data = as_tensor(np.asarray(canvas)) / 255
            out = session.run(None, {inp:data})[0][0].T
            rows = []
            if labels:
                n = len(labels["0"])
                objects, materials = out[:,4:4+n], out[:,4+n:]
                scores = np.minimum(objects.max(1), materials.max(1))
            else:
                scores = out[:,4:].max(1)
            for idx in np.flatnonzero(scores >= (0.10 if key == "world" else 0.25)):
                row = out[idx]
                box = (corners(row[:4]) - [left,top,left,top]) / [width,height,width,height]
                if labels:
                    obj = labels["0"][str(objects[idx].argmax())]
                    mat = labels["1"][str(materials[idx].argmax())]
                    if mat.startswith("Plastic"):
                        coarse = "plastic"
                    elif mat in ("Fiber - Cardboard / Paper Packaging", "Fiber - Paper"):
                        coarse = "paper"
                    elif mat.startswith("Glass"):
                        coarse = "glass"
                    else:
                        coarse = mat.lower()
                    rows.append(prediction(box, scores[idx], bower_objects.get(obj,obj),
                                           coarse, raw_object=obj, raw_material=mat))
                elif key == "world":
                    _, obj, mat = QUERIES[row[4:].argmax()]
                    rows.append(prediction(box, scores[idx], obj, mat))
                else:
                    mat = ("garbage_pile","plastic","paper","metal","biodegradable")[row[4:].argmax()]
                    rows.append(prediction(box, scores[idx], None, mat))
            return suppress(rows)
        return yolo
    if key == "owl":
        from tokenizers import Tokenizer
        tok = Tokenizer.from_file(str(CACHE/"tokenizer.json"))
        tok.enable_padding(length=16, pad_id=0, pad_token="!")
        enc = tok.encode_batch([q[0] for q in QUERIES])
        text = {"input_ids":np.array([q.ids for q in enc], dtype=np.int64),
                "attention_mask":np.array([q.attention_mask for q in enc], dtype=np.int64)}
        size, resample, threshold = 768, Image.Resampling.BICUBIC, 0.10
        mean = [0.48145466,0.4578275,0.40821073]
        std = [0.26862954,0.26130258,0.27577711]
    else:
        text = {}
        size, resample, threshold = 384, Image.Resampling.BILINEAR, 0.30
        if key == "adapted":
            head = json.loads(Path(__file__).with_name("rf_waste_labels.json").read_bytes())
            threshold = head["threshold"]
        else:
            rf_names = json.loads((CACHE/"rf-labels.json").read_bytes())["id2label"]
        # Match the author's RF-DETR input normalization for the bare patch projection.
        mean, std = [0.485,0.456,0.406], [0.229,0.224,0.225]
    mean, std = np.array(mean, np.float32), np.array(std, np.float32)
    def transformer(im):
        data = np.asarray(im.resize((size,size), resample), dtype=np.float32) / 255
        logits, boxes = session.run(["logits","pred_boxes"], dict(pixel_values=as_tensor((data-mean)/std), **text))
        classes = logits[0].argmax(1)
        if key == "adapted":
            scores = 1/np.exp(logits[0]-logits[0].max(1,keepdims=True)).sum(1)
        else:
            scores = 1/(1+np.exp(-np.clip(logits[0].max(1), -50, 50)))
        rows = []
        for idx in np.flatnonzero(scores >= threshold):
            cls = classes[idx]
            if key == "owl":
                _, obj, mat = QUERIES[cls]
            elif key == "adapted":
                label = head["classes"][cls]
                if label in ("other|other","background"):
                    continue
                obj, mat = label.split("|")
            else:
                obj, mat = rf_names.get(str(cls), "unknown"), None
            rows.append(prediction(corners(boxes[0,idx]), scores[idx], obj, mat))
        return rows if key == "rf" else suppress(rows)
    return transformer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=MODELS)
    parser.add_argument("--image", type=Path, help="Run offline recognition on one local image (normalized xyxy boxes)")
    parser.add_argument("--cord", action="store_true", help="Evaluate the separate real receipt cohort")
    args = parser.parse_args()
    if args.image:
        from PIL import ImageOps
        predict = predictor(args.model)
        with Image.open(args.image) as image:
            print(json.dumps(predict(ImageOps.exif_transpose(image).convert("RGB")), indent=2))
        return
    if sys.platform != "linux":
        parser.error("The resource-limited benchmark requires Linux. Use --image to analyze a photo.")
    import resource

    cases = json.loads((CACHE/("cord.json" if args.cord else "cases.json")).read_bytes())
    cgroup = Path("/sys/fs/cgroup") / Path("/proc/self/cgroup").read_text().split("::")[-1].strip().lstrip("/")
    limits = {f:(cgroup/f).read_text().strip() for f in ("memory.max","memory.swap.max")}
    network = sorted(n.name for n in Path("/sys/class/net").iterdir())
    if limits != {"memory.max":str(3*2**30), "memory.swap.max":"0"} or len(os.sched_getaffinity(0)) != 2 or network != ["lo"]:
        raise RuntimeError(f"Check benchmark isolation: {limits}, CPUs={os.sched_getaffinity(0)}, net={network}")
    predict = predictor(args.model)
    with Image.open(CACHE/cases[0]["path"]) as warm:
        for _ in range(3):
            predict(warm)
    ms, results = [], {}
    for case in cases:
        with Image.open(CACHE/case["path"]) as image:
            rgb = image.convert("RGB")
        start = time.perf_counter()
        results[case["id"]] = predict(rgb)
        ms.append((time.perf_counter()-start)*1000)
    perf = dict(p50_ms=float(np.median(ms)), p95_ms=float(np.percentile(ms,95)),
                peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
                frames=len(ms), weights_mib=(CACHE/(args.model+".onnx")).stat().st_size/2**20)
    checks = {}
    if args.model == "baseline" and not args.cord:
        for label in ("paper","plastic","empty"):
            with Image.open(ROOT/"validation_set"/(label+".jpg")) as im:
                checks[label] = predict(im.convert("RGB"))
    env = dict(system=platform.platform(), cpu_affinity=sorted(os.sched_getaffinity(0)),
               cgroup=limits, network=network, ort=ort.__version__)
    suffix = "-cord.json" if args.cord else "-run.json"
    (CACHE/(args.model+suffix)).write_text(json.dumps(dict(model=args.model,environment=env,
             perf=perf, predictions=results, baseline_check=checks, ms=ms), indent=2))
    print(args.model, perf, limits, network, flush=True)


if __name__ == "__main__":
    main()
