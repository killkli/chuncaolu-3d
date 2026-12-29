import { NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression } from '@gltf-transform/extensions';
import { textureCompress as texture, meshopt, simplify } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';
import sharp from 'sharp';
import { mkdir } from 'node:fs/promises';

// 管線：simplify（可選，--si）→ texture(webp) → meshopt
const args = process.argv.slice(2);
const doSimplify = args.includes('--si');
const ratio = doSimplify ? 0.5 : 0;

const io = new NodeIO();
io.registerExtensions([EXTMeshoptCompression]);
io.registerDependencies({ "meshopt.encoder": MeshoptEncoder, "meshopt.decoder": MeshoptDecoder });
const names = ['f1', 'f2', 'l1', 'l2', 'outdoor', 'roof'];
await mkdir('site/chunks/web', { recursive: true });

let totalRaw = 0, totalWeb = 0;
for (const name of names) {
  const t0 = Date.now();
  const doc = await io.read(`chunks/raw/${name}.glb`);
  const transforms = [];
  if (doSimplify) transforms.push(simplify({ ratio, error: 0.002 }));
  transforms.push(texture({ format: 'webp', quality: 82, encoder: sharp }));
  transforms.push(meshopt({ encoder: MeshoptEncoder }));
  await doc.transform(...transforms);
  const out = `site/chunks/web/${name}.glb`;
  await io.write(out, doc);
  const { stat } = await import('node:fs/promises');
  const raw = (await stat(`chunks/raw/${name}.glb`)).size;
  const web = (await stat(out)).size;
  totalRaw += raw; totalWeb += web;
  console.log(`${name.padEnd(8)} ${String((raw / 1e6).toFixed(1)).padStart(7)} MB -> ${String((web / 1e6).toFixed(1)).padStart(6)} MB  (${(100 * web / raw).toFixed(1)}%)  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
}
console.log(`done: total ${(totalRaw / 1e6).toFixed(0)} MB -> ${(totalWeb / 1e6).toFixed(1)} MB`);
