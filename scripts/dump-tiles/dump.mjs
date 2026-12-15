// node dump.mjs <tileset.json> <max geometric error, m> [out.glb | out.gltf] [max MB per chunk, default 1000]
// Setup, outputs and limits: README.md beside this file.
// Coarsest set of tiles whose geometricError <= target. Each branch stops at its first match, so levels never overlap.
import fs from 'node:fs';
import path from 'node:path';
import { Document, NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { mergeDocuments, dequantize, unpartition } from '@gltf-transform/functions';
import { MeshoptDecoder } from 'meshoptimizer';

const [root, target, out, maxMB = 1000] = [process.argv[2], +process.argv[3], process.argv[4], +(process.argv[5] ?? 1000)];
if (!root || !(target >= 0) || !(maxMB > 0) || (out && !/\.(glb|gltf)$/.test(out))) {
  console.error('node dump.mjs <tileset.json> <max geometric error, m> [out.glb | out.gltf] [max MB per chunk]');
  process.exit(1);
}
const GLB_LIMIT = 2 ** 32;                            // a .glb stores its length in 32 bits

const get = async (u, headers = {}, n = 4) => {
  for (;;) try { const r = await fetch(u, { headers }); if (!r.ok) throw Error(`${r.status} ${u}`); return new Uint8Array(await r.arrayBuffer()); }
  catch (e) { if (!--n) throw e; await new Promise(r => setTimeout(r, 1000)); }
};
const json = async u => JSON.parse(new TextDecoder().decode(await get(u)));
const pool = async (xs, f, n = 16) => { const o = []; let i = 0;
  await Promise.all(Array.from({ length: n }, async () => { while (i < xs.length) { const k = i++; o[k] = await f(xs[k]); } })); return o; };
const I = [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1];
const mul = (a, b) => I.map((_, i) => [0,1,2,3].reduce((s, k) => s + a[k*4 + i%4] * b[(i>>2)*4 + k], 0));
const ZUP = [1,0,0,0, 0,0,1,0, 0,-1,0,0, 0,0,0,1], YUP = [1,0,0,0, 0,0,-1,0, 0,1,0,0, 0,0,0,1];
const fileName = u => path.posix.basename(new URL(u).pathname);
const fmt = x => Math.round(x).toLocaleString('en');

// 1. Walk the tileset. `branch` is the tree of visited tiles: { own: kept contents, children, name }
const top = { own: [], children: [], name: 'root' };
let jsons = 1, todo = [{ base: root, t: (await json(root)).root, m: I, branch: top, top: true }];
const placement = todo[0].t.transform ?? I;           // the root transform puts the site on the globe: reported, not applied
while (todo.length) {
  const next = await pool(todo, async ({ base, t, m, branch, top, refine }) => {
    if (t.implicitTiling) throw Error('implicit tiling is not supported');
    refine = t.refine ?? refine;
    if (t.transform && !top) m = mul(m, t.transform);
    const uris = (t.contents ?? (t.content ? [t.content] : [])).map(c => new URL(c.uri ?? c.url, base).href);
    const ext = uris.filter(u => new URL(u).pathname.endsWith('.json')), geo = uris.filter(u => !ext.includes(u));
    if (geo.length) branch.name = path.parse(fileName(geo[0])).name;
    const stop = t.geometricError <= target && !ext.length, leaf = !t.children?.length && !ext.length;
    if (stop || leaf || refine === 'ADD') geo.forEach(url => branch.own.push({ url, m }));
    if (stop) return [];
    const grow = () => { const b = { own: [], children: [], name: branch.name }; branch.children.push(b); return b; };
    const inner = await Promise.all(ext.map(async u => { const b = grow(); jsons++; return { base: u, t: (await json(u)).root, m, refine, branch: b }; }));
    return [...inner, ...(t.children ?? []).map(c => ({ base, t: c, m, refine, branch: grow() }))];
  });
  todo = next.flat();
}

// 2. Size and triangles of every kept tile once decoded, from the header of its .glb
const tilesOf = b => [...b.own, ...b.children.flatMap(tilesOf)];
const keep = tilesOf(top);
await pool(keep, async k => {
  const head = n => get(k.url, { Range: `bytes=0-${n - 1}` });
  let b = await head(16384), v = new DataView(b.buffer);
  if (v.getUint32(0, true) !== 0x46546c67) throw Error(`not a .glb: ${k.url}`);
  const n = v.getUint32(12, true);
  if (b.length < 20 + n) b = await head(20 + n);
  const g = JSON.parse(new TextDecoder().decode(b.subarray(20, 20 + n)));
  if (g.extensionsUsed?.includes('KHR_draco_mesh_compression')) throw Error('Draco is not supported');
  const width = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }, index = new Set();
  k.tris = 0;
  for (const p of (g.meshes ?? []).flatMap(me => me.primitives)) {
    if (p.indices !== undefined) index.add(p.indices);
    if ((p.mode ?? 4) === 4) k.tris += g.accessors[p.indices ?? p.attributes.POSITION].count / 3;
  }
  k.bytes = 2000 + n                                  // JSON of the tile, rounded up
    + (g.accessors ?? []).reduce((s, a, i) => s + a.count * (index.has(i) ? (a.componentType === 5125 ? 4 : 2) : 4 * (width[a.type] ?? 16)), 0)
    + (g.images ?? []).reduce((s, im) => s + (g.bufferViews[im.bufferView]?.byteLength ?? 0), 0);
}, 32);
const sum = (ks, f) => ks.reduce((s, k) => s + k[f], 0);
const total = sum(keep, 'bytes');
console.log(`${fmt(keep.length)} tiles at geometric error <= ${target} m: ${fmt(sum(keep, 'tris'))} triangles, about ${fmt(total / 1e6)} MB decoded (${jsons} json read)`);

// 3. Build one .glb from a list of tiles
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
async function build(tiles, name) {
  const docs = await pool(tiles, async k => io.readBinary(await get(k.url)));
  const doc = new Document(), scene = doc.createScene(name);
  docs.forEach((d, i) => {
    const map = mergeDocuments(doc, d), node = doc.createNode(fileName(tiles[i].url)).setMatrix(mul(mul(YUP, tiles[i].m), ZUP));
    for (const s of d.getRoot().listScenes()) { for (const c of s.listChildren()) node.addChild(map.get(c)); map.get(s).dispose(); }
    scene.addChild(node);
  });
  await doc.transform(dequantize(), unpartition());
  doc.getRoot().listExtensionsUsed().filter(e => /meshopt|quantization/.test(e.extensionName)).forEach(e => e.dispose());
  doc.getRoot().setDefaultScene(scene).getAsset().extras = { rootTransform: placement };
  return io.writeBinary(doc);
}

// 4a. One .glb
if (out?.endsWith('.glb')) {
  if (total > GLB_LIMIT * 0.95) { console.error('Too large for one .glb (4 GB): give a .gltf name to write chunks.'); process.exit(1); }
  fs.writeFileSync(out, await build(keep, 'tiles'));
}

// 4b. Chunks: go down the tileset until a branch fits, so chunks are whole branches and can come from different levels
if (out?.endsWith('.gltf')) {
  const max = maxMB * 1e6, chunks = [];
  const cut = b => {
    const tiles = tilesOf(b);
    if (!tiles.length) return;
    if (sum(tiles, 'bytes') <= max || !b.children.length) chunks.push({ name: b.name, tiles });
    else { if (b.own.length) chunks.push({ name: b.name, tiles: b.own }); b.children.forEach(cut); }
  };
  cut(top);
  const folder = out.replace(/\.gltf$/, '_chunks');
  if (fs.existsSync(folder) && fs.readdirSync(folder).length) { console.error(`${folder} is not empty`); process.exit(1); }
  fs.mkdirSync(folder, { recursive: true });

  // One .gltf over all of them: the chunk's JSON with its indices shifted, the .glb itself as the buffer
  const all = { asset: { version: '2.0', generator: 'dump-tiles', extras: { rootTransform: placement } }, scene: 0, scenes: [{ name: 'tiles', nodes: [] }], buffers: [] };
  const lists = ['bufferViews', 'accessors', 'images', 'samplers', 'textures', 'materials', 'meshes', 'nodes'];
  lists.forEach(l => all[l] = []);
  const used = new Set(), shift = (o, key, by) => { if (o?.[key] !== undefined) o[key] += by; };
  const deep = (o, key, by) => { if (o && typeof o === 'object') for (const k in o) k === key && typeof o[k] === 'number' ? o[k] += by : k !== 'extras' && deep(o[k], key, by); };
  for (const [i, c] of chunks.entries()) {
    const file = `${String(i).padStart(3, '0')}_${c.name}.glb`, glb = await build(c.tiles, c.name);
    fs.writeFileSync(path.join(folder, file), glb);
    const n = new DataView(glb.buffer, glb.byteOffset).getUint32(12, true), start = 28 + n;
    const g = JSON.parse(new TextDecoder().decode(glb.subarray(20, 20 + n)));
    const at = Object.fromEntries(lists.map(l => [l, all[l].length]));
    for (const v of g.bufferViews ?? []) { v.buffer = i; v.byteOffset = (v.byteOffset ?? 0) + start; }
    for (const a of g.accessors ?? []) [a, a.sparse?.indices, a.sparse?.values].forEach(o => shift(o, 'bufferView', at.bufferViews));
    for (const o of g.images ?? []) shift(o, 'bufferView', at.bufferViews);
    for (const o of g.textures ?? []) { deep(o, 'source', at.images); shift(o, 'sampler', at.samplers); }
    for (const o of g.materials ?? []) deep(o, 'index', at.textures);
    for (const p of (g.meshes ?? []).flatMap(me => me.primitives)) {
      for (const set of [p.attributes, ...(p.targets ?? [])]) for (const k in set) set[k] += at.accessors;
      shift(p, 'indices', at.accessors); shift(p, 'material', at.materials);
    }
    for (const o of g.nodes ?? []) { shift(o, 'mesh', at.meshes); if (o.children) o.children = o.children.map(x => x + at.nodes); }
    for (const l of lists) for (const o of g[l] ?? []) all[l].push(o);
    all.buffers.push({ uri: `${encodeURIComponent(path.basename(folder))}/${encodeURIComponent(file)}`, byteLength: glb.length });
    all.nodes.push({ name: c.name, children: g.scenes[0].nodes.map(x => x + at.nodes) });   // one parent node per chunk
    all.scenes[0].nodes.push(all.nodes.length - 1);
    g.extensionsUsed?.forEach(e => used.add(e));
    console.log(`  ${file}: ${fmt(c.tiles.length)} tiles, ${fmt(sum(c.tiles, 'tris'))} triangles, ${fmt(glb.length / 1e6)} MB`);
  }
  if (used.size) all.extensionsUsed = [...used];
  lists.forEach(l => { if (!all[l].length) delete all[l]; });
  fs.writeFileSync(out, JSON.stringify(all));
  console.log(`${out}: ${chunks.length} chunks, ${fmt(sum(all.buffers, 'byteLength') / 1e6)} MB`);
}
