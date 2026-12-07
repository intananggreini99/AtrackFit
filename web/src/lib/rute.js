// Perutean A4: Dijkstra berbobot jarak + dosis, penghindaran ruas di atas ambang, 5-7 rekomendasi, rute buatan sendiri.
// Fungsi menerima S (keadaan store) agar tetap murni terhadap React.
import { G, buildPoly } from './data';
import { hrTarget, intName, sportName, thr, ve, vNow } from './fisiologi';
import { fmtTgl } from './format';
import { L } from './i18n';

export function dijkstra(src, dst, cost) {
  const NN = G.NN, adj = G.adj;
  const dist = new Float64Array(NN).fill(Infinity), prev = new Int32Array(NN).fill(-1), pseg = new Int32Array(NN).fill(-1), h = [];
  const push = (d, n) => { h.push([d, n]); let i = h.length - 1; while (i > 0) { const p = (i - 1) >> 1; if (h[p][0] <= h[i][0]) break; [h[p], h[i]] = [h[i], h[p]]; i = p; } };
  const pop = () => { const top = h[0], last = h.pop(); if (h.length) { h[0] = last; let i = 0; for (;;) { const l = 2 * i + 1, r = l + 1; let m = i; if (l < h.length && h[l][0] < h[m][0]) m = l; if (r < h.length && h[r][0] < h[m][0]) m = r; if (m === i) break; [h[m], h[i]] = [h[i], h[m]]; i = m; } } return top; };
  dist[src] = 0; push(0, src);
  while (h.length) {
    const [d, n] = pop(); if (d > dist[n]) continue; if (n === dst) break;
    for (const [s, o] of adj[n]) { const nd = d + cost(s); if (nd < dist[o]) { dist[o] = nd; prev[o] = n; pseg[o] = s; push(nd, o); } }
  }
  if (dst < 0) return dist;
  if (!isFinite(dist[dst])) return null;
  const nodes = [dst], segs = []; let n = dst; while (n !== src) { segs.push(pseg[n]); n = prev[n]; nodes.push(n); }
  return { nodes: nodes.reverse(), segs: segs.reverse() };
}
const panjang = s => G.graf.seg.len[s];
export { panjang };

export function costFn(S, alpha, avoid, extra, ef = 4, hr) {
  const v = vNow(S.plan), vl = ve(S.prof, hr ?? hrTarget(S.prof, S.plan.intens)), Lr = 60, Dr = 25 * vl / 1000 * (60 / v / 60);
  return s => {
    const Ls = panjang(s), dose = G.FP[s] * vl / 1000 * (Ls / v / 60); let c = alpha * Ls / Lr + (1 - alpha) * dose / Dr;
    if (avoid && G.FI[s] >= avoid) c *= 60; if (extra && extra.has(s)) c *= ef; return c;
  };
}
export function describe(S, r, type) {
  const v = vNow(S.plan), vl = ve(S.prof, hrTarget(S.prof, S.plan.intens)), D = G.graf, warn = thr(S.prof).warn;
  let len = 0, dose = 0, mx = 0, baik = 0, big = 0; const bad = new Map();
  for (const s of r.segs) {
    const Ls = D.seg.len[s]; len += Ls; dose += G.FP[s] * vl / 1000 * (Ls / v / 60); mx = Math.max(mx, G.FI[s]); if (G.FI[s] <= 50) baik += Ls; if (D.seg.kelas[s] <= 2) big += Ls;
    if (G.FI[s] >= warn) { const nm = D.namaJalan[D.seg.nama[s]] || ''; bad.set(nm, Math.max(bad.get(nm) || 0, G.FI[s])); }
  }
  return { nodes: r.nodes, segs: r.segs, type, len, dose, max: mx, baik: len ? baik / len : 0, big: len ? big / len : 0, dur: len / v / 60, bad: [...bad] };
}
const jac = (a, b) => { const A = new Set(a), B = new Set(b); let i = 0; for (const x of A) if (B.has(x)) i++; return i / (A.size + B.size - i || 1); };
const ARAH = ['timur', 'timur laut', 'utara', 'barat laut', 'barat', 'barat daya', 'selatan', 'tenggara'], ARAH_EN = ['east', 'northeast', 'north', 'northwest', 'west', 'southwest', 'south', 'southeast'];
const arah = i => L(ARAH[i], ARAH_EN[i]);
export function namaRute(t) {   // disusun saat ditampilkan agar ikut bahasa yang dipilih
  if (!t || typeof t === 'string') return t || '';
  const d = t.d, a = t.a !== undefined ? arah(t.a) : '';
  switch (t.k) {
    case 'loop': return L(`Putaran ke ${a} lewat ${d}`, `Loop to the ${a} via ${d}`);
    case 'tri': return L(`Putaran segitiga ke ${a} lewat ${d}`, `Triangle loop to the ${a} via ${d}`);
    case 'one': return L(`Selesai di ${d} (arah ${a})`, `Finish at ${d} (heading ${a})`);
    case 'pp': return L(`Pergi-pulang ke ${d} (arah ${a})`, `Out and back to ${d} (heading ${a})`);
    case 'own': return L(`Rute buatan sendiri, ${t.cp} checkpoint${t.loop ? ', kembali ke start' : ''}`, `Your own route, ${t.cp} checkpoint${t.cp === 1 ? '' : 's'}${t.loop ? ', back to start' : ''}`);
    case 'adapt': return L(`${namaRute(t.from)} (disesuaikan)`, `${namaRute(t.from)} (adjusted)`);
    case 'ulang': return L(`Ulangi ${sportName(t.sp).toLowerCase()} ${fmtTgl(t.tgl, { day: 'numeric', month: 'short' })}`, `Repeat ${sportName(t.sp).toLowerCase()} of ${fmtTgl(t.tgl, { day: 'numeric', month: 'short' })}`);
    default: return '';
  }
}
export function tagTxt([k, p]) {
  switch (k) {
    case 'cocok': return L(`Paling cocok untuk intensitas ${intName(p).toLowerCase()}`, `Best match for ${intName(p).toLowerCase()} intensity`);
    case 'bersih': return L('Bebas polusi', 'Pollution-free');
    case 'dosis': return L('Paparan terendah per km', 'Lowest exposure per km');
    case 'tenang': return L(`Paling tenang, ${p}% jalan kecil`, `Quietest, ${p}% small streets`);
    case 'pas': return L('Paling pas dengan target jarak', 'Closest to target distance');
    case 'satu': return L('Finish di tempat lain', 'Finishes elsewhere');
    case 'pp': return L('Pergi-pulang lewat jalan yang sama', 'Out and back on the same roads');
    default: return '';
  }
}
const SKOR = { santai: { dose: 0.30, big: 0.45, dev: 0.25 }, sedang: { dose: 0.50, big: 0.25, dev: 0.25 }, berat: { dose: 0.70, big: 0.10, dev: 0.20 } };
const desaNode = n => G.graf.desa[G.graf.seg.desa[G.adj[n][0][0]]].split(', Kec. ')[0];

export function recommend(S) {
  const P = S.plan, Lt = P.dist * 1000, src = P.start, th = thr(S.prof), W = SKOR[P.intens], NX = G.NX, NY = G.NY, kelas = G.graf.seg.kelas;
  const d = dijkstra(src, -1, panjang), x0 = NX[src], y0 = NY[src];
  const sector = n => Math.round(((Math.atan2(NY[n] - y0, NX[n] - x0) + 2 * Math.PI) % (2 * Math.PI)) / (Math.PI / 4)) % 8;
  const best = {};
  for (let n = 0; n < G.NN; n++) {
    const dn = d[n]; if (!isFinite(dn) || n === src) continue; const k = sector(n);
    for (const b of [0.45, 0.32, 0.5, 1.0]) { const tgt = b * Lt; if (Math.abs(dn - tgt) > 0.2 * tgt) continue; const key = k + '|' + b; if (best[key] === undefined || Math.abs(d[best[key]] - tgt) > Math.abs(dn - tgt)) best[key] = n; }
  }
  const alphas = { santai: [0.8, 0.35], sedang: [0.6, 0.2], berat: [0.4, 0.05] }[P.intens], avoid = P.intens === 'berat' ? th.warn : 0;
  const kb = { santai: 1.8, sedang: 1.25, berat: 1 }[P.intens];   // santai: hindari jalan besar; berat: utamakan dosis
  const build = (wps, a) => {
    let nodes = [wps[0]], segs = []; const used = new Set(), base = costFn(S, a, avoid, used, 4), cost = s => base(s) * (kelas[s] <= 2 ? kb : 1);
    for (let i = 0; i < wps.length - 1; i++) { const r = dijkstra(wps[i], wps[i + 1], cost); if (!r) return null; nodes = nodes.concat(r.nodes.slice(1)); segs = segs.concat(r.segs); r.segs.forEach(x => used.add(x)); }
    return { nodes, segs };
  };
  const pool = [];
  for (let k = 0; k < 8; k++) for (const a of alphas) {
    const w1 = best[k + '|0.45'], w2 = best[k + '|0.32'], w3 = best[((k + 2) % 8) + '|0.32'];
    if (w1 !== undefined) { const r = build([src, w1, src], a); if (r) pool.push({ ...describe(S, r, { k: 'loop', a: k, d: desaNode(w1) }), kind: 'loop' }); }
    if (w2 !== undefined && w3 !== undefined) { const r = build([src, w2, w3, src], a); if (r) pool.push({ ...describe(S, r, { k: 'tri', a: k, d: desaNode(w2) }), kind: 'loop' }); }
  }
  const score = arr => {
    const dpk = arr.map(r => r.dose / Math.max(0.1, r.len / 1000)), lo = Math.min(...dpk), hi = Math.max(...dpk);
    arr.forEach((r, i) => { r.dev = Math.abs(r.len - Lt) / Lt; r.sc = W.dose * (dpk[i] - lo) / ((hi - lo) || 1) + W.big * r.big + W.dev * r.dev / 0.2 + (r.max >= th.warn ? (P.intens === 'berat' ? 0.8 : 0.4) : 0); });
  };
  const pick = (arr, tol, jmax, out, cap = 7) => { for (const r of arr.filter(r => Math.abs(r.len - Lt) / Lt <= tol).sort((p, q) => p.sc - q.sc)) { if (out.length >= cap) break; if (!out.some(o => jac(o.segs, r.segs) > jmax)) out.push(r); } return out; };
  const pp = (r, k, a8, h) => ({ ...describe(S, { nodes: r.nodes.concat(r.nodes.slice(0, -1).reverse()), segs: r.segs.concat(r.segs.slice().reverse()) }, { k: 'pp', a: a8, d: desaNode(h) }), kind: 'pergi_pulang' });
  score(pool);
  let out = pick(pool, 0.2, 0.55, []);
  if (out.length < 5) out = pick(pool, 0.2, 0.75, out);
  if (out.length < 5) out = pick(pool, 0.35, 0.75, out);
  if (out.length < 5) {   // jaringan jarang: tambah rute satu arah (finish di tempat lain) dan pergi-pulang
    const more = [];
    for (let k = 0; k < 8; k++) {
      const w = best[k + '|1'], h = best[k + '|0.5'];
      if (w !== undefined) { const r = build([src, w], alphas[1]); if (r) more.push({ ...describe(S, r, { k: 'one', a: k, d: desaNode(w) }), kind: 'satu_arah' }); }
      if (h !== undefined) { const r = build([src, h], alphas[1]); if (r) more.push(pp(r, k, k, h)); }
    }
    const all = pool.concat(more); score(all);
    out = pick(all, 0.35, 0.75, out);
    if (out.length < 5) {   // masih kurang: 16 arah, toleransi jarak lebih longgar
      const b16 = {}, sec16 = n => Math.round(((Math.atan2(NY[n] - y0, NX[n] - x0) + 2 * Math.PI) % (2 * Math.PI)) / (Math.PI / 8)) % 16;
      for (let n = 0; n < G.NN; n++) {
        const dn = d[n]; if (!isFinite(dn) || n === src) continue; const k = sec16(n);
        for (const b of [0.5, 1.0]) { const tgt = b * Lt; if (Math.abs(dn - tgt) > 0.35 * tgt) continue; const key = k + '|' + b; if (b16[key] === undefined || Math.abs(d[b16[key]] - tgt) > Math.abs(dn - tgt)) b16[key] = n; }
      }
      for (let k = 0; k < 16; k++) {
        const w = b16[k + '|1'], h = b16[k + '|0.5'], a8 = Math.round(k / 2) % 8;
        if (w !== undefined) { const r = build([src, w], alphas[1]); if (r) all.push({ ...describe(S, r, { k: 'one', a: a8, d: desaNode(w) }), kind: 'satu_arah' }); }
        if (h !== undefined) { const r = build([src, h], alphas[1]); if (r) all.push(pp(r, k, a8, h)); }
      }
      score(all); out = pick(all, 0.35, 0.85, out, 6);
      if (out.length < 5) out = pick(all, 0.5, 0.92, out, 5);
    }
  }
  if (!out.length) return [];
  const minD = Math.min(...out.map(r => r.dose / r.len)), minB = Math.min(...out.map(r => r.big)), minV = Math.min(...out.map(r => r.dev));
  const iD = out.findIndex(r => r.dose / r.len === minD), iB = out.findIndex(r => r.big === minB), iV = out.findIndex(r => r.dev === minV);
  out.forEach((r, i) => {
    r.tags = [];
    if (i === 0) r.tags.push(['cocok', P.intens]);
    if (r.max <= 50) r.tags.push(['bersih']);
    if (i === iD) r.tags.push(['dosis']);
    if (i === iB && r.big <= 0.6) r.tags.push(['tenang', Math.round((1 - r.big) * 100)]);
    if (i === iV) r.tags.push(['pas']);
    if (r.kind === 'satu_arah') r.tags.push(['satu']);
    if (r.kind === 'pergi_pulang') r.tags.push(['pp']);
  });
  return out;
}

export function customRoute(S, cust) {
  const pts = cust.pts; if (pts.length < 2) return null;
  const th = thr(S.prof); let nodes = [pts[0]], segs = []; const legs = [];
  for (let i = 0; i < pts.length - 1; i++) {
    if (pts[i] === pts[i + 1]) { legs.push({ len: 0, nodes: [pts[i]], segs: [] }); continue; }
    const r = cust.fixed?.get(pts[i] + '|' + pts[i + 1]) || dijkstra(pts[i], pts[i + 1], cust.clean ? costFn(S, 0.3, th.warn) : panjang); if (!r) return null;
    nodes = nodes.concat(r.nodes.slice(1)); segs = segs.concat(r.segs); legs.push({ len: r.segs.reduce((q, x) => q + panjang(x), 0), nodes: r.nodes, segs: r.segs });
  }
  if (!segs.length) return null;
  const n = pts.length, loop = pts[n - 1] === pts[0];
  const cp = n - 2, f = cust.from, nm = f ? (f.k === 'ulang' ? f : { k: 'adapt', from: f }) : { k: 'own', cp, loop };
  return { ...describe(S, { nodes, segs }, nm), legs, kind: 'sendiri' };
}
// checkpoint di 25/50/75% panjang rute; potongan rute asli dipakai sampai titiknya digeser
export function adaptRoute(r, from) {
  const p = buildPoly(r), Lt = p.cum[p.cum.length - 1], last = r.nodes.length - 1, idx = [0];
  for (const f of [0.25, 0.5, 0.75]) { const i = Math.max(0, p.cum.findIndex(c => c >= f * Lt)), k = Math.min(last, p.si[i] + 1); if (k > idx[idx.length - 1] && k < last) idx.push(k); }
  idx.push(last);
  const fixed = new Map(), pts = idx.map(i => r.nodes[i]);
  for (let j = 0; j < idx.length - 1; j++) fixed.set(pts[j] + '|' + pts[j + 1], { nodes: r.nodes.slice(idx[j], idx[j + 1] + 1), segs: r.segs.slice(idx[j], idx[j + 1]) });
  return { pts, clean: true, route: null, fixed, from };
}
