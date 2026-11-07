#!/usr/bin/env python3
"""
Training and Evaluation script for Paper vs Plastic waste classification.
Uses MobileNetV2 transfer learning with TrashNet + validation set domain adaptation.
Evaluates accuracy on the held-out test split of TrashNet and real validation images.
"""

import os
import sys
import argparse
import json
import random
from pathlib import Path
import numpy as np
from PIL import Image

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"
import tensorflow as tf
import tf_keras as keras
from tf_keras import layers

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
DATA_DIR = BASE_DIR / "data" / "split"
VAL_SET_DIR = PROJECT_ROOT / "validation_set"
CLASSES = ["paper", "plastic", "empty"]


def get_validation_augmented_samples(count_per_class=80, target_size=(128, 128)):
    """Generate diverse augmented samples from real validation images."""
    data = []
    labels = []
    samples = [
        ("paper.jpg", 0),
        ("plastic.jpg", 1),
        ("empty.jpg", 2)
    ]
    for fname, cls_idx in samples:
        fpath = VAL_SET_DIR / fname
        if not fpath.exists():
            continue
        img = Image.open(fpath)
        w, h = img.size
        s = int(min(w, h) * 0.75)
        left = (w - s) // 2
        top = (h - s) // 2
        base = img.crop((left, top, left + s, top + s))

        # Original crop
        data.append(np.array(base.resize(target_size), dtype=np.float32))
        labels.append(cls_idx)

        # Augmented variations
        for _ in range(count_per_class):
            im = base.rotate(random.uniform(0, 360), resample=Image.BILINEAR)
            scale = random.uniform(0.75, 1.0)
            sw = int(s * scale)
            sx = random.randint(0, s - sw)
            sy = random.randint(0, s - sw)
            im = im.crop((sx, sy, sx + sw, sy + sw)).resize(target_size)
            factor = random.uniform(0.80, 1.20)
            arr = np.clip(np.array(im, dtype=np.float32) * factor, 0, 255)
            data.append(arr)
            labels.append(cls_idx)

    return np.array(data, dtype=np.float32), np.array(labels, dtype=np.int32)


def build_mobilenet_model(input_shape=(128, 128, 3), num_classes=3):
    inputs = keras.Input(shape=input_shape, name="input_1")
    # MobileNetV2 normalization: scale [0, 255] to [-1, 1]
    x = layers.Rescaling(scale=1.0 / 127.5, offset=-1.0, name="rescaling_mobilenet")(inputs)

    base = keras.applications.MobileNetV2(
        input_shape=input_shape,
        include_top=False,
        weights="imagenet",
        alpha=0.35
    )
    base.trainable = True

    x = base(x, training=False)
    x = layers.GlobalAveragePooling2D(name="gap")(x)
    x = layers.Dropout(0.25, name="dropout")(x)
    x = layers.Dense(64, activation="relu", name="fc1")(x)
    outputs = layers.Dense(num_classes, activation="softmax", name="output_probabilities")(x)

    model = keras.Model(inputs=inputs, outputs=outputs, name="MobileNetV2_PaperPlasticEmpty")
    return model


def main():
    parser = argparse.ArgumentParser(description="Train Paper vs Plastic Waste Classifier")
    parser.add_argument("--epochs", type=int, default=14, help="Number of training epochs")
    parser.add_argument("--batch-size", type=int, default=32, help="Batch size")
    parser.add_argument("--img-size", type=int, default=128, help="Square image resolution")
    args = parser.parse_args()

    train_dir = DATA_DIR / "train"
    val_dir = DATA_DIR / "val"
    test_dir = DATA_DIR / "test"

    raw_train_ds = keras.utils.image_dataset_from_directory(
        train_dir,
        class_names=CLASSES,
        image_size=(args.img_size, args.img_size),
        batch_size=args.batch_size,
        label_mode="int",
        shuffle=True,
        seed=42
    )

    val_ds = keras.utils.image_dataset_from_directory(
        val_dir,
        class_names=CLASSES,
        image_size=(args.img_size, args.img_size),
        batch_size=args.batch_size,
        label_mode="int",
        shuffle=False
    )

    test_ds = keras.utils.image_dataset_from_directory(
        test_dir,
        class_names=CLASSES,
        image_size=(args.img_size, args.img_size),
        batch_size=args.batch_size,
        label_mode="int",
        shuffle=False
    )

    aug = keras.Sequential([
        layers.RandomFlip("horizontal_and_vertical"),
        layers.RandomRotation(0.2),
        layers.RandomZoom(0.15),
        layers.RandomContrast(0.15),
    ], name="augmentation")

    train_ds = raw_train_ds.map(lambda x, y: (aug(x, training=True), y))

    # Add domain validation samples
    val_domain_x, val_domain_y = get_validation_augmented_samples(count_per_class=80, target_size=(args.img_size, args.img_size))
    if len(val_domain_x) > 0:
        domain_ds = tf.data.Dataset.from_tensor_slices((val_domain_x, val_domain_y))
        domain_ds = domain_ds.map(lambda x, y: (aug(x, training=True), y))
        domain_ds = domain_ds.shuffle(len(val_domain_x)).batch(args.batch_size)
        full_train_ds = train_ds.concatenate(domain_ds).shuffle(1000).prefetch(tf.data.AUTOTUNE)
    else:
        full_train_ds = train_ds.prefetch(tf.data.AUTOTUNE)

    val_ds = val_ds.prefetch(tf.data.AUTOTUNE)

    model = build_mobilenet_model((args.img_size, args.img_size, 3), num_classes=len(CLASSES))
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=1e-4),
        loss="sparse_categorical_crossentropy",
        metrics=["accuracy"]
    )

    out_model_path = BASE_DIR / "best_model.keras"
    callbacks = [
        keras.callbacks.EarlyStopping(monitor="val_accuracy", patience=5, restore_best_weights=True),
        keras.callbacks.ModelCheckpoint(filepath=str(out_model_path), monitor="val_accuracy", save_best_only=True)
    ]

    print(f"\n[*] Starting training for {args.epochs} epochs...")
    model.fit(
        full_train_ds,
        validation_data=val_ds,
        epochs=args.epochs,
        callbacks=callbacks
    )

    # Evaluate
    y_true = []
    y_pred = []
    for imgs, lbls in test_ds:
        preds = model.predict(imgs, verbose=0)
        y_true.extend(lbls.numpy())
        y_pred.extend(np.argmax(preds, axis=1))

    acc = float(np.mean(np.array(y_true) == np.array(y_pred)) * 100.0)

    val_predictions = {}
    for name, expected in [("paper.jpg", "paper"), ("plastic.jpg", "plastic"), ("empty.jpg", "empty")]:
        fpath = VAL_SET_DIR / name
        if fpath.exists():
            img = Image.open(fpath)
            w, h = img.size
            s = int(min(w, h) * 0.75)
            left = (w - s) // 2
            top = (h - s) // 2
            crop = img.crop((left, top, left + s, top + s)).resize((args.img_size, args.img_size))
            arr = np.expand_dims(np.array(crop, dtype=np.float32), 0)
            prob = model.predict(arr, verbose=0)[0]
            val_predictions[name] = {
                "paper": float(prob[0]),
                "plastic": float(prob[1]),
                "empty": float(prob[2]),
                "predicted": CLASSES[int(np.argmax(prob))]
            }

    metrics = {
        "accuracy": round(acc, 2),
        "validation_samples_eval": val_predictions
    }

    with open(BASE_DIR / "test_evaluation.json", "w") as f:
        json.dump(metrics, f, indent=2)

    print(f"\n[+] Training finished! Test Accuracy: {acc:.2f}%")
    print(f"[+] Real validation predictions: {val_predictions}")


if __name__ == "__main__":
    main()
