// Keadaan peta dasar: vektor AtrackFit (bawaan), OpenStreetMap, Google Maps, Google Satelit (Map Tiles API).
import { create } from 'zustand';
import { L } from '../lib/i18n';

export const BASES = ['vektor', 'osm', 'google', 'gsat'];
export const DIBINGKAI = (() => { try { return window.self !== window.top; } catch (e) { return true; } })();
export const googleBasis = b => b === 'google' || b === 'gsat';
export const namaBasis = b => ({ vektor: L('Peta vektor AtrackFit', 'AtrackFit vector map'), osm: 'OpenStreetMap', google: 'Google Maps', gsat: L('Google Satelit', 'Google Satellite') })[b];

let pilih = 'vektor', gkey = '';
try { const b = localStorage.getItem('atrackfit-peta'); if (BASES.includes(b)) pilih = b; gkey = localStorage.getItem('atrackfit-gkey') || ''; } catch (e) { /* abaikan */ }
if (googleBasis(pilih) && !gkey) pilih = 'vektor';

export const useBasis = create(set => ({
  pilih, aktif: 'vektor', gagal: {}, ok: {}, err: '', gkey, gcr: '', gsesi: null, luar: false,
  ubah: o => set(o),
}));
