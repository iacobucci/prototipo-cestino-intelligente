#!/usr/bin/env python3
"""
Generate augmented Empty plate dataset splits from validation_set/empty.jpg.
Creates balanced samples in training/data/split/{train,val,test}/empty.
"""

import os
import random
from pathlib import Path
from PIL import Image, ImageEnhance

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
EMPTY_SRC = PROJECT_ROOT / "validation_set" / "empty.jpg"
SPLIT_DIR = BASE_DIR / "data" / "split"

random.seed(42)

def generate_crops_for_split(src_img: Image.Image, output_dir: Path, count: int, prefix: str):
    output_dir.mkdir(parents=True, exist_ok=True)
    w, h = src_img.size

    for i in range(count):
        # Scale between 0.60 and 0.90 of min dimension
        scale = random.uniform(0.60, 0.90)
        s = int(min(w, h) * scale)
        
        # Center offsets
        cx = w // 2 + random.randint(-220, 220)
        cy = h // 2 + random.randint(-220, 220)
        x1 = max(0, min(w - s, cx - s // 2))
        y1 = max(0, min(h - s, cy - s // 2))

        crop = src_img.crop((x1, y1, x1 + s, y1 + s))
        
        # Random rotation
        angle = random.uniform(0, 360)
        crop = crop.rotate(angle, resample=Image.BILINEAR)

        # Random flip
        if random.random() > 0.5:
            crop = crop.transpose(Image.FLIP_LEFT_RIGHT)
        if random.random() > 0.5:
            crop = crop.transpose(Image.FLIP_TOP_BOTTOM)

        # Random brightness / contrast
        b_factor = random.uniform(0.80, 1.20)
        c_factor = random.uniform(0.85, 1.15)
        crop = ImageEnhance.Brightness(crop).enhance(b_factor)
        crop = ImageEnhance.Contrast(crop).enhance(c_factor)

        # Resize to 256x256
        crop_resized = crop.resize((256, 256), Image.LANCZOS)
        out_path = output_dir / f"{prefix}_{i:03d}.jpg"
        crop_resized.save(out_path, quality=92)

    print(f"[+] Generated {count} images in {output_dir}")

def main():
    if not EMPTY_SRC.exists():
        print(f"[-] Empty source image not found at {EMPTY_SRC}")
        return

    img = Image.open(EMPTY_SRC)
    print(f"[*] Loaded source empty image: {EMPTY_SRC} ({img.size})")

    generate_crops_for_split(img, SPLIT_DIR / "train" / "empty", 350, "empty_train")
    generate_crops_for_split(img, SPLIT_DIR / "val" / "empty", 45, "empty_val")
    generate_crops_for_split(img, SPLIT_DIR / "test" / "empty", 45, "empty_test")
    print("[+] Empty dataset splits successfully generated!")

if __name__ == "__main__":
    main()
