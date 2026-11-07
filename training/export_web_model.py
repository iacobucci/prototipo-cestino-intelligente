#!/usr/bin/env python3
"""
Exports trained Keras model for TensorFlow.js browser client.
Produces:
1. weights.bin & model_manifest.json (direct byte buffer with layer tensor shapes)
2. model.json & group1-shard1of1.bin (standard tfjs LayersModel format)
3. Copies artifacts to web/public/model/ for pre-bundling.
"""

import os
import sys
import json
import shutil
from pathlib import Path
import numpy as np

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"
import tensorflow as tf
from tensorflow import keras

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
WEB_PUBLIC_MODEL = PROJECT_ROOT / "web" / "public" / "model"
CLASSES = ["paper", "plastic"]


def export_model_for_web(model_path: Path, output_dir: Path):
    if not model_path.exists():
        print(f"[-] Model file not found at: {model_path}")
        sys.exit(1)

    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"[*] Loading trained model from {model_path}...")
    model = keras.models.load_model(model_path)

    weights_manifest = []
    total_bytes = 0
    all_weight_bytes = bytearray()

    print("[*] Processing weights and layer specifications...")
    for idx, weight in enumerate(model.weights):
        w_np = weight.numpy().astype(np.float32)
        w_bytes = w_np.tobytes()
        w_len = len(w_bytes)

        weights_manifest.append({
            "name": weight.name,
            "index": idx,
            "shape": list(w_np.shape),
            "dtype": "float32",
            "byte_offset": total_bytes,
            "byte_length": w_len
        })
        all_weight_bytes.extend(w_bytes)
        total_bytes += w_len

    # 1. Save direct weights.bin
    weights_bin_path = output_dir / "weights.bin"
    with open(weights_bin_path, "wb") as f:
        f.write(all_weight_bytes)
    print(f"[+] Saved weights binary: {weights_bin_path} ({total_bytes / 1024:.1f} KB)")

    # 2. Save model_manifest.json
    manifest_data = {
        "format": "cestino-intelligente-web",
        "input_shape": [128, 128, 3],
        "classes": CLASSES,
        "total_weights_bytes": total_bytes,
        "weights": weights_manifest
    }
    manifest_path = output_dir / "model_manifest.json"
    with open(manifest_path, "w") as f:
        json.dump(manifest_data, f, indent=2)
    print(f"[+] Saved manifest: {manifest_path}")

    # 3. Standard TF.js group1-shard1of1.bin and model.json
    shard_bin_path = output_dir / "group1-shard1of1.bin"
    with open(shard_bin_path, "wb") as f:
        f.write(all_weight_bytes)

    tfjs_weights = [
        {"name": w["name"], "shape": w["shape"], "dtype": "float32"}
        for w in weights_manifest
    ]

    tfjs_model_json = {
        "format": "layers-model",
        "generatedBy": "TensorFlow 2.x / Keras",
        "convertedBy": "CestinoIntelligente Web Exporter",
        "weightsManifest": [
            {
                "paths": ["group1-shard1of1.bin"],
                "weights": tfjs_weights
            }
        ]
    }
    model_json_path = output_dir / "model.json"
    with open(model_json_path, "w") as f:
        json.dump(tfjs_model_json, f, indent=2)
    print(f"[+] Saved TF.js model.json: {model_json_path}")

    # 4. Copy to web/public/model if present
    WEB_PUBLIC_MODEL.mkdir(parents=True, exist_ok=True)
    for fname in ["weights.bin", "model_manifest.json", "model.json", "group1-shard1of1.bin"]:
        src = output_dir / fname
        dst = WEB_PUBLIC_MODEL / fname
        shutil.copy2(src, dst)
    print(f"[+] Synchronized web assets to: {WEB_PUBLIC_MODEL}")


def main():
    model_path = BASE_DIR / "best_model.keras"
    out_dir = BASE_DIR / "export"
    export_model_for_web(model_path, out_dir)


if __name__ == "__main__":
    main()
