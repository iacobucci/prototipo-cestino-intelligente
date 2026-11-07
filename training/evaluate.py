#!/usr/bin/env python3
"""
Standalone evaluation script for Waste Classifier.
Evaluates accuracy on test split or on a specified image/folder.
"""

import sys
import argparse
import json
from pathlib import Path
import numpy as np

import os
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"
import tensorflow as tf
from tensorflow import keras
from PIL import Image

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "split"
CLASSES = ["paper", "plastic"]


def evaluate_test_split(model_path: Path, img_size=(128, 128)):
    test_dir = DATA_DIR / "test"
    if not test_dir.exists():
        print(f"[-] Test directory not found at {test_dir}")
        print("[!] Please run prepare_dataset.py first.")
        sys.exit(1)

    print(f"[*] Loading model from {model_path}...")
    model = keras.models.load_model(model_path)

    print(f"[*] Evaluating on test split at {test_dir}...")
    test_ds = keras.utils.image_dataset_from_directory(
        test_dir,
        class_names=CLASSES,
        image_size=img_size,
        batch_size=32,
        label_mode="int",
        shuffle=False
    )

    y_true = []
    y_pred_probs = []

    for images, labels in test_ds:
        probs = model.predict(images, verbose=0)
        y_true.extend(labels.numpy())
        y_pred_probs.extend(probs)

    y_true = np.array(y_true)
    y_pred_probs = np.array(y_pred_probs)
    y_pred = np.argmax(y_pred_probs, axis=1)

    accuracy = np.mean(y_true == y_pred) * 100.0

    cm = np.zeros((2, 2), dtype=int)
    for t, p in zip(y_true, y_pred):
        cm[t, p] += 1

    paper_p = cm[0, 0] / max(1, (cm[0, 0] + cm[1, 0])) * 100.0
    paper_r = cm[0, 0] / max(1, (cm[0, 0] + cm[0, 1])) * 100.0
    plastic_p = cm[1, 1] / max(1, (cm[1, 1] + cm[0, 1])) * 100.0
    plastic_r = cm[1, 1] / max(1, (cm[1, 1] + cm[1, 0])) * 100.0

    print("\n" + "=" * 60)
    print("        TEST SET ACCURACY AND CLASSIFICATION REPORT")
    print("=" * 60)
    print(f"Total Test Samples: {len(y_true)}")
    print(f"Correct Predictions: {np.sum(y_true == y_pred)}")
    print(f"Test Set Accuracy:   {accuracy:.2f}%")
    print("-" * 60)
    print("Confusion Matrix:")
    print(f"                      Predicted PAPER   Predicted PLASTIC")
    print(f"  Actual PAPER:              {cm[0, 0]:<15}   {cm[0, 1]:<15}")
    print(f"  Actual PLASTIC:            {cm[1, 0]:<15}   {cm[1, 1]:<15}")
    print("-" * 60)
    print(f"Class 'paper'   -> Precision: {paper_p:5.2f}% | Recall: {paper_r:5.2f}%")
    print(f"Class 'plastic' -> Precision: {plastic_p:5.2f}% | Recall: {plastic_r:5.2f}%")
    print("=" * 60 + "\n")

    return {
        "accuracy": round(float(accuracy), 2),
        "total": len(y_true),
        "confusion_matrix": cm.tolist()
    }


def predict_single_image(model_path: Path, img_path: Path, img_size=(128, 128)):
    print(f"[*] Classifying image: {img_path}")
    model = keras.models.load_model(model_path)
    img = Image.open(img_path).convert("RGB").resize(img_size)
    arr = np.array(img, dtype=np.float32)
    arr = np.expand_dims(arr, axis=0)

    probs = model.predict(arr, verbose=0)[0]
    pred_idx = int(np.argmax(probs))
    pred_class = CLASSES[pred_idx]
    confidence = float(probs[pred_idx])

    print("-" * 40)
    print(f"Predicted Class : {pred_class.upper()}")
    print(f"Confidence      : {confidence * 100:.2f}%")
    print(f"  - Paper prob  : {probs[0] * 100:.2f}%")
    print(f"  - Plastic prob: {probs[1] * 100:.2f}%")
    print("-" * 40)


def main():
    parser = argparse.ArgumentParser(description="Evaluate Waste Classifier")
    parser.add_argument("--model", type=str, default=str(BASE_DIR / "best_model.keras"),
                        help="Path to trained Keras model")
    parser.add_argument("--image", type=str, default=None,
                        help="Optional single image path to test")
    parser.add_argument("--img-size", type=int, default=128,
                        help="Image resolution")
    args = parser.parse_args()

    model_path = Path(args.model)
    if not model_path.exists():
        print(f"[-] Model not found at: {model_path}")
        print("[!] Run train.py first.")
        sys.exit(1)

    if args.image:
        predict_single_image(model_path, Path(args.image), (args.img_size, args.img_size))
    else:
        evaluate_test_split(model_path, (args.img_size, args.img_size))


if __name__ == "__main__":
    main()
