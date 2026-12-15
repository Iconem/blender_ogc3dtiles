// node dump.mjs <tileset.json> [output.glb | output.gltf] --geometric-error 0.2 [--bbox w,s,minH,e,n,maxH] [--chunk-max-MB 1000]
// Setup, outputs and limits: README.md beside this file.
// Coarsest set of tiles whose geometricError <= target. Each branch stops at its first match, so levels never overlap.
import fs from 'node:fs';
import path from 'node:path';
import { parseArgs } from 'node:util';
import { Document, Logger, NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { compactPrimitive, dequantize, mergeDocuments, prune, unpartition } from '@gltf-transform/functions';
import { MeshoptDecoder } from 'meshoptimizer';

const USAGE = `node dump.mjs <tileset.json> [output] [options]
  --input <url>             the tileset, if not given first
  --output <file>           .glb: one file, up to 4 GB; .gltf: chunks; none: count only
  --geometric-error <m>     largest geometric error to accept (default 0, full detail)
  --bbox <w,s,minH,e,n,maxH>                 clip box: EPSG:4326 degrees, and metres above the ellipsoid
  --bbox-ecef <minX,minY,minZ,maxX,maxY,maxZ>    clip box: globe metres, EPSG:4978
  --bbox-local <minX,minY,minZ,maxX,maxY,maxZ>   clip box: metres in the local frame, Z up
  --chunk-max-MB <MB>       largest chunk of a .gltf (default 1000)`;
const fail = m => { console.error(m); process.exit(1); };
let opt, positionals;
try {
  // option names in any case; "--bbox -1,2,..." joined with "=" as parseArgs takes a leading "-" for an option
  const args = process.argv.slice(2).map(a => a.startsWith('--') ? a.replace(/^--[^=]+/, x => x.toLowerCase()) : a);
  for (let i = args.length - 1; i > 0; i--) if (/^-[\d.]/.test(args[i]) && /^--[^=]+$/.test(args[i - 1])) args.splice(i - 1, 2, `${args[i - 1]}=${args[i]}`);
  const names = ['input', 'output', 'geometric-error', 'bbox', 'bbox-ecef', 'bbox-local', 'chunk-max-mb'];
  ({ values: opt, positionals } = parseArgs({ args, allowPositionals: true, options: { help: { type: 'boolean' }, ...Object.fromEntries(names.map(n => [n, { type: 'string' }])) } }));
} catch (e) { fail(`${e.message}\n\n${USAGE}`); }
const root = opt.input ?? positionals.shift(), out = opt.output ?? positionals.shift();
const target = Number(opt['geometric-error'] ?? 0), maxMB = Number(opt['chunk-max-mb'] ?? 1000);
const boxes = ['bbox', 'bbox-ecef', 'bbox-local'].filter(n => opt[n] !== undefined);
const geo = boxes[0] === 'bbox', ecef = boxes[0] === 'bbox-ecef', boxText = opt[boxes[0]];
const bbox = boxText?.split(',').map(x => x.trim() ? Number(x) : NaN);
if (opt.help || !root) fail(USAGE);
if (positionals.length) fail(`Not understood: ${positionals.join(' ')}\n\n${USAGE}`);
if (!(target >= 0)) fail('--geometric-error is a number of metres, 0 or more');
if (!(maxMB > 0 && maxMB <= 4000)) fail('--chunk-max-MB is between 0 and 4000');
if (out && !/\.(glb|gltf)$/.test(out)) fail('The output is a .glb or a .gltf');
if (boxes.length > 1) fail(`Give only one of ${boxes.map(n => `--${n}`).join(', ')}`);
if (bbox && (bbox.length !== 6 || bbox.some(x => !Number.isFinite(x)) || [0, 1, 2].some(i => bbox[i] >= bbox[i + 3]))) fail('A box is six numbers: the three minimums, then the three maximums');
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
const at = (m, x, y, z) => [0, 1, 2].map(i => m[i]*x + m[4+i]*y + m[8+i]*z + m[12+i]);
const inverse = m => {                                // of an affine matrix
  const [a,b,c,,d,e,f,,g,h,i] = m, A = e*i-f*h, B = f*g-d*i, C = d*h-e*g, D = a*A + b*B + c*C;
  const r = [A, c*h-b*i, b*f-c*e, 0, B, a*i-c*g, c*d-a*f, 0, C, b*g-a*h, a*e-b*d, 0].map(x => x / D);
  return [...r, ...[0, 1, 2].map(k => -(r[k]*m[12] + r[4+k]*m[13] + r[8+k]*m[14])), 1];
};
const A = 6378137, E2 = 0.0066943799901413165, DEG = 180 / Math.PI;   // WGS 84
const toDegrees = ([x, y, z]) => {                    // globe metres to longitude, latitude, height
  const p = Math.hypot(x, y); let lat = Math.atan2(z, p * (1 - E2)), n;
  for (let i = 0; i < 4; i++) { n = A / Math.sqrt(1 - E2 * Math.sin(lat) ** 2); lat = Math.atan2(z + E2 * n * Math.sin(lat), p); }
  return [Math.atan2(y, x) * DEG, lat * DEG, p * Math.cos(lat) + z * Math.sin(lat) - A * A / n];
};
const toGlobe = (lon, lat, h) => { const n = A / Math.sqrt(1 - E2 * Math.sin(lat) ** 2);
  return [(n + h) * Math.cos(lat) * Math.cos(lon), (n + h) * Math.cos(lat) * Math.sin(lon), (n * (1 - E2) + h) * Math.sin(lat)]; };
const fileName = u => path.posix.basename(new URL(u).pathname);
const fmt = x => Math.round(x).toLocaleString('en');

// `placement` takes the local frame to the globe: the root transform or, when the root has none, the first transform that
// lands on the globe. It is reported, not applied: globe coordinates do not fit 32-bit vertices.
let placement, toLocal;
const onGlobe = p => Math.hypot(...p) > 6e6;
const setPlacement = m => { placement = m; toLocal = inverse(m); };
const toBox = p => geo ? toDegrees(p) : ecef ? p : at(toLocal, ...p);   // globe or world metres to the coordinates of the clip box

// Where a bounding volume stands against the clip box: 'out', 'in' or 'across'
function against(bv, m) {
  if (!bbox || (!geo && !ecef && !placement)) return 'across';
  let pts = [], pad = 0; const s = [-1, 0, 1], grid = s.flatMap(a => s.flatMap(b => s.map(c => [a, b, c])));
  if (bv?.box) { const b = bv.box, axes = [b[3],b[4],b[5],0, b[6],b[7],b[8],0, b[9],b[10],b[11],0, b[0],b[1],b[2],1];
    pts = grid.map(g => at(m, ...at(axes, ...g))); }
  else if (bv?.region) { const [w, so, e, n, lo, hi] = bv.region, mid = (a, b, t) => (a + b) / 2 + t * (b - a) / 2;
    pts = grid.map(g => toGlobe(mid(w, e, g[0]), mid(so, n, g[1]), mid(lo, hi, g[2]))); }
  else if (bv?.sphere) { const [x, y, z, r] = bv.sphere; pts = grid.map(g => at(m, x + r*g[0], y + r*g[1], z + r*g[2])); }
  else return 'across';
  const size = Math.hypot(...[0, 1, 2].map(i => Math.max(...pts.map(p => p[i])) - Math.min(...pts.map(p => p[i]))));
  if (size > 2e5) return 'across';                    // the curve of the globe matters: do not judge from a few points
  pts = pts.map(toBox); pad = geo ? 0.01 * size + size * size / 5e7 : 0.001 * size;
  const d = geo ? [pad / 1.1e5 / Math.max(0.01, Math.cos(pts[13][1] / DEG)), pad / 1.1e5, pad] : [pad, pad, pad];
  const lo = [0, 1, 2].map(i => Math.min(...pts.map(p => p[i])) - d[i]), hi = [0, 1, 2].map(i => Math.max(...pts.map(p => p[i])) + d[i]);
  if ([0, 1, 2].some(i => hi[i] < bbox[i] || lo[i] > bbox[i + 3])) return 'out';
  return [0, 1, 2].every(i => lo[i] >= bbox[i] && hi[i] <= bbox[i + 3]) ? 'in' : 'across';
}

// 1. Walk the tileset. `branch` is the tree of visited tiles: { own: kept contents, children, name }
const top = { own: [], children: [], name: 'root' };
const first = (await json(root)).root;
let jsons = 1, todo = [{ base: root, t: first, m: I, branch: top }];
if (first.transform) setPlacement(first.transform);
else if (!first.boundingVolume?.region && !onGlobe((first.boundingVolume?.box ?? first.boundingVolume?.sphere ?? [0, 0, 0]).slice(0, 3))) setPlacement(I);
while (todo.length) {
  for (const { t, m } of todo) if (!placement && t.transform) { const w = mul(m, t.transform); if (onGlobe(w.slice(12, 15))) setPlacement(w); }
  const next = await pool(todo, async ({ base, t, m, branch, refine }) => {
    if (t.implicitTiling) throw Error('implicit tiling is not supported');
    refine = t.refine ?? refine;
    if (t.transform) m = mul(m, t.transform);
    const side = against(t.boundingVolume, m);
    if (side === 'out') return [];
    const uris = (t.contents ?? (t.content ? [t.content] : [])).map(c => new URL(c.uri ?? c.url, base).href);
    const ext = uris.filter(u => new URL(u).pathname.endsWith('.json')), own = uris.filter(u => !ext.includes(u));
    if (own.length) branch.name = path.parse(fileName(own[0])).name;
    const stop = t.geometricError <= target && !ext.length, leaf = !t.children?.length && !ext.length;
    if (stop || leaf || refine === 'ADD') own.forEach(url => branch.own.push({ url, m, side }));
    if (stop) return [];
    const grow = () => { const b = { own: [], children: [], name: branch.name }; branch.children.push(b); return b; };
    const inner = await Promise.all(ext.map(async u => { const b = grow(); jsons++; return { base: u, t: (await json(u)).root, m, refine, branch: b }; }));
    return [...inner, ...(t.children ?? []).map(c => ({ base, t: c, m, refine, branch: grow() }))];
  });
  todo = next.flat();
}
if (!placement) setPlacement(I);

// 2. Size and triangles of every kept tile once decoded, from the header of its .glb
const tilesOf = b => [...b.own, ...b.children.flatMap(tilesOf)];
const keep = tilesOf(top);
if (!keep.length) fail(bbox ? 'No tile touches the box.' : 'No tile found.');
keep.forEach(k => { k.m = mul(toLocal, k.m); });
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
if (keep.some(k => k.side !== 'in') && bbox) console.log('  whole tiles; triangles outside the box are dropped when writing');

// 3. Build one .glb from a list of tiles
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
const trianglesOf = doc => doc.getRoot().listMeshes().flatMap(me => me.listPrimitives()).reduce((s, p) => s + (p.getMode() === 4 ? (p.getIndices() ?? p.getAttribute('POSITION')).getCount() / 3 : 0), 0);

// Drop the triangles (lines, points) whose extent misses the clip box. Triangles on its faces stay whole.
function clip(doc, m) {
  for (const node of doc.getRoot().listNodes()) {
    const mesh = node.getMesh();
    if (!mesh || mesh.listParents().filter(p => p.propertyType === 'Node').length > 1) continue;
    const w = mul(mul(placement, mul(m, ZUP)), node.getWorldMatrix()), local = mul(mul(m, ZUP), node.getWorldMatrix());
    for (const p of mesh.listPrimitives()) {
      const n = { 0: 1, 1: 2, 4: 3 }[p.getMode()];
      if (!n) continue;
      const pos = p.getAttribute('POSITION'), count = pos.getCount(), xyz = new Float64Array(count * 3), el = [];
      for (let i = 0; i < count; i++) { pos.getElement(i, el); xyz.set(geo ? toDegrees(at(w, ...el)) : at(ecef ? w : local, ...el), i * 3); }
      const ids = p.getIndices()?.getArray() ?? Uint32Array.from({ length: count }, (_, i) => i), kept = [];
      for (let t = 0; t + n <= ids.length; t += n) {
        let touches = true;
        for (let a = 0; a < 3 && touches; a++) {
          let lo = Infinity, hi = -Infinity;
          for (let k = 0; k < n; k++) { const v = xyz[ids[t + k] * 3 + a]; if (v < lo) lo = v; if (v > hi) hi = v; }
          touches = hi >= bbox[a] && lo <= bbox[a + 3];
        }
        if (touches) for (let k = 0; k < n; k++) kept.push(ids[t + k]);
      }
      if (kept.length === ids.length) continue;
      if (!kept.length) { p.dispose(); continue; }
      p.setIndices(doc.createAccessor().setType('SCALAR').setArray(new Uint32Array(kept)).setBuffer(doc.getRoot().listBuffers()[0]));
      compactPrimitive(p);
    }
    if (!mesh.listPrimitives().length) mesh.dispose();
  }
}

async function build(tiles, name) {                   // { glb, tris }, or null when the box leaves nothing
  const docs = await pool(tiles, async k => { const d = await io.readBinary(await get(k.url)); if (bbox && k.side !== 'in') clip(d, k.m); return d; });
  const doc = new Document().setLogger(new Logger(Logger.Verbosity.WARN)), scene = doc.createScene(name);
  docs.forEach((d, i) => {
    if (!d.getRoot().listMeshes().length) return;
    const map = mergeDocuments(doc, d), node = doc.createNode(fileName(tiles[i].url)).setMatrix(mul(mul(YUP, tiles[i].m), ZUP));
    for (const s of d.getRoot().listScenes()) { for (const c of s.listChildren()) node.addChild(map.get(c)); map.get(s).dispose(); }
    scene.addChild(node);
  });
  if (!scene.listChildren().length) return null;
  await doc.transform(dequantize(), ...(bbox ? [prune({ keepAttributes: true, keepSolidTextures: true, keepExtras: true })] : []), unpartition());
  doc.getRoot().listExtensionsUsed().filter(e => /meshopt|quantization/.test(e.extensionName)).forEach(e => e.dispose());
  const bytes = doc.getRoot().listAccessors().reduce((s, a) => s + a.getByteLength(), 0) + doc.getRoot().listTextures().reduce((s, t) => s + (t.getImage()?.byteLength ?? 0), 0);
  if (bytes > GLB_LIMIT * 0.97) fail(`${name}: too large for one .glb (4 GB)`);
  scene.setExtras({ rootTransform: placement });
  doc.getRoot().setDefaultScene(scene).getAsset().extras = { rootTransform: placement };
  return { glb: await io.writeBinary(doc), tris: trianglesOf(doc) };
}

// 4a. One .glb
if (out?.endsWith('.glb')) {
  if (!bbox && total > GLB_LIMIT * 0.97) fail('Too large for one .glb (4 GB): give a .gltf name to write chunks.');
  const r = await build(keep, 'tiles') ?? fail('No triangle in the box.');
  fs.writeFileSync(out, r.glb);
  console.log(`${out}: ${fmt(r.tris)} triangles, ${fmt(r.glb.length / 1e6)} MB`);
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
  if (fs.existsSync(folder) && fs.readdirSync(folder).length) fail(`${folder} is not empty`);
  fs.mkdirSync(folder, { recursive: true });

  // One .gltf over all of them: the chunk's JSON with its indices shifted, the .glb itself as the buffer
  const all = { asset: { version: '2.0', generator: 'dump-tiles', extras: { rootTransform: placement } }, scene: 0, scenes: [{ name: 'tiles', nodes: [], extras: { rootTransform: placement } }], buffers: [] };
  const lists = ['bufferViews', 'accessors', 'images', 'samplers', 'textures', 'materials', 'meshes', 'nodes'];
  lists.forEach(l => all[l] = []);
  const used = new Set(), shift = (o, key, by) => { if (o?.[key] !== undefined) o[key] += by; };
  const deep = (o, key, by) => { if (o && typeof o === 'object') for (const k in o) k === key && typeof o[k] === 'number' ? o[k] += by : k !== 'extras' && deep(o[k], key, by); };
  let tris = 0;
  for (const c of chunks) {
    const built = await build(c.tiles, c.name);
    if (!built) continue;
    const { glb } = built, i = all.buffers.length; tris += built.tris;
    const file = `${String(i).padStart(3, '0')}_${c.name}.glb`;
    fs.writeFileSync(path.join(folder, file), glb);
    const n = new DataView(glb.buffer, glb.byteOffset).getUint32(12, true), start = 28 + n;
    const g = JSON.parse(new TextDecoder().decode(glb.subarray(20, 20 + n)));
    const base = Object.fromEntries(lists.map(l => [l, all[l].length]));
    for (const v of g.bufferViews ?? []) { v.buffer = i; v.byteOffset = (v.byteOffset ?? 0) + start; }
    for (const a of g.accessors ?? []) [a, a.sparse?.indices, a.sparse?.values].forEach(o => shift(o, 'bufferView', base.bufferViews));
    for (const o of g.images ?? []) shift(o, 'bufferView', base.bufferViews);
    for (const o of g.textures ?? []) { deep(o, 'source', base.images); shift(o, 'sampler', base.samplers); }
    for (const o of g.materials ?? []) deep(o, 'index', base.textures);
    for (const p of (g.meshes ?? []).flatMap(me => me.primitives)) {
      for (const set of [p.attributes, ...(p.targets ?? [])]) for (const k in set) set[k] += base.accessors;
      shift(p, 'indices', base.accessors); shift(p, 'material', base.materials);
    }
    for (const o of g.nodes ?? []) { shift(o, 'mesh', base.meshes); if (o.children) o.children = o.children.map(x => x + base.nodes); }
    for (const l of lists) for (const o of g[l] ?? []) all[l].push(o);
    all.buffers.push({ uri: `${encodeURIComponent(path.basename(folder))}/${encodeURIComponent(file)}`, byteLength: glb.length });
    all.nodes.push({ name: c.name, children: g.scenes[0].nodes.map(x => x + base.nodes) });   // one parent node per chunk
    all.scenes[0].nodes.push(all.nodes.length - 1);
    g.extensionsUsed?.forEach(e => used.add(e));
    console.log(`  ${file}: ${fmt(c.tiles.length)} tiles, ${fmt(built.tris)} triangles, ${fmt(glb.length / 1e6)} MB`);
  }
  if (!all.buffers.length) fail('No triangle in the box.');
  if (used.size) all.extensionsUsed = [...used];
  lists.forEach(l => { if (!all[l].length) delete all[l]; });
  fs.writeFileSync(out, JSON.stringify(all));
  console.log(`${out}: ${all.buffers.length} chunks, ${fmt(tris)} triangles, ${fmt(sum(all.buffers, 'byteLength') / 1e6)} MB`);
}
