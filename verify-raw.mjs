import { NodeIO } from '@gltf-transform/core';
import { readdir } from 'node:fs/promises';
const io = new NodeIO();
const files = (await readdir('chunks/raw')).filter(f => f.endsWith('.glb'));
let ok = 0;
for (const f of files) {
  const doc = await io.read(`chunks/raw/${f}`);
  const roots = doc.getRoot().listScenes()[0].listChildren();
  const meshes = doc.getRoot().listMeshes();
  const prims = meshes.reduce((s, m) => s + m.listPrimitives().length, 0);
  const imgs = doc.getRoot().listTextures();
  console.log(`${f.padEnd(12)} roots=${roots.length} meshes=${meshes.length} prims=${prims} textures=${imgs.length} name0="${roots[0]?.getName()}"`);
  ok++;
}
console.log(`verify: ${ok}/${files.length} chunks parse OK`);
