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

        weight_name = getattr(weight, "path", getattr(weight, "name", f"weight_{idx}"))
        weights_manifest.append({
            "name": weight_name,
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

    # 3. Synchronize to web public model directory
    WEB_PUBLIC_MODEL.mkdir(parents=True, exist_ok=True)
    shutil.copy2(weights_bin_path, WEB_PUBLIC_MODEL / "weights.bin")
    shutil.copy2(manifest_path, WEB_PUBLIC_MODEL / "model_manifest.json")

    # 4. Invoke TFJS exporter to build valid modelTopology
    node_exporter = PROJECT_ROOT / "web" / "scripts" / "export_tfjs.js"
    if node_exporter.exists():
        import subprocess
        print(f"[*] Invoking TFJS exporter: {node_exporter}...")
        res = subprocess.run(["node", str(node_exporter)], cwd=PROJECT_ROOT)
        if res.returncode == 0:
            print("[+] TFJS layers model and topology generated successfully.")
        else:
            print(f"[!] Warning: TFJS exporter exited with status {res.returncode}")


def main():
    model_path = BASE_DIR / "best_model.keras"
    out_dir = BASE_DIR / "export"
    export_model_for_web(model_path, out_dir)


if __name__ == "__main__":
    main()
