// Nama jalan, nomor jalan, gang, alamat titik, dan langkah rute (detail jalan / navigasi).
import { G, buildPoly, nearestSeg } from './data';
import { L } from './i18n';
import { KAT, tempatDekat } from './tempat';

const KELASNAMA = ['jalan arteri', 'jalan kolektor', 'jalan kolektor', 'jalan lokal', 'jalan lingkungan', 'jalan setapak'];
const KELAS_EN = ['arterial road', 'collector road', 'collector road', 'local road', 'neighbourhood street', 'footpath'];
export const tanpaNama = () => L('jalan tanpa nama', 'unnamed road');
export const rapiNama = t => t.replace(/\b([A-Z])([A-Z]{2,})\b/g, (m, a, b) => (/^[IVXLC]+$/.test(m) ? m : a + b.toLowerCase()));

export function jalanOf(s) {
  const D = G.graf, [j, no, g] = D.urai[D.seg.nama[s]], ik = D.seg.induk[s];
  return { jalan: j || (ik >= 0 ? D.indukNama[ik] : ''), no, g, induk: !j && ik >= 0, kosong: !j && !g, kelas: D.seg.kelas[s], desa: D.seg.desa[s] };
}
export function labelJalan(J) {
  if (J.kosong) return L(`Jalan tanpa nama (${KELASNAMA[J.kelas]})`, `Unnamed road (${KELAS_EN[J.kelas]})`);
  if (J.g && (!J.jalan || J.induk)) return rapiNama(J.g);
  return rapiNama(`${J.jalan}${J.no ? ' ' + J.no : ''}${J.g ? ', ' + J.g : ''}`);
}
// rincian label: jalan induk, nomor jalan, gang -> [[awalan, teks], ...]
export function tagJalan(J) {
  if (J.kosong) return [];
  const t = [];
  if (J.induk) t.push([L('dari', 'off'), J.jalan]); else if (J.jalan && (J.g || J.no)) t.push(['', J.jalan]);
  if (J.no) t.push([L('Nomor', 'Number'), J.no]);
  if (J.g) t.push([L('Gang', 'Alley'), J.g.replace(/^Gg\.\s*/, '')]);
  return t;
}
export function teksJalan(s) {   // label jalan di peta: nama + nomor jalan, atau gang (gang bernomor bersama jalan induknya)
  const J = jalanOf(s); if (J.kosong) return null;
  if (J.g) { const bernomor = /^Gg\.\s*([0-9IVX]+[A-Z]?)\b/.test(J.g); return { text: rapiNama(bernomor && J.jalan ? `${J.jalan}${J.no ? ' ' + J.no : ''} ${J.g}` : J.g), gang: 1 }; }
  return { text: rapiNama(`${J.jalan}${J.no ? ' ' + J.no : ''}`), gang: 0 };
}
// alamat simpul: ruas bernama lebih dulu, lalu gang; tempat terdekat sebagai patokan
export function alamat(n, namaTitik) {
  const c = G.adj[n].map(([s]) => s), sc = s => { const J = jalanOf(s); return (J.kosong ? 0 : 2) + (J.g ? 1 : 0); };
  const s = c.length ? c.sort((a, b) => sc(b) - sc(a) || a - b)[0] : nearestSeg(G.NX[n], G.NY[n]), J = jalanOf(s);
  const ti = namaTitik?.get(n), tp = ti !== undefined && G.TP ? G.TP.list[ti] : tempatDekat(G.NX[n], G.NY[n], 60);
  return { n, J, s, label: labelJalan(J), desa: G.graf.desa[G.graf.seg.desa[s]], tempat: tp, bernama: ti !== undefined };
}
function segXY(s, from) { const a = G.segOff[s], b = G.segOff[s + 1], rev = G.graf.seg.u[s] !== from, xs = [], ys = []; for (let k = 0; k < b - a; k++) { const j = rev ? b - 1 - k : a + k; xs.push(G.SX[j]); ys.push(G.SY[j]); } return [xs, ys]; }
function dirVec([xs, ys], fromEnd) {
  const n = xs.length, i0 = fromEnd ? n - 1 : 0, st = fromEnd ? -1 : 1; let i = i0, d = 0;
  while (i + st >= 0 && i + st < n && d < 25) { d += Math.hypot(xs[i + st] - xs[i], ys[i + st] - ys[i]); i += st; }
  return fromEnd ? [xs[i0] - xs[i], ys[i0] - ys[i]] : [xs[i] - xs[i0], ys[i] - ys[i0]];
}
function turnAt(r, i) {
  const [ax, ay] = dirVec(segXY(r.segs[i - 1], r.nodes[i - 1]), true), [bx, by] = dirVec(segXY(r.segs[i], r.nodes[i]), false);
  return Math.atan2(ax * by - ay * bx, ax * bx + ay * by) * 180 / Math.PI;   // + = kiri
}
const TURN = a => (Math.abs(a) < 30 ? 'lurus' : Math.abs(a) > 155 ? 'balik' : a > 0 ? (a < 60 ? 'serong_kiri' : 'kiri') : (a > -60 ? 'serong_kanan' : 'kanan'));
const TURN_TXT = { lurus: ['Lurus', 'Continue'], balik: ['Putar balik', 'U-turn'], serong_kiri: ['Serong kiri', 'Bear left'], kiri: ['Belok kiri', 'Turn left'], serong_kanan: ['Serong kanan', 'Bear right'], kanan: ['Belok kanan', 'Turn right'] };
export const aksiKe = act => (act === 'balik' ? L('Putar balik, kembali lewat', 'U-turn back along') : L(`${TURN_TXT[act][0]} ke`, `${TURN_TXT[act][1]} onto`));

export function steps(r) {
  if (r._steps && r._stepsTP === !!G.TP) return r._steps;
  const D = G.graf, key = s => (jalanOf(s).kosong ? 'k' + KELASNAMA[D.seg.kelas[s]] : 'n' + D.seg.nama[s] + '|' + D.seg.induk[s]);
  const out = [], join = (a, b) => { a.len += b.len; a.i0 = Math.min(a.i0, b.i0); a.i1 = Math.max(a.i1, b.i1); };
  r.segs.forEach((s, i) => {
    const k = key(s), ut = i > 0 && s === r.segs[i - 1], g = out[out.length - 1];
    if (!g || g.k !== k || ut) out.push({ k, i0: i, i1: i, len: D.seg.len[s], s, ut }); else { g.len += D.seg.len[s]; g.i1 = i; }
  });
  // potongan pendek: persilangan (< 20 m) di antara dua bagian jalan yang sama, dan penghubung tanpa nama (< 30 m)
  for (let k = 0; k < out.length; k++) {
    const g = out[k], a = out[k - 1], b = out[k + 1];
    if (!g.ut && a && b && a.k === b.k && g.len < 20 && !b.ut) { join(a, g); join(a, b); out.splice(k, 2); k = Math.max(-1, k - 2); continue; }
    if (out.length > 1 && !g.ut && g.len < 30 && g.k[0] === 'k') {
      if (a) { join(a, g); out.splice(k, 1); k = Math.max(-1, k - 2); } else if (b && !b.ut) { join(b, g); out.splice(k, 1); k--; }
    }
  }
  for (let k = 1; k < out.length; k++) if (out[k].k === out[k - 1].k && !out[k].ut) { join(out[k - 1], out[k]); out.splice(k, 1); k--; }
  const p = buildPoly(r);
  out.forEach((g, k) => {
    g.J = jalanOf(g.s); g.ang = k ? (g.ut ? 180 : turnAt(r, g.i0)) : 0; g.act = k ? TURN(g.ang) : 'mulai';
    const j = p.si.indexOf(g.i0); g.d0 = k ? p.cum[Math.max(0, j - 1)] : 0;
    g.desa = []; for (let i = g.i0; i <= g.i1; i++) { const d = D.seg.desa[r.segs[i]]; if (g.desa[g.desa.length - 1] !== d) g.desa.push(d); }
    if (G.TP) { const ss = new Set(r.segs.slice(g.i0, g.i1 + 1)); g.lm = G.TP.list.filter(q => G.TP.segOf[q.i] >= 0 && ss.has(G.TP.segOf[q.i])).sort((a, b) => KAT[a.k][2] - KAT[b.k][2]); }
  });
  Object.defineProperty(r, '_steps', { value: out, enumerable: false, configurable: true, writable: true });
  Object.defineProperty(r, '_stepsTP', { value: !!G.TP, enumerable: false, configurable: true, writable: true });
  return out;
}
export function fmtDesa(list) {
  const D = G.graf, u = list.filter((d, i) => list.indexOf(d) === i), pt = u.map(i => D.desa[i].split(', Kec. '));
  if (pt.length === 1) return D.desa[u[0]];
  const nm = pt.length > 4 ? [pt[0][0], pt[1][0], '…', pt[pt.length - 1][0]] : pt.map(x => x[0]), kec = new Set(pt.map(x => x[1]));
  return nm.join(' → ') + (kec.size === 1 ? `, Kec. ${pt[0][1]}` : '');
}
export const subRoute = (r, g) => ({ nodes: r.nodes.slice(g.i0, g.i1 + 2), segs: r.segs.slice(g.i0, g.i1 + 1) });
export function lewat(r, k = 3) {
  const tot = new Map(); for (const g of steps(r)) if (!g.J.kosong) { const l = labelJalan(g.J); tot.set(l, (tot.get(l) || 0) + g.len); }
  const top = [...tot].sort((a, b) => b[1] - a[1]).map(x => x[0]);
  return top.length ? L(`Lewat ${top.slice(0, k).join(', ')}${top.length > k ? ` dan ${top.length - k} jalan lain` : ''}`,
    `Via ${top.slice(0, k).join(', ')}${top.length > k ? ` and ${top.length - k} more road${top.length - k === 1 ? '' : 's'}` : ''}`) : L('Lewat jalan tanpa nama', 'Via unnamed roads');
}
