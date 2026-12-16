import fs from 'node:fs';

export const WEB = new URL('../../../apps/web/', import.meta.url);
const modules = new Map();

/** Browser import-map modules loaded by Node without replacing the actual controllers. */
export async function moduleUrl(file) {
  if (modules.has(file.href)) return modules.get(file.href);
  const source = fs.readFileSync(file, 'utf8');
  const dependencies = new Map();
  const imports = /(^\s*import\s+[\s\S]*?\sfrom\s+)(["'])([^"']+)\2/gm;
  for (const match of source.matchAll(imports)) {
    if (dependencies.has(match[3])) continue;
    dependencies.set(match[3], match[3] === 'three'
      ? new URL('vendor/three/three.module.min.js', WEB).href
      : await moduleUrl(new URL(match[3], file)));
  }
  const code = source.replace(imports, (_, prefix, quote, name) => prefix + JSON.stringify(dependencies.get(name)));
  const url = `data:text/javascript;base64,${Buffer.from(code).toString('base64')}`;
  modules.set(file.href, url);
  return url;
}

export const readProductAsset = file => fs.readFileSync(new URL(`models/products/${file}`, WEB));
export const readProductJson = file => JSON.parse(readProductAsset(file).toString('utf8'));

/** Keep nodes, transforms, geometry, BIN and animation; Node cannot decode browser images. */
export async function loadProductGeometry(file) {
  const {MeshoptDecoder} = await import(new URL('vendor/meshopt/meshopt_decoder.module.js', WEB));
  const {GLTFLoader} = await import(await moduleUrl(new URL('vendor/three/addons/loaders/GLTFLoader.js', WEB)));
  const raw = readProductAsset(file), length = raw.readUInt32LE(12);
  const json = JSON.parse(raw.subarray(20, 20 + length).toString('utf8'));
  json.materials = (json.materials || []).map(material => ({name: material.name}));
  delete json.images;
  delete json.textures;
  const text = Buffer.from(JSON.stringify(json));
  const padded = Buffer.alloc(Math.ceil(text.length / 4) * 4, 0x20);
  text.copy(padded);
  const header = Buffer.from(raw.subarray(0, 12)), chunk = Buffer.alloc(8);
  const binary = raw.subarray(20 + length);
  header.writeUInt32LE(20 + padded.length + binary.length, 8);
  chunk.writeUInt32LE(padded.length);
  chunk.writeUInt32LE(0x4e4f534a, 4);
  const bytes = Buffer.concat([header, chunk, padded, binary]);
  return new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
    .parseAsync(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), '');
}

export function disposeProductGeometry(root) {
  const geometry = new Set(), materials = new Set();
  root.traverse(node => {
    if (node.geometry) geometry.add(node.geometry);
    for (const material of [].concat(node.material || [])) materials.add(material);
  });
  for (const item of geometry) item.dispose();
  for (const item of materials) item.dispose();
}
