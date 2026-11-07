/**
 * Client-Side Machine Learning Classifier using TensorFlow.js.
 * 
 * Features:
 * - Real-time inference on HTML5 video stream
 * - Confidence thresholding (rejects dump if unsure)
 * - Multi-frame debounce to avoid false triggers
 * - Cooldown gate during servo tilt routines
 */

import * as tf from '@tensorflow/tfjs';

export const CLASSES = ['paper', 'plastic', 'empty'];

export class WasteClassifier {
  constructor(options = {}) {
    this.model = null;
    this.isModelLoaded = false;
    this.confidenceThreshold = options.confidenceThreshold || 0.80; // 80% default
    this.requiredStableFrames = options.requiredStableFrames || 3;
    this.cooldownMs = options.cooldownMs || 4500;

    // Tracking state
    this.candidateClass = null;
    this.stableFrames = 0;
    this.isDumping = false;
    this.lastDumpTime = 0;

    // Off-screen canvas for frame capture and cropping
    this.canvas = document.createElement('canvas');
    this.canvas.width = 128;
    this.canvas.height = 128;
    this.ctx = this.canvas.getContext('2d', { willReadFrequently: true });
  }

  async loadModel(modelUrl = './model/model.json', manifestUrl = './model/model_manifest.json') {
    console.log('[*] Initializing TensorFlow.js backend...');
    await tf.ready();
    console.log(`[+] TF.js backend active: ${tf.getBackend()}`);

    try {
      console.log(`[*] Loading model from ${modelUrl}...`);
      this.model = await tf.loadLayersModel(modelUrl);
      this.isModelLoaded = true;
      console.log('[+] Model loaded via tf.loadLayersModel successfully!');
      return true;
    } catch (err) {
      console.warn(`[!] tf.loadLayersModel error: ${err.message}. Attempting fallback reconstruction...`);
      return await this._loadReconstructedModel(manifestUrl);
    }
  }

  async _loadReconstructedModel(manifestUrl) {
    try {
      const manifestRes = await fetch(manifestUrl);
      const manifest = await manifestRes.json();

      const weightsBinRes = await fetch('./model/weights.bin');
      const buffer = await weightsBinRes.arrayBuffer();

      console.log(`[+] Loaded ${buffer.byteLength} bytes of model weights.`);

      // Build sequential model matching trained architecture
      const model = tf.sequential();
      model.add(tf.layers.conv2d({
        inputShape: [128, 128, 3],
        filters: 32,
        kernelSize: 3,
        padding: 'same',
        activation: 'relu',
        name: 'conv1'
      }));
      model.add(tf.layers.batchNormalization({ name: 'bn1' }));
      model.add(tf.layers.maxPooling2d({ poolSize: [2, 2], name: 'pool1' }));

      model.add(tf.layers.conv2d({ filters: 64, kernelSize: 3, padding: 'same', activation: 'relu', name: 'conv2' }));
      model.add(tf.layers.batchNormalization({ name: 'bn2' }));
      model.add(tf.layers.maxPooling2d({ poolSize: [2, 2], name: 'pool2' }));

      model.add(tf.layers.conv2d({ filters: 128, kernelSize: 3, padding: 'same', activation: 'relu', name: 'conv3' }));
      model.add(tf.layers.batchNormalization({ name: 'bn3' }));
      model.add(tf.layers.maxPooling2d({ poolSize: [2, 2], name: 'pool3' }));

      model.add(tf.layers.conv2d({ filters: 128, kernelSize: 3, padding: 'same', activation: 'relu', name: 'conv4' }));
      model.add(tf.layers.batchNormalization({ name: 'bn4' }));
      model.add(tf.layers.maxPooling2d({ poolSize: [2, 2], name: 'pool4' }));

      model.add(tf.layers.globalAveragePooling2d({}));
      model.add(tf.layers.dense({ units: 64, activation: 'relu', name: 'fc1' }));
      model.add(tf.layers.dense({ units: 3, activation: 'softmax', name: 'out' }));

      // Map weight byte slices according to Sequential model order in TFJS:
      // Trainable weights: conv1 (0,1), bn1 (2,3), conv2 (6,7), bn2 (8,9), conv3 (12,13), bn3 (14,15), conv4 (18,19), bn4 (20,21), fc1 (24,25), out (26,27)
      // Non-trainable weights: bn1 (4,5), bn2 (10,11), bn3 (16,17), bn4 (22,23)
      const slices = manifest.weights.map(w => {
        const raw = new Float32Array(buffer, w.byte_offset, w.byte_length / 4);
        return tf.tensor(raw, w.shape, 'float32');
      });

      const orderedIndices = [
        0, 1, 2, 3,
        6, 7, 8, 9,
        12, 13, 14, 15,
        18, 19, 20, 21,
        24, 25,
        26, 27,
        4, 5,
        10, 11,
        16, 17,
        22, 23
      ];

      model.setWeights(orderedIndices.map(i => slices[i]));
      this.model = model;
      this.isModelLoaded = true;
      console.log('[+] Fallback model reconstructed and weights assigned successfully!');
      return true;
    } catch (e) {
      console.error('[-] Failed to load fallback model:', e);
      throw e;
    }
  }

  setThreshold(val) {
    this.confidenceThreshold = Math.max(0.5, Math.min(0.98, val));
  }

  /**
   * Preprocesses and classifies the current video frame.
   * Extracts the center square region (representing the plate).
   */
  async predictFrame(videoElement) {
    if (!this.isModelLoaded || !videoElement || videoElement.videoWidth === 0) {
      return null;
    }

    const now = Date.now();
    const inCooldown = (now - this.lastDumpTime) < this.cooldownMs;

    // Crop center square
    const vw = videoElement.videoWidth;
    const vh = videoElement.videoHeight;
    const size = Math.min(vw, vh) * 0.75; // 75% of shortest side (focus on plate)
    const sx = (vw - size) / 2;
    const sy = (vh - size) / 2;

    this.ctx.drawImage(videoElement, sx, sy, size, size, 0, 0, 128, 128);

    // Predict with TF.js
    const result = tf.tidy(() => {
      // Model includes built-in Rescaling layer converting [0, 255] to [-1, 1]
      const tensor = tf.browser.fromPixels(this.canvas)
        .toFloat()
        .expandDims(0);

      const prediction = this.model.predict(tensor);
      return prediction.dataSync();
    });

    const paperScore = Number(result[0]);
    const plasticScore = Number(result[1]);
    const emptyScore = Number(result[2]);

    let detectedClass = 'empty';
    let maxScore = emptyScore;

    if (paperScore > maxScore) {
      detectedClass = 'paper';
      maxScore = paperScore;
    }
    if (plasticScore > maxScore) {
      detectedClass = 'plastic';
      maxScore = plasticScore;
    }

    let state = 'ANALYZING';
    let shouldTrigger = false;

    if (inCooldown) {
      state = 'COOLDOWN';
      this.stableFrames = 0;
      this.candidateClass = null;
    } else if (maxScore < this.confidenceThreshold) {
      // Model is NOT confident enough -> DO NOT DROP!
      state = 'UNCERTAIN';
      this.stableFrames = 0;
      this.candidateClass = null;
    } else if (detectedClass === 'empty') {
      // Plate is empty -> reset candidate and DO NOT DROP!
      state = 'EMPTY';
      shouldTrigger = false;
      this.stableFrames = 0;
      this.candidateClass = null;
    } else {
      // Confident waste prediction ('paper' or 'plastic')
      if (this.candidateClass === detectedClass) {
        this.stableFrames++;
      } else {
        this.candidateClass = detectedClass;
        this.stableFrames = 1;
      }

      if (this.stableFrames >= this.requiredStableFrames) {
        state = 'CONFIRMED';
        shouldTrigger = true;
        this.lastDumpTime = now;
        this.isDumping = true;
      } else {
        state = 'STABILIZING';
      }
    }

    return {
      classes: CLASSES,
      paperScore,
      plasticScore,
      emptyScore,
      detectedClass,
      maxScore,
      threshold: this.confidenceThreshold,
      state,
      stableFrames: this.stableFrames,
      requiredFrames: this.requiredStableFrames,
      shouldTrigger,
      inCooldown
    };
  }

  notifyDumpCompleted() {
    this.isDumping = false;
    this.stableFrames = 0;
    this.candidateClass = null;
  }
}
