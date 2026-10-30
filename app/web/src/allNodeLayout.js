export const NODE_KINDS = ['Account', 'Entity', 'Bank'];

export function nodeRanges(catalog) {
  let start = 0;
  return catalog.datasets.filter(d => d.available).flatMap(dataset => NODE_KINDS.map(kind => {
    const count = dataset[kind];
    if (!Number.isSafeInteger(count) || count < 0) throw new Error('Invalid source node count');
    const range = {dataset:dataset.dataset, kind, start, count};
    start += count;
    return range;
  }));
}

export function nodeAddress(ranges, index) {
  if (!Number.isSafeInteger(index) || index < 0) return null;
  const range = ranges.find(r => index >= r.start && index < r.start + r.count);
  return range ? {dataset:range.dataset, kind:range.kind, ordinal:index-range.start} : null;
}

// ---- Bank-centred 3D placement -------------------------------------------------------------
// Each bank is a clump: its accounts (contiguous ordinals, see /api/layout) sit in a small ball around it,
// the bank node is the clump centre, and an entity sits in a shell around its primary bank (the bank holding
// most of its accounts). Datasets are separate balls along X. Where a bank lands inside its dataset ball
// is a stable pseudo-random choice, NOT graph structure; only the membership (account -> bank) is real.
export function hash32(x) {
  x = Math.imul(x ^ (x >>> 16), 0x7feb352d); x = Math.imul(x ^ (x >>> 15), 0x846ca68b);
  return (x ^ (x >>> 16)) >>> 0;
}
const unit = (index, k, seed) => hash32((Math.imul(index, 3) + k + 1 + Math.imul(seed, 104729)) | 0) / 4294967295;

export function datasetBalls(catalog, gap = 1.5) {
  const available = catalog.datasets.filter(d => d.available);
  const maxAccounts = Math.max(1, ...available.map(d => d.Account));
  return available.map((d, i) => ({
    dataset: d.dataset, accounts: d.Account, entities: d.Entity, banks: d.Bank,
    center: [(i - (available.length - 1) / 2) * gap, 0, 0],
    radius: 0.62 * Math.cbrt(d.Account / maxAccounts) + 0.08,
  }));
}

// One RGBA texel per bank: xyz = clump centre, w = clump radius (grows with the cube root of its accounts).
export function bankTexels(counts, ball, seed = 0) {
  const total = Math.max(1, counts.reduce((a, b) => a + b, 0)), out = new Float32Array(counts.length * 4);
  counts.forEach((count, i) => {
    const cosT = 2 * unit(i, 0, seed) - 1, sinT = Math.sqrt(Math.max(0, 1 - cosT * cosT)), phi = 2 * Math.PI * unit(i, 1, seed);
    const distance = Math.cbrt(unit(i, 2, seed)) * ball.radius;
    out.set([ball.center[0] + sinT * Math.cos(phi) * distance, ball.center[1] + cosT * distance, ball.center[2] + sinT * Math.sin(phi) * distance,
      Math.max(0.0012, 0.55 * ball.radius * Math.cbrt(count / total))], i * 4);
  });
  return out;
}

export function parseLayout(buffer, expected) {
  if (new Uint8Array(new Uint32Array([1]).buffer)[0] !== 1) throw new Error('Layout feed needs a little-endian browser');
  const values = new Int32Array(buffer), banks = values[0], entities = values[1];
  if (!(banks > 0) || !(entities >= 0) || values.length !== 2 + banks + entities) throw new Error('Layout feed has an unexpected size');
  const counts = values.subarray(2, 2 + banks), primary = values.subarray(2 + banks);
  if (counts.reduce((a, b) => a + b, 0) !== expected.accounts || entities !== expected.entities || banks !== expected.banks) throw new Error('Layout feed does not reconcile to the catalog');
  if (primary.some(p => p < -1 || p >= banks)) throw new Error('Layout feed references a bank out of range');
  return {counts, primary};
}

// Global bank index for every vertex (vertex order = nodeRanges order: per dataset Account, Entity, Bank).
export function vertexBanks(ranges, layouts) {
  const total = ranges.reduce((s, r) => s + r.count, 0), out = new Int32Array(total), offsets = {};
  let next = 0;
  for (const dataset of Object.keys(layouts)) { offsets[dataset] = next; next += layouts[dataset].counts.length; }
  for (const range of ranges) {
    const layout = layouts[range.dataset], base = offsets[range.dataset];
    if (range.kind === 'Account') {
      let cursor = range.start;
      layout.counts.forEach((count, bank) => { out.fill(base + bank, cursor, cursor + count); cursor += count; });
    } else if (range.kind === 'Entity') {
      for (let j = 0; j < range.count; j++) out[range.start + j] = base + Math.max(0, layout.primary[j]);
    } else {
      for (let j = 0; j < range.count; j++) out[range.start + j] = base + j;
    }
  }
  return {banks: out, offsets, totalBanks: next};
}

// Column-major 3x3 rotation, applied as Rz * Rx * Ry (degrees), for WebGL and JS projection.
export function rotationMatrix(rxDeg, ryDeg, rzDeg) {
  const [a, b, g] = [rxDeg, ryDeg, rzDeg].map(d => d * Math.PI / 180);
  const [ca, sa, cb, sb, cg, sg] = [Math.cos(a), Math.sin(a), Math.cos(b), Math.sin(b), Math.cos(g), Math.sin(g)];
  const rx = [[1, 0, 0], [0, ca, -sa], [0, sa, ca]], ry = [[cb, 0, sb], [0, 1, 0], [-sb, 0, cb]], rz = [[cg, -sg, 0], [sg, cg, 0], [0, 0, 1]];
  const mul = (p, q) => p.map((row, i) => q[0].map((_, j) => row.reduce((s, _v, k) => s + p[i][k] * q[k][j], 0)));
  const r = mul(rz, mul(rx, ry));
  return {rows: r, glColumnMajor: new Float32Array([r[0][0], r[1][0], r[2][0], r[0][1], r[1][1], r[2][1], r[0][2], r[1][2], r[2][2]])};
}
export const rotate = (rows, v) => rows.map(row => row[0] * v[0] + row[1] * v[1] + row[2] * v[2]);
export const PERSPECTIVE_DISTANCE = 3.2;
