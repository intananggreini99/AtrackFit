// Riwayat aktivitas dan progres mingguan/bulanan.
// Sumber: riwayat.json (sesi pengguna contoh, dari pipeline) + sesi yang diselesaikan di aplikasi
// (disimpan ke API /api/sesi bila tersedia, dan ke localStorage peramban).
import { G } from './data';
import { sportName } from './fisiologi';
import { addDays, hariSaja, menitHari, senin, tglObj } from './format';
import { L } from './i18n';

const KUNCI_DEMO = 'atrackfit-riwayat-demo';

export function muatRiwayat(r, sesiApi = []) {
  G.HM = r.meta;
  let demo = [];
  try { const a = JSON.parse(localStorage.getItem(KUNCI_DEMO) || '[]'); if (Array.isArray(a)) demo = a; } catch (e) { /* abaikan */ }
  const id = new Set();
  G.H = r.sesi.concat(sesiApi, demo).filter(h => h && h.id && h.mulai && Array.isArray(h.ruas) && !id.has(h.id) && id.add(h.id))
    .filter(h => h.ruas.every(s => s < G.NS))
    .map(h => ({ ...h, d: tglObj(h.mulai) })).sort((a, b) => a.d - b.d);
}
export function simpanDemo() {
  try { localStorage.setItem(KUNCI_DEMO, JSON.stringify(G.H.filter(h => h.demo), (k, v) => (k === '_r' || k === 'd' ? undefined : v))); } catch (e) { /* abaikan */ }
}
export function histRoute(h) {   // urutan simpul dari urutan ruas yang tersimpan
  if (h._r) return h._r;
  const U = G.graf.seg.u, V = G.graf.seg.v;
  let cur = h.n0; const nodes = [cur], segs = [];
  for (const s of h.ruas) {
    const u = U[s], v = V[s];
    if (cur !== u && cur !== v) { cur = Math.hypot(G.NX[u] - G.NX[cur], G.NY[u] - G.NY[cur]) <= Math.hypot(G.NX[v] - G.NX[cur], G.NY[v] - G.NY[cur]) ? u : v; nodes[nodes.length - 1] = cur; }
    cur = cur === u ? v : u; nodes.push(cur); segs.push(s);
  }
  return (h._r = { nodes, segs });
}
export const hematOf = h => (h.demo ? (h.alih || 0) : Math.max(0, h.dosis_terpendek - h.dosis_pilih));
export const nowDate = t => { const d = tglObj(G.D.meta.tanggal); d.setMinutes(Math.round(t)); return d; };
export function periode(mode, off, t) {
  const now = nowDate(t);
  if (mode === 'minggu') { const a = addDays(senin(now), 7 * off); return { a, b: addDays(a, 7), n: 7 }; }
  const a = new Date(now.getFullYear(), now.getMonth() + off, 1);
  return { a, b: new Date(a.getFullYear(), a.getMonth() + 1, 1), n: new Date(a.getFullYear(), a.getMonth() + 1, 0).getDate() };
}
export const offOf = (d, mode, t) => { const now = nowDate(t); return mode === 'minggu' ? Math.round((senin(d) - senin(now)) / (7 * 864e5)) : (d.getFullYear() - now.getFullYear()) * 12 + d.getMonth() - now.getMonth(); };
export const minOff = (mode, t) => (G.H.length ? Math.min(0, offOf(G.H[0].d, mode, t)) : 0);
export const dalam = (h, p, sport, t) => h.d >= p.a && h.d < p.b && h.d <= nowDate(t) && (sport === 'semua' || h.jenis === sport);
export const histList = S => G.H.filter(h => dalam(h, periode(S.hist.mode, S.hist.off, S.t), S.hist.sport, S.t));
export function ringkas(list) {
  const r = { n: list.length, km: 0, mnt: 0, dosis: 0, pmw: 0, atas: 0, hemat: 0, pilih: 0, pendek: 0, hari: new Set(), per: {} };
  for (const h of list) {
    r.km += h.jarak / 1000; r.mnt += h.durasi; r.dosis += h.dosis; r.pmw += h.pm25 * h.durasi; r.atas += h.atas; r.hemat += hematOf(h);
    if (!h.demo) { r.pilih += h.dosis_pilih; r.pendek += h.dosis_terpendek; }
    r.hari.add(h.mulai.slice(0, 10)); const q = r.per[h.jenis] || (r.per[h.jenis] = { n: 0, km: 0 }); q.n++; q.km += h.jarak / 1000;
  }
  r.pm = r.mnt ? r.pmw / r.mnt : 0; return r;
}
export function judulSesi(h) {
  const m = menitHari(h.d), part = m < 660 ? 0 : m < 900 ? 1 : m < 1080 ? 2 : 3;
  return L(`${sportName(h.jenis)} ${['pagi', 'siang', 'sore', 'malam'][part]}`, `${['Morning', 'Midday', 'Afternoon', 'Evening'][part]} ${{ lari: 'run', bersepeda: 'ride', jalan_kaki: 'walk' }[h.jenis]}`);
}
export const nSesi = n => L(`${n} sesi`, `${n} session${n === 1 ? '' : 's'}`);
export const harian = (list, d) => list.filter(h => +hariSaja(h.d) === +d);
