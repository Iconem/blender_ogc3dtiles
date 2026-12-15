// node dump.mjs <tileset.json> <max geometric error, m> [out.glb]   (no out.glb: only count)
// Setup and limits: README.md beside this file.
// Coarsest set of tiles whose geometricError <= target. Each branch stops at its first match, so levels never overlap.
// Handles REPLACE and ADD, external tilesets, per-tile transforms. Not: implicit tiling, b3dm, Draco, sphere/region clipping.
import { Document, NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { mergeDocuments, dequantize, unpartition } from '@gltf-transform/functions';
import { MeshoptDecoder } from 'meshoptimizer';

const [root, target, out] = [process.argv[2], +process.argv[3], process.argv[4]];
const get = async (u, n = 4) => {
  for (;;) try { const r = await fetch(u); if (!r.ok) throw Error(`${r.status} ${u}`); return r; }
  catch (e) { if (!--n) throw e; await new Promise(r => setTimeout(r, 1000)); }
};
const pool = async (xs, f, n = 16) => { const o = []; let i = 0;
  await Promise.all(Array.from({ length: n }, async () => { while (i < xs.length) { const k = i++; o[k] = await f(xs[k]); } })); return o; };
const I = [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1];
const mul = (a, b) => I.map((_, i) => [0,1,2,3].reduce((s, k) => s + a[k*4 + i%4] * b[(i>>2)*4 + k], 0));
const ZUP = [1,0,0,0, 0,0,1,0, 0,-1,0,0, 0,0,0,1], YUP = [1,0,0,0, 0,0,-1,0, 0,1,0,0, 0,0,0,1];

const keep = [];
let jsons = 1, todo = [{ base: root, t: (await (await get(root)).json()).root, m: I, top: true }];
const placement = todo[0].t.transform ?? I;            // the root transform puts the site on the globe: reported, not baked
while (todo.length) {
  const next = await pool(todo, async ({ base, t, m, top, refine }) => {
    if (t.implicitTiling) throw Error('implicit tiling is not supported');
    refine = t.refine ?? refine;
    if (t.transform && !top) m = mul(m, t.transform);
    const uris = (t.contents ?? (t.content ? [t.content] : [])).map(c => new URL(c.uri ?? c.url, base).href);
    const ext = uris.filter(u => new URL(u).pathname.endsWith('.json')), geo = uris.filter(u => !ext.includes(u));
    const stop = t.geometricError <= target && !ext.length, leaf = !t.children?.length && !ext.length;
    if (stop || leaf || refine === 'ADD') geo.forEach(url => keep.push({ url, m, ge: t.geometricError }));
    if (stop) return [];
    const inner = await Promise.all(ext.map(async u => { jsons++; return { base: u, t: (await (await get(u)).json()).root, m, refine }; }));
    return [...inner, ...(t.children ?? []).map(c => ({ base, t: c, m, refine }))];
  });
  todo = next.flat();
}
console.log(`${keep.length} tiles at geometric error <= ${target} m (${jsons} json read)`);
if (out) {
  await MeshoptDecoder.ready;
  const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
  const docs = await pool(keep, async k => io.readBinary(new Uint8Array(await (await get(k.url)).arrayBuffer())));
  const doc = new Document(), scene = doc.createScene('tiles'); let tris = 0;
  docs.forEach((d, i) => {
    const map = mergeDocuments(doc, d), node = doc.createNode(new URL(keep[i].url).pathname.split('/').pop()).setMatrix(mul(mul(YUP, keep[i].m), ZUP));
    for (const s of d.getRoot().listScenes()) { for (const c of s.listChildren()) node.addChild(map.get(c)); map.get(s).dispose(); }
    for (const me of d.getRoot().listMeshes()) for (const p of me.listPrimitives()) tris += (p.getIndices() ?? p.getAttribute('POSITION')).getCount() / 3;
    scene.addChild(node);
  });
  await doc.transform(dequantize(), unpartition());
  doc.getRoot().listExtensionsUsed().filter(e => /meshopt|quantization/.test(e.extensionName)).forEach(e => e.dispose());
  doc.getRoot().setDefaultScene(scene).getAsset().extras = { rootTransform: placement };
  await io.write(out, doc);
  console.log(`${out}: ${tris.toLocaleString('en')} triangles`);
}
