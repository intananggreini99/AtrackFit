// Tempat (sekolah, masjid, taman, pasar, dll.) dan ikonnya di peta.
import { G, distSeg, nearestSeg, toXY } from './data';
import { L } from './i18n';

export const KAT = {
  sekolah: ['#2f62c9', 'topi', 3], kantor: ['#4f5d78', 'gedung', 3], taman: ['#2e8b57', 'pohon', 1], olahraga: ['#13806a', 'lari', 4],
  rumah_sakit: ['#cf2f3c', 'h', 1], kesehatan: ['#d9535a', 'plus', 3], masjid: ['#0f7a5c', 'kubah', 4], gereja: ['#6a4fb3', 'salib', 4], ibadah_lain: ['#b0601e', 'atap', 4],
  makam: ['#676c62', 'nisan', 6], museum: ['#a06d12', 'kolom', 2], wisata: ['#df7420', 'bintang', 2], alam: ['#5a8a2c', 'gunung', 2], penginapan: ['#3a59a8', 'kasur', 5],
  kuliner: ['#bf4512', 'garpu', 6], belanja: ['#ad3577', 'tas', 5], halte: ['#0e7490', 'bus', 3], layanan: ['#4b5563', 'info', 6], lainnya: ['#6b7280', 'titik', 7],
};
const PIKTO = {
  topi: { f: 'M12 5 2 10l10 5 8-4v5h2v-6zM6 13.5V17c0 1.6 2.7 3 6 3s6-1.4 6-3v-3.5l-6 3z' },
  gedung: { f: 'M6 3h12v18h-4v-3.5h-4V21H6zM8.5 6v2h2V6zm5 0v2h2V6zm-5 4v2h2v-2zm5 0v2h2v-2zm-5 4v2h2v-2zm5 0v2h2v-2z' },
  pohon: { f: 'M12 2.5a5 5 0 0 0-4.9 4A4.2 4.2 0 0 0 8 14.8h2.6V21h2.8v-6.2H16a4.2 4.2 0 0 0 .9-8.3 5 5 0 0 0-4.9-4z' },
  lari: { s: 'M16.3 4.5a1.8 1.8 0 1 1-3.6 0 1.8 1.8 0 1 1 3.6 0M13 8.5 9.5 12l3 3-1.5 5M9.5 12 6 12.5M13 8.5l3.5 3 3-1M12.5 15l4.5 2' },
  h: { f: 'M6.5 4h3v6.3h5V4h3v16h-3v-6.7h-5V20h-3z' },
  plus: { f: 'M9.75 4h4.5v5.75H20v4.5h-5.75V20h-4.5v-5.75H4v-4.5h5.75z' },
  kubah: { f: 'M12 3.5c-.8 1.6-4.5 3.2-4.5 6.5v.5h9V10c0-3.3-3.7-4.9-4.5-6.5zM6.5 12h11v8h-4v-3.5a1.5 1.5 0 0 0-3 0V20h-4zM3 9.5h2V20H3zm16 0h2V20h-2z' },
  salib: { f: 'M10.75 2.5h2.5V6H16v2.5h-2.75V11L18 14.5V21H6v-6.5l4.75-3.5V8.5H8V6h2.75z' },
  atap: { f: 'M12 3 2.5 8.5h19zM5 9.5h14v2H5zM6.5 12.5h11V21h-4v-4h-3v4h-4z' },
  nisan: { f: 'M8 20.5V10a4 4 0 0 1 8 0v10.5zM11 11v1.5H9.5v2H11V17h2v-2.5h1.5v-2H13V11zM5.5 19.4h13V21h-13z' },
  kolom: { f: 'M12 2.5 3 7v1.5h18V7zM5 10h2.5v8H5zm5.75 0h2.5v8h-2.5zm5.75 0H19v8h-2.5zM3 19.5h18V21H3z' },
  bintang: { f: 'M12 2.8l2.75 6 6.5.65-4.9 4.35 1.4 6.4L12 16.9l-5.75 3.3 1.4-6.4-4.9-4.35 6.5-.65z' },
  gunung: { f: 'M2.5 20 9 9l3.4 5.6L15 11l6.5 9z' },
  kasur: { f: 'M3 6h2.5v6.5H21V19h-2.5v-2.5h-13V19H3zM7.75 8.5a2 2 0 1 1 0 4 2 2 0 0 1 0-4zM11 9h7.5a2.5 2.5 0 0 1 2.5 2.5v.5H11z' },
  garpu: { s: 'M7.5 3v6.5M5 3v4.5a2.5 2.5 0 0 0 5 0V3M7.5 10v11M17 3c-2.5 1.8-2.8 7.2 0 8.5V21' },
  tas: { f: 'M5.5 8.5h13l-1 12.5h-11z', s: 'M9 8.5V7a3 3 0 0 1 6 0v1.5' },
  bus: { f: 'M6.5 3h11A2.5 2.5 0 0 1 20 5.5V17h-1.5v2.5h-3V17h-7v2.5h-3V17H4V5.5A2.5 2.5 0 0 1 6.5 3zM6.5 6v5h11V6zm.75 7.25a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3zm9.5 0a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3z' },
  info: { f: 'M10.5 4h3v3h-3zM10.5 9h3v11h-3z' },
  titik: { f: 'M12 7a5 5 0 1 0 0 10 5 5 0 0 0 0-10z' },
};
export function ikonCanvas(k, pr = 2) {
  const [warna, pk] = KAT[k] || KAT.lainnya, p = PIKTO[pk], c = document.createElement('canvas'); c.width = c.height = 24 * pr;
  const g = c.getContext('2d'); g.scale(pr, pr);
  g.beginPath(); g.arc(12, 12, 11.2, 0, 2 * Math.PI); g.fillStyle = '#ffffff'; g.fill();
  g.beginPath(); g.arc(12, 12, 9.8, 0, 2 * Math.PI); g.fillStyle = warna; g.fill();
  g.translate(12, 12); g.scale(0.6, 0.6); g.translate(-12, -12);
  if (p.f) { g.fillStyle = '#ffffff'; g.fill(new Path2D(p.f), 'evenodd'); }
  if (p.s) { g.strokeStyle = '#ffffff'; g.lineWidth = 2.3; g.lineCap = 'round'; g.lineJoin = 'round'; g.stroke(new Path2D(p.s)); }
  return c;
}
const ikonCache = {};
export const ikonURL = k => ikonCache[k] || (ikonCache[k] = ikonCanvas(k, 2).toDataURL());

const KAT_EN = {
  sekolah: 'Schools and campuses', kantor: 'Government offices', taman: 'Parks', olahraga: 'Sports fields and venues', rumah_sakit: 'Hospitals', kesehatan: 'Clinics and pharmacies',
  masjid: 'Mosques', gereja: 'Churches', ibadah_lain: 'Temples', makam: 'Cemeteries and shrines', museum: 'Museums and heritage', wisata: 'Attractions', alam: 'Nature spots',
  penginapan: 'Hotels and lodging', kuliner: 'Food', belanja: 'Markets, shops, and shopping', halte: 'Bus stops and terminals', layanan: 'Public services', lainnya: 'Other places',
};
export const katName = k => L(G.TP?.kat.find(x => x.id === k)?.nama || k, KAT_EN[k] || k);

export function muatTempat(t) {
  const kat = t.kategori.map(x => x.id);
  const list = t.tempat.map(([lon, lat, ki, nama, alamat, si, desa], i) => { const [x, y] = toXY(lon, lat); return { i, lon, lat, x, y, k: kat[ki], nama, alamat, desa, src: t.meta.sumber[si] }; });
  const segOf = new Int32Array(list.length).fill(-1);
  for (const p of list) { const s = nearestSeg(p.x, p.y); if (Math.hypot(G.mid[2 * s] - p.x, G.mid[2 * s + 1] - p.y) < 220 && distSeg(s, p.x, p.y) <= 70) segOf[p.i] = s; }
  G.TP = { meta: t.meta, kat: t.kategori, list, segOf, nomor: t.nomor || [] };
}
export function tempatDekat(x, y, r = 60) { if (!G.TP) return null; let b = null, bd = r; for (const p of G.TP.list) { const d = Math.hypot(p.x - x, p.y - y); if (d < bd) { bd = d; b = p; } } return b; }
export function tempatDiRute(r) {
  if (!G.TP || !r) return [];
  const set = new Set(r.segs), out = [];
  G.TP.list.forEach(p => { if (G.TP.segOf[p.i] >= 0 && set.has(G.TP.segOf[p.i])) out.push(p); });
  return out;
}
export const tempatDiDesa = (nama, kec) => (G.TP ? G.TP.list.filter(p => p.desa === `${nama}, Kec. ${kec}`) : []);
export const jenjangSekolah = n => {
  const m = /^(SMA|SMK|SMP|SD|SLB|MA|MTs|MI|TK)/i.exec(n.replace(/^(SMAN|SMAS)\b/i, 'SMA').replace(/^(SMKN|SMKS)\b/i, 'SMK').replace(/^(SMPN|SMPS)\b/i, 'SMP').replace(/^(SDN|SDS)\b/i, 'SD'));
  return m ? m[1].toUpperCase().replace('MTS', 'MTs') : '';
};
export function prioritasTempat(p) {   // SMA, SMK, MA tampil lebih awal; SD dan SLB paling akhir, agar peta tidak penuh ikon
  if (p.k !== 'sekolah') return KAT[p.k]?.[2] ?? 7;
  const j = jenjangSekolah(p.nama); return /^(SMA|SMK|MA)$/.test(j) ? 2 : j === 'SMP' ? 3 : 4;
}
