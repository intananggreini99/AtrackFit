// Bahasa aplikasi: Indonesia (bawaan) dan Inggris. Pilihan diingat di peramban.
// L(id, en) dipakai di seluruh komponen; komponen dirender ulang saat bahasa di store berubah.
let LANG = 'id';
try {
  const v = localStorage.getItem('atrackfit-bahasa');
  if (v === 'en' || v === 'id') LANG = v;
} catch (e) { /* localStorage tidak tersedia */ }

export const bahasa = () => LANG;
export function aturBahasa(l) {
  LANG = l;
  try { localStorage.setItem('atrackfit-bahasa', l); } catch (e) { /* abaikan */ }
  document.documentElement.lang = l;
}
export const L = (id, en) => (LANG === 'en' ? en : id);
export const val = x => (typeof x === 'function' ? x() : x);
export const LOC = () => (LANG === 'en' ? 'en-GB' : 'id-ID');
