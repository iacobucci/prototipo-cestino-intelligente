#!/usr/bin/env python3
"""
Training and Evaluation script for Paper vs Plastic waste classification.
Evaluates accuracy on the held-out test split of TrashNet.
"""

import os
import sys
import argparse
import json
from pathlib import Path
import numpy as np

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"
import tensorflow as tf
from tensorflow import keras
from tensorflow.keras import layers

from model import build_custom_cnn, build_mobilenetv2_model

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "split"
CLASSES = ["paper", "plastic"]


def get_augmentation():
    return keras.Sequential([
        layers.RandomFlip("horizontal_and_vertical"),
        layers.RandomRotation(0.15),
        layers.RandomZoom(0.1),
        layers.RandomContrast(0.1),
    ], name="augmentation")


def load_datasets(img_size=(128, 128), batch_size=32):
    train_dir = DATA_DIR / "train"
    val_dir = DATA_DIR / "val"
    test_dir = DATA_DIR / "test"

    if not train_dir.exists():
        print(f"[-] Training directory not found: {train_dir}")
        print("[!] Please run prepare_dataset.py first.")
        sys.exit(1)

    print(f"[*] Loading datasets from {DATA_DIR} (target size: {img_size})...")

    train_ds = keras.utils.image_dataset_from_directory(
        train_dir,
        class_names=CLASSES,
        image_size=img_size,
        batch_size=batch_size,
        label_mode="int",
        shuffle=True,
        seed=42
    )

    val_ds = keras.utils.image_dataset_from_directory(
        val_dir,
        class_names=CLASSES,
        image_size=img_size,
        batch_size=batch_size,
        label_mode="int",
        shuffle=False
    )

    test_ds = keras.utils.image_dataset_from_directory(
        test_dir,
        class_names=CLASSES,
        image_size=img_size,
        batch_size=batch_size,
        label_mode="int",
        shuffle=False
    )

    return train_ds, val_ds, test_ds


def evaluate_model_on_test(model, test_ds):
    print("\n" + "=" * 55)
    print("TEST SET EVALUATION")
    print("=" * 55)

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

    # Confusion matrix
    # [ [TP_paper, FN_paper], [FP_paper, TN_paper] ]
    # 0 = paper, 1 = plastic
    cm = np.zeros((2, 2), dtype=int)
    for t, p in zip(y_true, y_pred):
        cm[t, p] += 1

    paper_precision = cm[0, 0] / max(1, (cm[0, 0] + cm[1, 0])) * 100.0
    paper_recall = cm[0, 0] / max(1, (cm[0, 0] + cm[0, 1])) * 100.0
    plastic_precision = cm[1, 1] / max(1, (cm[1, 1] + cm[0, 1])) * 100.0
    plastic_recall = cm[1, 1] / max(1, (cm[1, 1] + cm[1, 0])) * 100.0

    print(f"Overall Test Accuracy: {accuracy:.2f}% ({np.sum(y_true == y_pred)} / {len(y_true)})")
    print("-" * 55)
    print("Confusion Matrix:")
    print(f"                   Predicted PAPER   Predicted PLASTIC")
    print(f"  Actual PAPER:           {cm[0, 0]:<15}   {cm[0, 1]:<15}")
    print(f"  Actual PLASTIC:         {cm[1, 0]:<15}   {cm[1, 1]:<15}")
    print("-" * 55)
    print(f"PAPER   -> Precision: {paper_precision:5.2f}% | Recall: {paper_recall:5.2f}%")
    print(f"PLASTIC -> Precision: {plastic_precision:5.2f}% | Recall: {plastic_recall:5.2f}%")
    print("=" * 55 + "\n")

    results = {
        "accuracy": round(float(accuracy), 2),
        "total_test_samples": len(y_true),
        "correct_predictions": int(np.sum(y_true == y_pred)),
        "confusion_matrix": cm.tolist(),
        "classes": CLASSES,
        "paper": {"precision": round(paper_precision, 2), "recall": round(paper_recall, 2)},
        "plastic": {"precision": round(plastic_precision, 2), "recall": round(plastic_recall, 2)},
    }
    return results


def main():
    parser = argparse.ArgumentParser(description="Train Paper vs Plastic Waste Classifier")
    parser.add_argument("--epochs", type=int, default=15, help="Number of training epochs")
    parser.add_argument("--batch-size", type=int, default=32, help="Batch size")
    parser.add_argument("--model-type", type=str, default="cnn", choices=["cnn", "mobilenet"],
                        help="Model architecture: 'cnn' or 'mobilenet'")
    parser.add_argument("--img-size", type=int, default=128, help="Square image resolution")
    args = parser.parse_args()

    train_ds, val_ds, test_ds = load_datasets((args.img_size, args.img_size), args.batch_size)

    # Build model
    if args.model_type == "mobilenet":
        print("[*] Building MobileNetV2 transfer learning model...")
        model = build_mobilenetv2_model((args.img_size, args.img_size, 3), num_classes=2)
        lr = 1e-4
    else:
        print("[*] Building CustomWasteCNN model...")
        model = build_custom_cnn((args.img_size, args.img_size, 3), num_classes=2)
        lr = 5e-4

    aug = get_augmentation()
    train_ds_aug = train_ds.map(lambda x, y: (aug(x, training=True), y), num_parallel_calls=tf.data.AUTOTUNE)

    train_ds_aug = train_ds_aug.prefetch(tf.data.AUTOTUNE)
    val_ds = val_ds.prefetch(tf.data.AUTOTUNE)

    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=lr),
        loss="sparse_categorical_crossentropy",
        metrics=["accuracy"]
    )

    model.summary()

    out_model_path = BASE_DIR / "best_model.keras"
    callbacks = [
        keras.callbacks.EarlyStopping(monitor="val_accuracy", patience=6, restore_best_weights=True),
        keras.callbacks.ModelCheckpoint(filepath=str(out_model_path), monitor="val_accuracy", save_best_only=True)
    ]

    print(f"\n[*] Starting training for {args.epochs} epochs...")
    history = model.fit(
        train_ds_aug,
        validation_data=val_ds,
        epochs=args.epochs,
        callbacks=callbacks
    )

    # Reload best saved model
    if out_model_path.exists():
        print(f"[+] Loading best model checkpoint from {out_model_path}...")
        best_model = keras.models.load_model(out_model_path)
    else:
        best_model = model

    # Evaluate on test set
    metrics = evaluate_model_on_test(best_model, test_ds)

    metrics_file = BASE_DIR / "test_evaluation.json"
    with open(metrics_file, "w") as f:
        json.dump(metrics, f, indent=2)
    print(f"[+] Evaluation metrics saved to {metrics_file}")


if __name__ == "__main__":
    main()
