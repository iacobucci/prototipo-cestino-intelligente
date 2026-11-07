import * as fs from 'fs';
import * as path from 'path';
import { fileURLToPath } from 'url';
import * as tf from '@tensorflow/tfjs';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const ROOT_DIR = path.resolve(__dirname, '..', '..');
const EXPORT_DIR = path.resolve(ROOT_DIR, 'training', 'export');
const PUBLIC_MODEL_DIR = path.resolve(ROOT_DIR, 'web', 'public', 'model');
const DIST_MODEL_DIR = path.resolve(ROOT_DIR, 'web', 'dist', 'model');

async function exportTFJS() {
  console.log('[*] Building native TensorFlow.js LayersModel...');

  const manifestPath = path.join(EXPORT_DIR, 'model_manifest.json');
  const weightsBinPath = path.join(EXPORT_DIR, 'weights.bin');

  if (!fs.existsSync(manifestPath) || !fs.existsSync(weightsBinPath)) {
    console.error(`[-] Missing manifest or weights at ${EXPORT_DIR}`);
    process.exit(1);
  }

  const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
  const binBuffer = fs.readFileSync(weightsBinPath);
  const buffer = binBuffer.buffer.slice(binBuffer.byteOffset, binBuffer.byteOffset + binBuffer.byteLength);

  // Reconstruct exact architecture
  const model = tf.sequential();
  model.add(tf.layers.conv2d({ inputShape: [128, 128, 3], filters: 32, kernelSize: 3, padding: 'same', activation: 'relu', name: 'conv1' }));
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
  model.add(tf.layers.dense({ units: 2, activation: 'softmax', name: 'out' }));

  const slices = manifest.weights.map(w => {
    const raw = new Float32Array(buffer, w.byte_offset, w.byte_length / 4);
    return tf.tensor(raw, w.shape, 'float32');
  });

  // Sequential model layer weights order in TFJS:
  // Trainable: conv1 (0,1), bn1 (2,3), conv2 (6,7), bn2 (8,9), conv3 (12,13), bn3 (14,15), conv4 (18,19), bn4 (20,21), fc1 (24,25), out (26,27)
  // Non-trainable: bn1 (4,5), bn2 (10,11), bn3 (16,17), bn4 (22,23)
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
  console.log('[+] Weights assigned to Sequential model.');

  // Save via saveHandler to generate valid modelTopology and weightsManifest
  let modelJsonContent = null;
  let shardBuffer = null;

  await model.save(tf.io.withSaveHandler(async (artifacts) => {
    modelJsonContent = JSON.stringify({
      modelTopology: artifacts.modelTopology,
      format: artifacts.format,
      generatedBy: artifacts.generatedBy,
      convertedBy: 'CestinoIntelligente TFJS Exporter',
      weightsManifest: [{
        paths: ['group1-shard1of1.bin'],
        weights: artifacts.weightSpecs
      }]
    }, null, 2);

    shardBuffer = Buffer.from(artifacts.weightData);
    return { modelArtifactsInfo: { dateSaved: new Date(), modelTopologyType: 'JSON' } };
  }));

  const targets = [EXPORT_DIR, PUBLIC_MODEL_DIR];
  if (fs.existsSync(DIST_MODEL_DIR)) {
    targets.push(DIST_MODEL_DIR);
  }

  for (const dir of targets) {
    fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(path.join(dir, 'model.json'), modelJsonContent);
    fs.writeFileSync(path.join(dir, 'group1-shard1of1.bin'), shardBuffer);
    fs.copyFileSync(weightsBinPath, path.join(dir, 'weights.bin'));
    fs.copyFileSync(manifestPath, path.join(dir, 'model_manifest.json'));
    console.log(`[+] Exported clean model artifacts to ${dir}`);
  }

  console.log('[+] TFJS export completed successfully!');
}

exportTFJS().catch(err => {
  console.error('[-] Export failed:', err);
  process.exit(1);
});
