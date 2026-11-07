#!/usr/bin/env python3
"""
Exports trained MobileNetV2 Keras model for TensorFlow.js browser client.
Produces:
1. model.json & group1-shard1of1.bin (native tfjs LayersModel format with full modelTopology)
2. weights.bin & model_manifest.json (direct byte buffer with layer tensor shapes)
3. Copies artifacts to web/public/model/ and web/dist/model/ for pre-bundling.
"""

import os
import sys
import json
import shutil
from pathlib import Path
import numpy as np

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"
import tensorflow as tf
import tf_keras as keras

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
WEB_PUBLIC_MODEL = PROJECT_ROOT / "web" / "public" / "model"
WEB_DIST_MODEL = PROJECT_ROOT / "web" / "dist" / "model"
CLASSES = ["paper", "plastic", "empty"]


def export_model_for_web(model_path: Path, output_dir: Path):
    if not model_path.exists():
        print(f"[-] Model file not found at: {model_path}")
        sys.exit(1)

    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"[*] Loading trained model from {model_path} via tf_keras...")
    model = keras.models.load_model(model_path)

    weights_manifest = []
    weight_specs = []
    total_bytes = 0
    all_weight_bytes = bytearray()

    print("[*] Processing weights and layer specifications...")
    for idx, weight in enumerate(model.weights):
        w_np = weight.numpy().astype(np.float32)
        w_bytes = w_np.tobytes()
        w_len = len(w_bytes)

        clean_name = weight.name.split(":")[0]
        weight_specs.append({
            "name": clean_name,
            "shape": list(w_np.shape),
            "dtype": "float32"
        })
        weights_manifest.append({
            "name": clean_name,
            "index": idx,
            "shape": list(w_np.shape),
            "dtype": "float32",
            "byte_offset": total_bytes,
            "byte_length": w_len
        })
        all_weight_bytes.extend(w_bytes)
        total_bytes += w_len

    # 1. Save binary weight shards
    for fname in ["group1-shard1of1.bin", "weights.bin"]:
        shard_path = output_dir / fname
        with open(shard_path, "wb") as f:
            f.write(all_weight_bytes)
    print(f"[+] Saved weights binary: {output_dir / 'group1-shard1of1.bin'} ({total_bytes / 1024:.1f} KB)")

    # 2. Save model.json with complete modelTopology
    topology = json.loads(model.to_json())
    model_json = {
        "modelTopology": topology,
        "format": "layers-model",
        "generatedBy": "tf_keras 2.21",
        "convertedBy": "CestinoIntelligente Web Exporter",
        "weightsManifest": [{
            "paths": ["group1-shard1of1.bin"],
            "weights": weight_specs
        }]
    }
    model_json_path = output_dir / "model.json"
    with open(model_json_path, "w") as f:
        json.dump(model_json, f, indent=2)
    print(f"[+] Saved TF.js model.json: {model_json_path}")

    # 3. Save model_manifest.json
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

    # 4. Synchronize to web public and dist directories
    for target_dir in [WEB_PUBLIC_MODEL, WEB_DIST_MODEL]:
        target_dir.mkdir(parents=True, exist_ok=True)
        for fname in ["model.json", "group1-shard1of1.bin", "weights.bin", "model_manifest.json"]:
            src = output_dir / fname
            dst = target_dir / fname
            shutil.copy2(src, dst)
        print(f"[+] Synchronized web assets to: {target_dir}")


def main():
    model_path = BASE_DIR / "best_model.keras"
    out_dir = BASE_DIR / "export"
    export_model_for_web(model_path, out_dir)


if __name__ == "__main__":
    main()
