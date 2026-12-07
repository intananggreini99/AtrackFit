// Data besar (graf jalan, medan polusi per jam) disimpan di luar React dalam objek G agar larik bertipe tidak
// disalin pada setiap render. Komponen dirender ulang lewat penghitung versi di store (dataVer, fieldVer).
import { ispu } from './ispu';

export const DASAR = 'data/';
export const G = {
  D: null, graf: null, M: null, NS: 0, NN: 0, NX: null, NY: null, segOff: null, SX: null, SY: null, SLL: null, mid: null, adj: null,
  P25: null, NO2: null, EV: [], userEv: [], KEC: [], segKec: null, TP: null, H: [], HM: null,
  FI: new Int16Array(0), FP: new Float32Array(0), fieldKey: -1,
};

const b64 = (s, T) => { if (typeof s !== 'string') return s; const bin = atob(s), u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i); return new T(u.buffer); };

// larik besar dimampatkan di JSON: 'gz:' + base64(gzip); geometri berupa selisih koordinat berurutan
async function bukaGz(o, k, T, delta) {
  const s = o[k];
  if (typeof s !== 'string' || !s.startsWith('gz:')) return;
  const bin = atob(s.slice(3)), u = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
  const buf = await new Response(new Blob([u]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  const a = new T(buf);
  if (delta) for (let i = 2; i < a.length; i += 2) { a[i] += a[i - 2]; a[i + 1] += a[i - 1]; }
  o[k] = a;
}

export function ambilJSON(nama, segar) {
  return fetch(DASAR + nama + (segar ? `?t=${Date.now()}` : ''), { cache: segar ? 'no-store' : 'default' })
    .then(r => { if (!r.ok) throw new Error(`${nama}: HTTP ${r.status}`); return r.json(); });
}

export const toLL = (x, y) => [x / G.M.kx + G.M.lon0, y / G.M.ky + G.M.lat0];
export const toXY = (lon, lat) => [(lon - G.M.lon0) * G.M.kx, (lat - G.M.lat0) * G.M.ky];

export async function pasangGraf(d) {
  await Promise.all([bukaGz(d.node, 'q', Int32Array), bukaGz(d.seg, 'pts', Int32Array, true), bukaGz(d.seg, 'off', Int32Array)]);
  const tA = (x, T) => (typeof x === 'string' ? b64(x, T) : x);
  const sg = d.seg;
  sg.u = tA(sg.u, Int32Array); sg.v = tA(sg.v, Int32Array); sg.len = tA(sg.len, Int32Array); sg.kelas = tA(sg.kelas, Uint8Array);
  sg.nama = tA(sg.nama, Int32Array); sg.desa = tA(sg.desa, Uint16Array); sg.kab = tA(sg.kab, Uint8Array); sg.induk = tA(sg.induk, Int16Array);
  sg.off = tA(sg.off, Int32Array);
  G.graf = d; G.M = d.meta; G.NS = sg.u.length;
  const M = d.meta, nq = tA(d.node.q, Int32Array);
  G.NN = nq.length / 2; G.NX = new Float64Array(G.NN); G.NY = new Float64Array(G.NN);
  for (let n = 0; n < G.NN; n++) { const [x, y] = toXY(nq[2 * n] / 1e5 + M.qx0, nq[2 * n + 1] / 1e5 + M.qy0); G.NX[n] = x; G.NY[n] = y; }
  const sp = tA(sg.pts, Int32Array), np = sp.length / 2;
  G.segOff = sg.off; G.SX = new Float64Array(np); G.SY = new Float64Array(np); G.SLL = new Array(np);
  for (let i = 0; i < np; i++) {
    const lon = sp[2 * i] / 1e5 + M.qx0, lat = sp[2 * i + 1] / 1e5 + M.qy0;
    G.SLL[i] = [+lon.toFixed(5), +lat.toFixed(5)];
    const [x, y] = toXY(lon, lat); G.SX[i] = x; G.SY[i] = y;
  }
  const NS = G.NS;
  G.mid = new Float64Array(NS * 2); G.adj = Array.from({ length: G.NN }, () => []);
  for (let s = 0; s < NS; s++) {
    const a = G.segOff[s], b = G.segOff[s + 1], m = a + Math.floor((b - a) / 2);
    if (b - a > 2) { G.mid[2 * s] = G.SX[m]; G.mid[2 * s + 1] = G.SY[m]; } else { G.mid[2 * s] = (G.SX[a] + G.SX[b - 1]) / 2; G.mid[2 * s + 1] = (G.SY[a] + G.SY[b - 1]) / 2; }
    G.adj[sg.u[s]].push([s, sg.v[s]]); G.adj[sg.v[s]].push([s, sg.u[s]]);
  }
  G.KEC = []; G.segKec = new Int16Array(NS);
  const kd = d.desa.map(s => s.split(', Kec. ')[1]);
  for (let s = 0; s < NS; s++) { const k = kd[sg.desa[s]]; let i = G.KEC.indexOf(k); if (i < 0) { G.KEC.push(k); i = G.KEC.length - 1; } G.segKec[s] = i; }
}

// data udara per hari dari pipeline Airflow: medan per jam, sensor, SPKU, cuaca, kejadian
export async function pasangUdara(u) {
  await Promise.all([bukaGz(u.jam, 'pm25', Uint8Array), bukaGz(u.jam, 'no2', Uint8Array)]);
  G.P25 = typeof u.jam.pm25 === 'string' ? b64(u.jam.pm25, Uint8Array) : u.jam.pm25;
  G.NO2 = typeof u.jam.no2 === 'string' ? b64(u.jam.no2, Uint8Array) : u.jam.no2;
  G.EV = u.kejadian.map(e => { const [x, y] = toXY(e.lon, e.lat); return { ...e, x, y }; });
  for (const sn of u.sensor) { const [x, y] = toXY(sn.lon, sn.lat); sn.x = x; sn.y = y; }
  for (const g of u.cuaca.grid) { const [x, y] = toXY(g.lon, g.lat); g.x = x; g.y = y; }
  G.D = { ...G.graf, ...u, meta: { ...G.graf.meta, ...u.meta } };
  G.fieldKey = -1;
}

// ---------- medan polusi: dasar per jam (data) + kejadian dihitung tepat waktu
export const evAll = () => G.EV.concat(G.userEv);
export function evCenter(e, t) {
  if (!e.drift) return [e.x, e.y];
  const h = Math.min(23, Math.max(0, Math.floor(t / 60))), A = G.D.cuaca.acuan;
  const ws = (A.angin[h] ?? 5) * 1000 / 60 * 0.25, to = ((A.arah[h] ?? 90) + 180) * Math.PI / 180, m = t - e.t0;
  return [e.x + ws * m * Math.sin(to), e.y + ws * m * Math.cos(to)];
}
export function evAt(x, y, t, smokeOnly) {
  let pm = 0, no2 = 0, co = 0;
  for (const e of evAll()) {
    const tau = (t - e.t0) / e.dur; if (tau <= 0 || tau >= 1) continue;
    if (smokeOnly && !e.jenis.startsWith('pembakaran')) continue;
    const [cx, cy] = evCenter(e, t), d2 = (x - cx) ** 2 + (y - cy) ** 2; if (d2 > 36 * e.r * e.r) continue;
    const f = Math.sin(Math.PI * tau) ** 1.5 * Math.exp(-d2 / (2 * e.r * e.r));
    pm += e.pm * f; no2 += e.no2 * f; co += e.co * f;
  }
  return [pm, no2, co];
}
function baseAt(arr, s, t) { const H = Math.min(23, Math.max(0, t / 60 - 0.5)), h0 = Math.floor(H), h1 = Math.min(23, h0 + 1), f = H - h0; return arr[h0 * G.NS + s] * (1 - f) + arr[h1 * G.NS + s] * f; }
export function segAir(s, t) {
  const [epm, eno2, eco] = evAt(G.mid[2 * s], G.mid[2 * s + 1], t);
  const J = G.D.jam, h = Math.min(23, Math.floor(t / 60)), pm25 = baseAt(G.P25, s, t) + epm, no2 = baseAt(G.NO2, s, t) + eno2;
  const pm10 = pm25 * J.pm10_rasio[h] + 0.25 * epm, co = J.co_latar[h] * 1.05 + Math.max(0, no2 - J.no2_latar[h]) * 20 + eco;
  const sub = { 'PM2.5': ispu('pm25', pm25), 'PM10': ispu('pm10', pm10), 'NO2': ispu('no2', no2), 'CO': ispu('co', co) };
  let dom = 'PM2.5'; for (const k in sub) if (sub[k] > sub[dom]) dom = k;
  return { pm25, pm10, no2, co, ispu: sub[dom], dom, pm10i: sub['PM10'] };
}
// medan seluruh ruas pada waktu t (dihitung ulang tiap 30 detik waktu simulasi); true bila berubah
export function medan(t, paksa) {
  const key = Math.floor(t * 2); if (!paksa && key === G.fieldKey) return false;
  G.fieldKey = key; const FI = new Int16Array(G.NS), FP = new Float32Array(G.NS);
  for (let s = 0; s < G.NS; s++) { const a = segAir(s, t); FI[s] = a.ispu; FP[s] = a.pm25; }
  G.FI = FI; G.FP = FP; return true;
}

// ---------- geometri
export function nearestSeg(x, y) { let best = 0, bd = 1e18; for (let s = 0; s < G.NS; s++) { const d = (G.mid[2 * s] - x) ** 2 + (G.mid[2 * s + 1] - y) ** 2; if (d < bd) { bd = d; best = s; } } return best; }
export function nearestNode(x, y) { let best = 0, bd = 1e18; for (let n = 0; n < G.NN; n++) { const d = (G.NX[n] - x) ** 2 + (G.NY[n] - y) ** 2; if (d < bd) { bd = d; best = n; } } return best; }
export function gridAt(x, y) { const gr = G.D.cuaca.grid; let b = gr[0], bd = 1e18; for (const g of gr) { const d = (g.x - x) ** 2 + (g.y - y) ** 2; if (d < bd) { bd = d; b = g; } } return b; }
export function segCoords(s, rev) { const a = G.segOff[s], b = G.segOff[s + 1], out = []; for (let i = 0; i < b - a; i++) out.push(G.SLL[rev ? b - 1 - i : a + i]); return out; }
export function distSeg(s, x, y) {
  let b = 1e18;
  for (let i = G.segOff[s]; i < G.segOff[s + 1] - 1; i++) {
    const ax = G.SX[i], ay = G.SY[i], dx = G.SX[i + 1] - ax, dy = G.SY[i + 1] - ay, L = dx * dx + dy * dy, t = L ? Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / L)) : 0;
    b = Math.min(b, Math.hypot(ax + t * dx - x, ay + t * dy - y));
  }
  return b;
}
export function buildPoly(r) {
  if (r._poly) return r._poly;
  const xs = [], ys = [], si = [], U = G.graf.seg.u;
  r.segs.forEach((s, i) => {
    const a = G.segOff[s], b = G.segOff[s + 1], rev = U[s] !== r.nodes[i];
    for (let k = 0; k < b - a; k++) { if (xs.length && k === 0) continue; const j = rev ? b - 1 - k : a + k; xs.push(G.SX[j]); ys.push(G.SY[j]); si.push(i); }
  });
  const cum = [0]; for (let i = 1; i < xs.length; i++) cum.push(cum[i - 1] + Math.hypot(xs[i] - xs[i - 1], ys[i] - ys[i - 1]));
  return Object.defineProperty(r, '_poly', { value: { xs, ys, si, cum }, enumerable: false, configurable: true })._poly;
}
export function polyLL(poly, from, to) { const out = []; for (let i = from; i <= to && i < poly.xs.length; i++) out.push(toLL(poly.xs[i], poly.ys[i])); return out; }
export function circlePoly(x, y, r) { const ring = []; for (let i = 0; i <= 32; i++) { const a = i / 32 * 2 * Math.PI; ring.push(toLL(x + r * Math.cos(a), y + r * Math.sin(a))); } return [ring]; }
export function worstKec() {
  const mx = new Int16Array(G.KEC.length), seg = new Int32Array(G.KEC.length);
  for (let s = 0; s < G.NS; s++) { const k = G.segKec[s]; if (G.FI[s] > mx[k]) { mx[k] = G.FI[s]; seg[k] = s; } }
  return G.KEC.map((k, i) => ({ k, v: mx[i], s: seg[i] })).sort((a, b) => b.v - a.v);
}
