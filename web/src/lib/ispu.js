import { L } from './i18n';

// Konsentrasi batas ISPU (Permen LHK P.14/2020), ug/m3
const BP = { pm25: [0, 15.5, 55.4, 150.4, 250.4, 500], pm10: [0, 50, 150, 350, 420, 500], no2: [0, 80, 200, 1130, 2260, 3000], co: [0, 4000, 8000, 15000, 30000, 45000] };
const IS = [0, 50, 100, 200, 300, 500];
export const CAT = [['Baik', '#2e9e44', 'Good'], ['Sedang', '#2f6fdb', 'Moderate'], ['Tidak sehat', '#e8b800', 'Unhealthy'],
  ['Sangat tidak sehat', '#d7263d', 'Very unhealthy'], ['Berbahaya', '#1f1f1f', 'Hazardous']];

export function ispu(p, c) {
  const b = BP[p];
  if (!(c > 0)) return 0;
  if (c >= b[5]) return 500;
  let i = 1;
  while (c > b[i]) i++;
  return Math.round(IS[i - 1] + (IS[i] - IS[i - 1]) * (c - b[i - 1]) / (b[i] - b[i - 1]));
}
export const catIdx = v => (v <= 50 ? 0 : v <= 100 ? 1 : v <= 200 ? 2 : v <= 300 ? 3 : 4);
export const catName = i => L(CAT[i][0], CAT[i][2]);
export const colorOf = v => CAT[catIdx(v)][1];
export const warnaKat = i => CAT[i][1];
export const teksGelap = v => catIdx(v) === 2;
