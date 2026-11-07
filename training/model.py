"""
Model definitions for Waste Classification (Paper vs Plastic vs Empty).
Supports:
1. CustomWasteCNN: Fast, lightweight 4-stage convolutional neural network.
2. MobileNetV2Transfer: MobileNetV2 transfer learning model for maximum accuracy.
"""

import tensorflow as tf
from tensorflow import keras
from tensorflow.keras import layers


def build_custom_cnn(input_shape=(128, 128, 3), num_classes=3, dropout_rate=0.3):
    """
    Compact Convolutional Network designed for low latency client-side inference.
    """
    inputs = keras.Input(shape=input_shape, name="input_image")
    
    # Rescaling input pixels to [0, 1]
    x = layers.Rescaling(1.0 / 255.0, name="rescaling")(inputs)

    # Block 1
    x = layers.Conv2D(32, (3, 3), padding="same", activation="relu", name="conv1")(x)
    x = layers.BatchNormalization(name="bn1")(x)
    x = layers.MaxPooling2D((2, 2), name="pool1")(x)  # 64x64

    # Block 2
    x = layers.Conv2D(64, (3, 3), padding="same", activation="relu", name="conv2")(x)
    x = layers.BatchNormalization(name="bn2")(x)
    x = layers.MaxPooling2D((2, 2), name="pool2")(x)  # 32x32

    # Block 3
    x = layers.Conv2D(128, (3, 3), padding="same", activation="relu", name="conv3")(x)
    x = layers.BatchNormalization(name="bn3")(x)
    x = layers.MaxPooling2D((2, 2), name="pool3")(x)  # 16x16

    # Block 4
    x = layers.Conv2D(128, (3, 3), padding="same", activation="relu", name="conv4")(x)
    x = layers.BatchNormalization(name="bn4")(x)
    x = layers.MaxPooling2D((2, 2), name="pool4")(x)  # 8x8

    # Dense Classification Head
    x = layers.GlobalAveragePooling2D(name="gap")(x)
    if dropout_rate > 0:
        x = layers.Dropout(dropout_rate, name="dropout")(x)
    x = layers.Dense(64, activation="relu", name="fc1")(x)
    outputs = layers.Dense(num_classes, activation="softmax", name="output_probabilities")(x)

    model = keras.Model(inputs=inputs, outputs=outputs, name="WasteCNN_PaperPlasticEmpty")
    return model


def build_mobilenetv2_model(input_shape=(128, 128, 3), num_classes=3, dropout_rate=0.2):
    """
    MobileNetV2 feature extractor fine-tuned for Paper vs Plastic vs Empty.
    """
    inputs = keras.Input(shape=input_shape, name="input_image")
    # MobileNetV2 expects [-1, 1]
    x = layers.Rescaling(scale=1./127.5, offset=-1.0, name="rescaling_mobilenet")(inputs)

    base_model = keras.applications.MobileNetV2(
        input_shape=input_shape,
        include_top=False,
        weights="imagenet",
        alpha=0.35
    )
    base_model.trainable = True

    x = base_model(x, training=False)
    x = layers.GlobalAveragePooling2D(name="gap")(x)
    if dropout_rate > 0:
        x = layers.Dropout(dropout_rate, name="dropout")(x)
    outputs = layers.Dense(num_classes, activation="softmax", name="output_probabilities")(x)

    model = keras.Model(inputs=inputs, outputs=outputs, name="MobileNetV2_PaperPlasticEmpty")
    return model
