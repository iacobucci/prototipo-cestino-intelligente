#!/usr/bin/env python3
"""
Dataset Preparation for Smart Trash Can (Cestino Intelligente).
Extracts 'paper' and 'plastic' classes from the TrashNet dataset
and creates Train / Validation / Test splits (80% / 10% / 10%).
Dataset source: https://huggingface.co/datasets/garythung/trashnet
"""

import os
import sys
import shutil
import random
import urllib.request
import zipfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
SPLIT_DIR = DATA_DIR / "split"

CLASSES = ["paper", "plastic"]
SPLIT_RATIOS = {"train": 0.80, "val": 0.10, "test": 0.10}
RANDOM_SEED = 42

LOCAL_CANDIDATES = [
    Path("/home/valerio/source/arduino/esp32-bin/dataset/data/raw/dataset-resized"),
    RAW_DIR / "dataset-resized",
]

TRASHNET_ZIP_URL = "https://github.com/garythung/trashnet/raw/master/data/dataset-resized.zip"


def ensure_raw_dataset():
    """Locate existing dataset or download and extract it."""
    for cand in LOCAL_CANDIDATES:
        if cand.exists() and all((cand / cls).exists() for cls in CLASSES):
            print(f"[+] Found existing TrashNet data at: {cand}")
            return cand

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    zip_dest = RAW_DIR / "dataset-resized.zip"

    if not zip_dest.exists():
        print(f"[*] Downloading TrashNet dataset from: {TRASHNET_ZIP_URL}")
        try:
            urllib.request.urlretrieve(TRASHNET_ZIP_URL, zip_dest)
            print("[+] Download complete.")
        except Exception as e:
            print(f"[-] Download failed: {e}")
            print("[!] Please check internet connection or manually place dataset-resized into data/raw/")
            sys.exit(1)

    print("[*] Extracting dataset-resized.zip...")
    with zipfile.ZipFile(zip_dest, "r") as z:
        z.extractall(RAW_DIR)

    extracted_dir = RAW_DIR / "dataset-resized"
    if extracted_dir.exists():
        return extracted_dir

    raise FileNotFoundError(f"Could not find extracted dataset in {RAW_DIR}")


def split_dataset(source_dir: Path):
    """Create train/val/test splits for the target classes."""
    random.seed(RANDOM_SEED)

    for split in ["train", "val", "test"]:
        for cls in CLASSES:
            (SPLIT_DIR / split / cls).mkdir(parents=True, exist_ok=True)

    summary = {cls: {"train": 0, "val": 0, "test": 0, "total": 0} for cls in CLASSES}

    for cls in CLASSES:
        cls_dir = source_dir / cls
        if not cls_dir.exists():
            print(f"[-] Class folder not found: {cls_dir}")
            continue

        images = sorted([
            f for f in cls_dir.iterdir()
            if f.is_file() and f.suffix.lower() in [".jpg", ".jpeg", ".png"]
        ])
        random.shuffle(images)

        n_total = len(images)
        n_train = int(n_total * SPLIT_RATIOS["train"])
        n_val = int(n_total * SPLIT_RATIOS["val"])
        n_test = n_total - n_train - n_val

        splits = {
            "train": images[:n_train],
            "val": images[n_train:n_train + n_val],
            "test": images[n_train + n_val:]
        }

        for split_name, file_list in splits.items():
            for src_file in file_list:
                dest = SPLIT_DIR / split_name / cls / src_file.name
                if not dest.exists():
                    shutil.copy2(src_file, dest)
            summary[cls][split_name] = len(file_list)
        summary[cls]["total"] = n_total

    print("\n" + "=" * 55)
    print("Dataset Split Summary (Seed: {})".format(RANDOM_SEED))
    print("=" * 55)
    print(f"{'Class':<12} | {'Train (80%)':<12} | {'Val (10%)':<10} | {'Test (10%)':<10} | {'Total':<8}")
    print("-" * 55)
    for cls in CLASSES:
        s = summary[cls]
        print(f"{cls:<12} | {s['train']:<12} | {s['val']:<10} | {s['test']:<10} | {s['total']:<8}")
    print("=" * 55)
    print(f"[+] Splits saved in: {SPLIT_DIR}\n")


def main():
    print("[*] Preparing TrashNet Paper & Plastic Dataset...")
    source_dir = ensure_raw_dataset()
    split_dataset(source_dir)


if __name__ == "__main__":
    main()
