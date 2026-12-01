"""Summarize frame classification and one-to-one detection matches at IoU 0.50."""
import hashlib
import json
from collections import Counter
from pathlib import Path

from run import CACHE, MODELS, iou


def measure(cases, predictions, field, labels):
    gt_count = Counter()
    pred_count = Counter()
    matched = Counter()
    for case in cases:
        truth = [g for g in case["gt"] if g[field] in labels]
        gt_count.update(g[field] for g in truth)
        used = set()
        for det in sorted(predictions[case["id"]], key=lambda d: -d["score"]):
            label = det[field]
            if label not in labels:
                continue
            pred_count[label] += 1
            choices = [(iou(det["box"], g["box"]), j) for j, g in enumerate(truth)
                       if j not in used and g[field] == label]
            overlap, idx = max(choices, default=(0, -1))
            if overlap >= 0.5:
                matched[label] += 1
                used.add(idx)
    def counts(gt, pred, tp):
        return dict(gt=gt, tp=tp, fp=pred-tp, fn=gt-tp,
                    precision=round(tp/pred, 4) if pred else None,
                    recall=round(tp/gt, 4) if gt else None)
    result = {k:counts(gt_count[k], pred_count[k], matched[k]) for k in labels}
    result["micro"] = counts(gt_count.total(), pred_count.total(), matched.total())
    return result


def main():
    cases = json.loads((CACHE/"cases.json").read_bytes())
    photos = json.loads((CACHE/"cord.json").read_bytes())
    taco = [c for c in cases if c["group"] == "TACO"]
    composites = [c for c in cases if c["group"] == "SROIE-composite"]
    backgrounds = [c for c in cases if c["group"] == "background"]
    batches = {f"taco-{im['id']}":int(im["file_name"].split("/")[0].removeprefix("batch_"))
               for im in json.loads((CACHE/"taco.json").read_bytes())["images"]}
    head = json.loads(Path(__file__).with_name("rf_waste_labels.json").read_bytes())
    excluded = set(head["training_batches"]) | {head["calibration_batch"]}
    heldout = [c for c in taco if batches[c["id"]] not in excluded]
    out = {}
    for model in MODELS:
        run = json.loads((CACHE/(model+"-run.json")).read_bytes())
        cord = json.loads((CACHE/(model+"-cord.json")).read_bytes())
        pred, real_pred = run["predictions"], cord["predictions"]
        assert set(pred) == {c["id"] for c in cases} and set(real_pred) == {c["id"] for c in photos}
        out[model] = m = dict(perf=run["perf"], env=run["environment"],
                              sha256=hashlib.sha256((CACHE/(model+".onnx")).read_bytes()).hexdigest())
        if model == "baseline":
            def label(case, results, threshold):
                p = results[case["id"]]
                k = max(p, key=p.get)
                return k if p[k] >= threshold else None
            single = [c for c in taco if len(c["gt"]) == 1 and c["gt"][0]["mat"] in ("paper","plastic")]
            neg = [c for c in taco if all(g["mat"] not in ("paper","plastic") for g in c["gt"])]
            m["image_classification"] = dict(single_target_frames=len(single),
                correct_top1=sum(label(c,pred,0) == c["gt"][0]["mat"] for c in single),
                correct_at_080=sum(label(c,pred,.8) == c["gt"][0]["mat"] for c in single),
                no_target_taco_frames=len(neg),
                false_accept_taco=sum(label(c,pred,.8) in ("paper","plastic") for c in neg),
                false_accept_background=sum(label(c,pred,.8) in ("paper","plastic") for c in backgrounds),
                cord_paper_at_080=sum(label(c,real_pred,.8) == "paper" for c in photos))
            m["validation_set"] = run["baseline_check"]
            continue
        if model != "rf":
            m["taco_material"] = measure(taco,pred,"mat",["paper","plastic"])
            m["heldout_material"] = measure(heldout,pred,"mat",["paper","plastic"])
        if model != "waste":
            m["taco_object"] = measure(taco,pred,"obj",["bottle","cup"])
        m["target_false_alarms_on_6_backgrounds"] = (
            sum(any(d["mat"] in ("paper","plastic") for d in pred[c["id"]]) for c in backgrounds)
            if model != "rf" else None)
        m["false_receipt_on_60_taco"] = sum(any(d["obj"] == "receipt" for d in pred[c["id"]]) for c in taco)
        for name, group, results in [("composite",composites,pred), ("cord",photos,real_pred)]:
            if model in ("owl", "world", "adapted"):
                m[name+"_receipt"] = measure(group,results,"obj",["receipt"])["micro"]
                # Each receipt photo/composite has one annotated item. Diagnostic for
                # the highest-scoring box only, in addition to the unrestricted metric.
                best = {c["id"]:sorted(results[c["id"]],key=lambda d:-d["score"])[:1] for c in group}
                m[name+"_receipt_top1"] = measure(group,best,"obj",["receipt"])["micro"]
            if model != "rf":
                m[name+"_paper"] = measure(group,results,"mat",["paper"])["micro"]
    summary = dict(taco_images=len(taco), taco_instances=sum(len(c["gt"]) for c in taco),
                   taco_image_ids=[c["id"] for c in taco], background_images=len(backgrounds),
                   composite_images=len(composites), cord_images=len(photos),
                   heldout_taco_images=len(heldout), heldout_taco_instances=sum(len(c["gt"]) for c in heldout),
                   excluded_batch_ids=sorted(excluded), models=out)
    path = Path(__file__).with_name("results.json")
    path.write_text(json.dumps(summary, indent=2) + "\n")
    print(path)


if __name__ == "__main__":
    main()
