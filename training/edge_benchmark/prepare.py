"""Prepare pinned public assets. Only this preparation step needs a connection."""
import hashlib
import json
import random
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "training/data/raw/edge-bench"
TACO = "https://raw.githubusercontent.com/pedropro/TACO/70479ad9adc3da971a8ae75ac97eb1026910eec7/data/annotations.json"
SROIE = "https://raw.githubusercontent.com/zzzDavid/ICDAR-2019-SROIE/27be4271b251c256f695acbade9a801bffe85994/data/img/"
OWL = "https://huggingface.co/Xenova/owlvit-base-patch32/resolve/b75f4e52949639c3bb0b96546ea4149482f6e7ef/"
RF = "https://huggingface.co/onnx-community/rfdetr_nano-ONNX/resolve/eae21cee0687a91bcf9fa071605c48d7705d2d91/"
YOLO = "https://huggingface.co/avgsoyam/yolo-garbage-detector-onnx/resolve/39628ccb43e341cad22f4893993965538ebd46b9/"

# Restrict the natural-scene benchmark to unambiguous labels.
TYPES = {
    "Normal paper": ("paper", "paper"), "Wrapping paper": ("paper", "paper"),
    "Paper bag": ("bag", "paper"), "Paper cup": ("cup", "paper"),
    "Clear plastic bottle": ("bottle", "plastic"), "Plastic film": ("film", "plastic"),
    "Disposable plastic cup": ("cup", "plastic"), "Glass bottle": ("bottle", "glass"),
    "Drink can": ("can", "metal"),
}
COUNTS = [6, 3, 3, 6, 6, 6, 6, 6, 6]


def fetch(url, name, sha=None):
    dest = CACHE / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        response = requests.get(url, timeout=90)
        response.raise_for_status()
        tmp = dest.with_suffix(dest.suffix + ".part")
        tmp.write_bytes(response.content)
        tmp.replace(dest)
    if sha and hashlib.sha256(dest.read_bytes()).hexdigest() != sha:
        raise ValueError(f"Unexpected digest for {dest}")
    return dest


def receipt_box(gt, w, h):
    roi = gt["roi"]
    if not roi:
        return [0,0,1,1]
    xs = [roi[f"x{n}"]/w for n in range(1,5)]
    ys = [roi[f"y{n}"]/h for n in range(1,5)]
    return [max(0,min(xs)), max(0,min(ys)), min(1,max(xs)), min(1,max(ys))]


def prepare_receipts():
    dataset = "naver-clova-ix/cord-v2"
    revision = "7f0115a4b758a71d6473b8d085751692da2fef98"
    response = requests.get("https://datasets-server.huggingface.co/rows",
                            params=dict(dataset=dataset, config="default", split="test", offset=0,
                                        length=12, revision=revision), timeout=45)
    response.raise_for_status()
    if response.headers.get("X-Revision", revision) != revision:
        raise ValueError("Unexpected CORD revision")

    def receipt(item):
        i, row = item["row_idx"], item["row"]
        gt = json.loads(row["ground_truth"])
        src = fetch(row["image"]["src"], f"source-cord/{i}.img")
        name = f"images/cord-{i}.png"
        with Image.open(src) as raw:
            w, h = raw.size
            assert (w, h) == (gt["meta"]["image_size"]["width"], gt["meta"]["image_size"]["height"])
            im = raw.convert("RGB")
            im.thumbnail((640,640), Image.Resampling.LANCZOS)
            im.save(CACHE / name)
        box = receipt_box(gt, w, h)
        return dict(id=f"cord-{i}", path=name, group="CORD-test",
                    gt=[dict(obj="receipt", mat="paper", box=box)],
                    source=f"{dataset}@{revision}/test/{i}")
    with ThreadPoolExecutor(4) as pool:
        return list(pool.map(receipt, response.json()["rows"]))


def main():
    assets = [
        (OWL + "onnx/model_quantized.onnx", "owl.onnx", "06af49bd5db977936bcddad2b45d0031072673517579d15b8cb42bf015a94156"),
        (OWL + "tokenizer.json", "tokenizer.json"),
        (RF + "onnx/model.onnx", "rf.onnx", "9cbac6b11ce34a03034e4d5a24cfac5f18632fd6761d1311dd640232088d7fee"),
        (RF + "config.json", "rf-labels.json"),
        (YOLO + "best.onnx", "waste.onnx", "deecb3f48ce9265aef58883a6a2a55a8eb2275ae6189d425b7707dbb4bc0cb5c"),
        ("https://huggingface.co/BowerApp/bowie-yolov8-multihead-trash-detection/resolve/"
         "0a671f60878aec90d181ca455bc8080303d55ef3/yolov8m_object_material_best.pt",
         "bower.pt", "991a827c81d30627cd5504e40fb967499cb844c8f24fb686fd5dada9af506dac"),
        ("https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8s-worldv2.pt",
         "world.pt", "9b2c17ab6124a913e9b3a5c170617920d91b0f01111a8479da69f00e2cf27792"),
    ]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda a: fetch(*a), assets))
    data = json.loads(fetch(TACO, "taco.json").read_bytes())
    images = {i["id"]: i for i in data["images"]}
    names = {c["id"]: c["name"] for c in data["categories"]}
    groups = defaultdict(list)
    for ann in data["annotations"]:
        groups[ann["image_id"]].append((names[ann["category_id"]], ann["bbox"]))
    rng = random.Random(42)
    singles = defaultdict(list)
    multiple = []
    for i, entries in sorted(groups.items()):
        if len(entries) == 1:
            singles[entries[0][0]].append(i)
        elif all(name in TYPES for name, _ in entries):
            multiple.append(i)
    ids = []
    for name, count in zip(TYPES, COUNTS):
        ids.extend(rng.sample(singles[name], count))
    ids += rng.sample(multiple, 12)

    def scene(i):
        src = images[i]
        url = src["flickr_640_url"] or src["flickr_url"]
        path = CACHE / f"images/taco-{i}.png"
        with Image.open(fetch(url, f"source-taco/{i}.jpg")) as raw:
            im = ImageOps.exif_transpose(raw)
            aspect = src["width"] / src["height"]
            if abs(im.width / im.height / aspect - 1) > 0.015:
                im = raw
            if abs(im.width / im.height / aspect - 1) > 0.015:
                raise ValueError(f"Unexpected aspect for image {i}")
            im = im.convert("RGB")
            im.thumbnail((640, 640), Image.Resampling.LANCZOS)
            path.parent.mkdir(exist_ok=True)
            im.save(path)
        boxes = []
        for name, (x, y, bw, bh) in groups[i]:
            xyxy = [x/src["width"], y/src["height"], (x+bw)/src["width"], (y+bh)/src["height"]]
            obj, mat = TYPES.get(name, ("other", "other"))
            boxes.append(dict(obj=obj, mat=mat, box=xyxy, category=name))
        return dict(id=f"taco-{i}", path=str(path.relative_to(CACHE).as_posix()),
                    group="TACO", gt=boxes, source=url)

    with ThreadPoolExecutor(8) as pool:
        cases = list(pool.map(scene, ids))

    # Six separate backgrounds. Use a margin without any annotated litter.
    remaining = sorted(set(singles["Drink can"]) - set(ids))
    for n, i in enumerate(rng.sample(remaining, 6)):
        base = scene(i)
        x1, y1, x2, y2 = base["gt"][0]["box"]
        margins = [(0, 0, x1, 1), (x2, 0, 1, 1), (0, 0, 1, y1), (0, y2, 1, 1)]
        with Image.open(CACHE / base["path"]) as im:
            w, h = im.size
            coords = max(margins, key=lambda b: min((b[2]-b[0])*w, (b[3]-b[1])*h))
            crop = im.crop(tuple(round(v*s) for v, s in zip(coords, (w,h,w,h))))
            bg = ImageOps.fit(crop.convert("RGB"), (640, 480))
        fname = f"images/background-{n}.png"
        bg.save(CACHE / fname)
        cases.append(dict(id=f"bg-{n}", path=fname, group="background", gt=[], source=base["source"]))
        receipt_url = SROIE + f"{n:03}.jpg"
        with Image.open(fetch(receipt_url, f"source-receipts/{n}.jpg")) as im:
            receipt = im.convert("RGB")
            receipt.thumbnail((230, 220 + 38*(n % 3)), Image.Resampling.LANCZOS)
        rw, rh = receipt.size
        x = (35, 285, 460-rw//2)[n % 3]
        y = 30 if n % 2 == 0 else 435-rh
        bg.paste(receipt, (x, y))
        name = f"images/receipt-{n}.png"
        bg.save(CACHE / name)
        box = [x/640, y/480, (x+rw)/640, (y+rh)/480]
        cases.append(dict(id=f"receipt-{n}", path=name, group="SROIE-composite",
                          gt=[dict(obj="receipt", mat="paper", box=box)], source=receipt_url))
    (CACHE / "cases.json").write_text(json.dumps(cases, indent=2))
    receipts = prepare_receipts()
    (CACHE / "cord.json").write_text(json.dumps(receipts, indent=2))
    print(f"{len(cases)} scenes and {len(receipts)} receipt photos in {CACHE}")


if __name__ == "__main__":
    main()
