// Olahraga, intensitas, detak jantung, ventilasi (dosis terhirup A6), ambang profil (A9), dan saran APD (A8).
import { L } from './i18n';
import { catIdx } from './ispu';

export const SPORT = { lari: { nama: 'Lari', en: 'Run', v: 9.5 }, bersepeda: { nama: 'Bersepeda', en: 'Cycling', v: 18 }, jalan_kaki: { nama: 'Jalan kaki', en: 'Walk', v: 5.2 } };
export const sportName = k => L(SPORT[k].nama, SPORT[k].en);
export const INT = { santai: 0.55, sedang: 0.70, berat: 0.85 };
export const SPD = { santai: 0.85, sedang: 1.0, berat: 1.15 };
const INTNAMA = { santai: ['Santai', 'Easy'], sedang: ['Sedang', 'Moderate'], berat: ['Berat', 'Hard'] };
export const intName = k => L(...INTNAMA[k]);
export const INT_TXT = {
  santai: ['Santai: kecepatan lebih rendah, jalan kecil yang tenang diutamakan.', 'Easy: slower pace, quiet small streets first.'],
  sedang: ['Sedang: seimbang antara ketepatan jarak, paparan, dan jalan tenang.', 'Moderate: balances distance accuracy, exposure, and quiet streets.'],
  berat: ['Berat: napas lebih cepat sehingga dosis lebih besar; rute berpaparan terendah diutamakan dan ruas di atas ambang dihindari.', 'Hard: faster breathing means a larger dose, so the lowest-exposure routes come first and roads above your threshold are avoided.'],
};
export const vNow = plan => SPORT[plan.sport].v * SPD[plan.intens] / 3.6;   // m/s
export const hrMax = prof => 208 - 0.7 * prof.usia;
export const hrTarget = (prof, intens) => 62 + INT[intens] * (hrMax(prof) - 62);
export const ve = (prof, hr) => (prof.jk === 'L' ? Math.exp(1.03 + 0.021 * hr) : Math.exp(0.57 + 0.023 * hr));   // L/menit
export const thr = prof => (prof.rentan ? { warn: 51, stop: 101 } : { warn: 101, stop: 201 });

export function apd(a, intens, smoke, prof) {
  let lvl = catIdx(a.ispu); if (prof.rentan) lvl = Math.min(4, lvl + 1);
  const gas = a.dom === 'NO2' || a.dom === 'CO', goggles = smoke > 15 || a.pm10i > 100;
  const r = (n95, g, k) => ({ n95, goggles: g, k, dom: a.dom, get txt() { return apdTxt(this); } });
  if (lvl === 0) return r(false, goggles, 'baik');
  if (lvl === 1) return r(false, goggles, intens === 'berat' ? 'sedang_berat' : 'sedang');
  if (lvl === 2) {
    if (gas) return r(false, goggles, 'gas');
    if (intens === 'berat') return r(true, goggles, 'turun');
    return r(true, goggles, 'n95');
  }
  return r(true, true, 'tunda');
}
export function apdTxt(ad) {
  return {
    baik: L('Udara baik. Tidak perlu APD.', 'Air is good. No protective gear needed.'),
    sedang_berat: L('Pilih rute berpaparan rendah untuk latihan berat.', 'Pick a low-exposure route for hard training.'),
    sedang: L('Tanpa APD; utamakan rute dengan udara baik.', 'No gear needed; prefer routes with good air.'),
    gas: L(`Polutan dominan ${ad.dom}: N95 tidak menyaring gas. Alihkan rute menjauhi jalan raya.`, `Dominant pollutant ${ad.dom}: N95 masks do not filter gases. Reroute away from main roads.`),
    turun: L('Turunkan ke intensitas sedang sebelum memakai N95, atau alihkan rute.', 'Drop to moderate intensity before wearing an N95, or reroute.'),
    n95: L('Pakai masker N95 dan tetap di intensitas ringan sampai sedang.', 'Wear an N95 mask and keep to easy or moderate intensity.'),
    tunda: L('Tunda olahraga atau pindah ke dalam ruangan.', 'Postpone exercise or move indoors.'),
  }[ad.k];
}
