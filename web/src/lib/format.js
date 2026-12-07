import { L, LOC, bahasa } from './i18n';

export const hhmm = t => { t = ((t % 1440) + 1440) % 1440; return String(Math.floor(t / 60)).padStart(2, '0') + ':' + String(Math.floor(t % 60)).padStart(2, '0'); };
export const dec = s => (bahasa() === 'en' ? s : s.replace('.', ','));
export const fmtKm = m => dec((m / 1000).toFixed(m < 10000 ? 2 : 1)) + ' km';
export const fmtN = (x, d = 0) => dec(Number(x).toFixed(d));
export const fmtM = m => (m < 1000 ? `${Math.max(10, Math.round(m / 10) * 10)} m` : fmtKm(m));
export const fmtRibu = n => String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, bahasa() === 'en' ? ',' : '.');
export const kmh = () => L('km/jam', 'km/h');
export const mnt = () => L('mnt', 'min');
export const fmtPace = p => { const s = Math.round(p * 60); return `${Math.floor(s / 60)}'${String(s % 60).padStart(2, '0')}"`; };
export const fmtDur = m => (m < 60 ? `${Math.round(m)} ${mnt()}` : L(`${Math.floor(m / 60)} j ${Math.round(m % 60)} mnt`, `${Math.floor(m / 60)} h ${Math.round(m % 60)} min`));
export const fmtJam = m => `${Math.floor(m / 60)}:${String(Math.round(m % 60)).padStart(2, '0')}`;
export const fmtLuas = v => (v == null ? '–' : `${fmtN(v, v < 10 ? 2 : 1)} km²`);

// tanggal: string 'YYYY-MM-DD[THH:MM]' dibaca sebagai waktu setempat (WIB)
export const tglObj = s => {
  const [y, m, d] = s.slice(0, 10).split('-').map(Number);
  const [hh, mm] = s.length > 10 ? s.slice(11, 16).split(':').map(Number) : [0, 0];
  return new Date(y, m - 1, d, hh, mm);
};
export const fmtTgl = (x, o = { day: 'numeric', month: 'long', year: 'numeric' }) => new Intl.DateTimeFormat(LOC(), o).format(typeof x === 'string' ? tglObj(x) : x);
export function rentang(a, b) {
  const o = { day: 'numeric', month: 'short', year: 'numeric' };
  try { return new Intl.DateTimeFormat(LOC(), o).formatRange(a, b); } catch (e) { return `${fmtTgl(a, o)} – ${fmtTgl(b, o)}`; }
}
export const menitHari = d => d.getHours() * 60 + d.getMinutes();
export const hariSaja = d => new Date(d.getFullYear(), d.getMonth(), d.getDate());
export const addDays = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
export const senin = d => addDays(hariSaja(d), -((d.getDay() + 6) % 7));
