import { cp, mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { resolve } from 'node:path';

const root = process.cwd();
const dist = resolve(root, 'dist');
const cache = resolve(root, 'web/.cache/hand_landmarker.task');
const modelURL = 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task';
const expected = 'fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1';
let model;
try { model = await readFile(cache); }
catch {
  const response = await fetch(modelURL);
  if (!response.ok) throw new Error('Model download failed: ' + response.status);
  model = Buffer.from(await response.arrayBuffer());
}
if (createHash('sha256').update(model).digest('hex') !== expected) {
  throw new Error('Hand landmarker model checksum mismatch');
}
await mkdir(resolve(root, 'web/.cache'), { recursive: true });
await writeFile(cache, model);
await rm(dist, { recursive: true, force: true });
await cp(resolve(root, 'web/src'), dist, { recursive: true });
await mkdir(resolve(dist, 'vendor'), { recursive: true });
const sdk = resolve(root, 'node_modules/@mediapipe/tasks-vision');
await cp(resolve(sdk, 'vision_bundle.mjs'), resolve(dist, 'vendor/vision_bundle.mjs'));
await cp(resolve(sdk, 'wasm'), resolve(dist, 'vendor/wasm'), { recursive: true });
await writeFile(resolve(dist, 'vendor/hand_landmarker.task'), model);
console.log('GestureMouse static site built in dist/');
