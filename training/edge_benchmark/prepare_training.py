"""Prepare disjoint training/threshold-calibration data for the RF-DETR classifier head."""
import io
import json
import random
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

import pyarrow.parquet as pq
from PIL import Image, ImageOps

from prepare import CACHE, SROIE, TYPES, fetch, receipt_box

TRAIN_BATCHES = {2, 7, 10}
CALIBRATION_BATCH = 4
EXTRA_TYPES = {
    "Magazine paper": ("paper", "paper"), "Tissues": ("paper", "paper"),
    "Other plastic bottle": ("bottle", "plastic"), "Other plastic cup": ("cup", "plastic"),
    "Other plastic wrapper": ("film", "plastic"), "Food Can": ("can", "metal"),
    "Single-use carrier bag": ("bag","plastic"), "Other plastic": ("other plastic","plastic"),
    "Plastic bottle cap": ("cap","plastic"), "Plastic lid": ("cap","plastic"),
}
LABELS = TYPES | EXTRA_TYPES
SHARD = ("https://huggingface.co/datasets/naver-clova-ix/cord-v2/resolve/"
         "7f0115a4b758a71d6473b8d085751692da2fef98/data/train-00000-of-00004-b4aaeceff1d90ecb.parquet")


def main():
    cases = json.loads((CACHE/"cases.json").read_bytes())
    excluded = {c["source"] for c in cases}
    data = json.loads((CACHE/"taco.json").read_bytes())
    cats = {c["id"]:c["name"] for c in data["categories"]}
    anns = defaultdict(list)
    for ann in data["annotations"]:
        anns[ann["image_id"]].append(ann)
    destinations = CACHE/"adapt"
    destinations.mkdir(exist_ok=True)
    def scene(src):
        i, url = src["id"], src["flickr_640_url"]
        batch = int(src["file_name"].split("/")[0].removeprefix("batch_"))
        if not url or url in excluded or batch not in TRAIN_BATCHES | {CALIBRATION_BATCH}:
            return None
        path = f"adapt/taco-{i}.png"
        with Image.open(fetch(url, f"source-taco/{i}.jpg")) as raw:
            im = ImageOps.exif_transpose(raw)
            w, h = src["width"], src["height"]
            if abs(im.width/im.height/(w/h)-1) > 0.015:
                im = raw
            if abs(im.width/im.height/(w/h)-1) > 0.015:
                raise ValueError(f"TACO orientation {i}")
            im.convert("RGB").save(CACHE/path)
        gt = []
        for a in anns[i]:
            obj, mat = LABELS.get(cats[a["category_id"]], ("other","other"))
            x, y, bw, bh = a["bbox"]
            gt.append(dict(obj=obj,mat=mat,box=[x/w,y/h,(x+bw)/w,(y+bh)/h]))
        return dict(id=f"taco-{i}", path=path, gt=gt, batch=batch,
                    split="cal" if batch == CALIBRATION_BATCH else "train")
    with ThreadPoolExecutor(8) as pool:
        rows = [r for r in pool.map(scene, data["images"]) if r is not None]

    source = pq.ParquetFile(fetch(SHARD,"cord-train.parquet"))
    sample = next(source.iter_batches(batch_size=48, columns=["image","ground_truth"])).to_pylist()
    for i, row in enumerate(sample):
        gt = json.loads(row["ground_truth"])
        assert gt["meta"]["split"] == "train"
        path = f"adapt/cord-train-{i}.png"
        with Image.open(io.BytesIO(row["image"]["bytes"])) as raw:
            w, h = raw.size
            im = raw.convert("RGB")
            im.thumbnail((640,640), Image.Resampling.LANCZOS)
            im.save(CACHE/path)
        rows.append(dict(id=f"cord-train-{i}", path=path, split="train" if i<40 else "cal",
                         gt=[dict(obj="receipt", mat="paper", box=receipt_box(gt,w,h))]))

    # Train the same label at a second scale, keeping all original background labels.
    rng = random.Random(901)
    for split, first, count in [("train",32,36), ("cal",80,8)]:
        scenes = [r for r in rows if r["id"].startswith("taco-") and r["split"] == split]
        for n, base in enumerate(rng.sample(scenes,count),first):
            with Image.open(CACHE/base["path"]) as bg, Image.open(fetch(SROIE+f"{n:03}.jpg",f"source-receipts/{n}.jpg")) as raw:
                w, h = bg.size
                receipt = raw.convert("RGB")
                receipt.thumbnail((round(w*rng.uniform(.17,.48)),round(h*rng.uniform(.30,.75))))
                rw, rh = receipt.size
                x, y = rng.randrange(w-rw+1), rng.randrange(h-rh+1)
                box = [x/w,y/h,(x+rw)/w,(y+rh)/h]
                im = bg.copy()
                im.paste(receipt,(x,y))
                path = f"adapt/paste-{n}.png"
                im.save(CACHE/path)
            # Drop labels covered by the pasted scan.
            remaining = [g for g in base["gt"] if g["box"][2]<=box[0] or g["box"][0]>=box[2]
                         or g["box"][3]<=box[1] or g["box"][1]>=box[3]]
            rows.append(dict(id=f"paste-{n}",path=path,split=split,
                             gt=remaining+[dict(obj="receipt",mat="paper",box=box)]))
    (CACHE/"adapt.json").write_text(json.dumps(rows,indent=2))
    print({k:sum(r["split"]==k for r in rows) for k in ("train","cal")})


if __name__ == "__main__":
    main()
