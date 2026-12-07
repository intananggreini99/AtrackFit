// Peta MapLibre GL JS: lapisan ISPU per ruas, batas wilayah, label jalan/desa/dusun, ikon tempat, detail OSM per kecamatan,
// rute dan penanda, serta peta dasar opsional (OSM/Google). Fungsi di sini imperatif; MapView.jsx memanggilnya saat store berubah.
import maplibregl from 'maplibre-gl';
import { DASAR, G, buildPoly, circlePoly, evAll, evCenter, nearestNode, polyLL, segCoords, toLL, toXY } from '../lib/data';
import { L } from '../lib/i18n';
import { CAT, catIdx, colorOf, ispu } from '../lib/ispu';
import { fmtKm } from '../lib/format';
import { teksJalan, steps, subRoute } from '../lib/jalan';
import { histList, histRoute } from '../lib/riwayat';
import { KAT, ikonCanvas, prioritasTempat, tempatDiRute } from '../lib/tempat';
import { hakCiptaGoogle, sesiGoogle } from '../lib/google';
import { posXY } from '../lib/lacak';
import { useApp } from '../store';
import { BASES, DIBINGKAI, googleBasis, namaBasis, useBasis } from './basis';
import { kendali } from './kendali';

const S = () => useApp.getState();
const B = () => useBasis.getState();
let map = null, siap = false, lastCat = null, kecLabels = [], mk = {}, redupLalu = null, slotLalu = -1;
const empty = () => ({ type: 'FeatureCollection', features: [] });
const line = coords => ({ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: coords } });
const wk = z => ['match', ['get', 'k'], 0, z[0], 1, z[1], 2, z[2], 3, z[3], 4, z[4], z[5]];
const WJ = {
  vek: ['interpolate', ['exponential', 1.6], ['zoom'], 9, wk([1.6, 1.3, 1.1, 0.45, 0.3, 0.2]), 13, wk([3.6, 3, 2.6, 1.7, 1.2, 0.8]), 16.5, wk([9, 8, 7, 5, 4, 2.5])],
  ras: ['interpolate', ['exponential', 1.6], ['zoom'], 9, wk([1.6, 1.3, 1.1, 0.45, 0.3, 0.2]), 13, wk([3, 2.6, 2.2, 1.4, 1, 0.7]), 16.5, wk([4.6, 4.2, 3.6, 2.8, 2.2, 1.5])],
};
const FONT = { semi: ['Barlow Semi Condensed SemiBold', 'Barlow Semi Condensed'], med: ['Barlow Semi Condensed Medium', 'Barlow Semi Condensed'], ital: ['Barlow Semi Condensed Medium Italic', 'Barlow Semi Condensed'] };
const gelap = () => document.documentElement.dataset.theme === 'dark' || (!document.documentElement.dataset.theme && matchMedia('(prefers-color-scheme: dark)').matches);
function cssColor(n) { const p = cssColor.p || (cssColor.p = document.createElement('i')); if (!p.isConnected) { p.style.display = 'none'; document.body.appendChild(p); } p.style.color = `var(${n})`; return getComputedStyle(p).color; }
function warna() {
  return { ink: cssColor('--color-tinta'), dim: cssColor('--color-redup'), map: cssColor('--color-peta'), kota: cssColor('--color-kota'), kab: cssColor('--color-kab'), kecline: cssColor('--color-batas'), air: cssColor('--color-air'),
    teal: cssColor('--color-teal'), route: '#ff5a1f', c: CAT.map((x, i) => (i === 4 && gelap() ? '#000000' : x[1])) };
}

export function buatPeta(el) {
  const c = warna(), s = S();
  map = new maplibregl.Map({ container: el, style: { version: 8, sources: {}, layers: [{ id: 'bg', type: 'background', paint: { 'background-color': c.map } }] },
    center: toLL(G.NX[s.loc], G.NY[s.loc]), zoom: 12.4, minZoom: 8.6, maxZoom: 18.5, attributionControl: false, maxBounds: [[111.45, -8.35], [112.75, -7.35]],
    dragRotate: false, pitchWithRotate: false, touchPitch: false });
  map.touchZoomRotate.disableRotation();
  kendali.peta = map;
  window.__peta = map;   // untuk uji otomatis dan debug dari konsol
  map.on('load', () => {
    const D = G.D;
    map.addSource('kec', { type: 'geojson', data: D.kecamatan });
    map.addLayer({ id: 'kec-fill', type: 'fill', source: 'kec', paint: { 'fill-color': ['case', ['==', ['get', 'kab'], 'Kota Kediri'], c.kota, c.kab] } });
    map.addSource('sungai', { type: 'geojson', data: D.sungai });
    map.addLayer({ id: 'sungai', type: 'fill', source: 'sungai', paint: { 'fill-color': c.air } });
    map.addSource('desa', { type: 'geojson', data: D.desaPoly });
    map.addLayer({ id: 'desa-line', type: 'line', source: 'desa', minzoom: 11.5, paint: { 'line-color': c.kecline, 'line-width': 0.6, 'line-dasharray': [2, 2], 'line-opacity': 0.7 } });
    map.addLayer({ id: 'uji-line', type: 'line', source: 'desa', filter: ['==', ['get', 'uji'], true], paint: { 'line-color': c.teal, 'line-width': 1.4, 'line-dasharray': [3, 2] } });
    map.addLayer({ id: 'kec-line', type: 'line', source: 'kec', paint: { 'line-color': c.kecline, 'line-width': ['interpolate', ['linear'], ['zoom'], 9, 0.8, 13, 1.6] } });
    map.addLayer({ id: 'kec-sorot', type: 'line', source: 'kec', filter: ['==', ['id'], -1], paint: { 'line-color': c.teal, 'line-width': 3, 'line-opacity': 0.85 } });
    map.addLayer({ id: 'desa-sorot', type: 'line', source: 'desa', filter: ['==', ['id'], -1], paint: { 'line-color': c.teal, 'line-width': 2.5, 'line-dasharray': [2, 1] } });
    map.addSource('asap', { type: 'geojson', data: empty() });
    map.addLayer({ id: 'asap', type: 'fill', source: 'asap', paint: { 'fill-color': '#d7263d', 'fill-opacity': ['get', 'o'] } });
    const feats = []; for (let i = 0; i < G.NS; i++) feats.push({ type: 'Feature', id: i, properties: { k: G.graf.seg.kelas[i] }, geometry: { type: 'LineString', coordinates: segCoords(i) } });
    map.addSource('jalan', { type: 'geojson', data: { type: 'FeatureCollection', features: feats } });
    map.addLayer({ id: 'jalan', type: 'line', source: 'jalan', layout: { 'line-cap': 'round', 'line-join': 'round' },
      paint: { 'line-color': ['match', ['feature-state', 'c'], 0, c.c[0], 1, c.c[1], 2, c.c[2], 3, c.c[3], 4, c.c[4], '#9aa7a9'], 'line-width': WJ.vek } });
    map.addSource('kand', { type: 'geojson', data: empty() });
    map.addLayer({ id: 'kand', type: 'line', source: 'kand', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#7d8b8d', 'line-width': 3.5, 'line-opacity': 0.85 } });
    map.addSource('hist', { type: 'geojson', data: empty() });
    map.addLayer({ id: 'hist-casing', type: 'line', source: 'hist', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#ffffff', 'line-width': ['interpolate', ['linear'], ['zoom'], 11, 6, 16, 11] } });
    map.addLayer({ id: 'hist', type: 'line', source: 'hist', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': ['match', ['get', 'c'], 0, c.c[0], 1, c.c[1], 2, c.c[2], 3, c.c[3], 4, c.c[4], '#9aa7a9'], 'line-width': ['interpolate', ['linear'], ['zoom'], 11, 3.5, 16, 7] } });
    map.addSource('rute', { type: 'geojson', data: empty() });
    map.addLayer({ id: 'rute-casing', type: 'line', source: 'rute', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#ffffff', 'line-width': 9 } });
    map.addLayer({ id: 'rute', type: 'line', source: 'rute', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': c.route, 'line-width': 5.5 } });
    map.addSource('sorot', { type: 'geojson', data: empty() });
    map.addLayer({ id: 'sorot', type: 'line', source: 'sorot', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#142024', 'line-width': 4, 'line-dasharray': [1.2, 1.2] } });
    map.addSource('lalu', { type: 'geojson', data: empty() });
    map.addLayer({ id: 'lalu', type: 'line', source: 'lalu', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#8d9a9c', 'line-width': 5 } });
    map.addSource('sensor', { type: 'geojson', data: empty() });
    map.addLayer({ id: 'sensor', type: 'circle', source: 'sensor', paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 9, 3.5, 14, 6.5], 'circle-color': ['get', 'c'], 'circle-stroke-color': '#142024', 'circle-stroke-width': 2.2 } });
    map.addSource('saya', { type: 'geojson', data: empty() });
    map.addLayer({ id: 'saya-akurasi', type: 'fill', source: 'saya', filter: ['==', ['get', 't'], 'a'], paint: { 'fill-color': '#1a73e8', 'fill-opacity': 0.12, 'fill-outline-color': '#1a73e8' } });
    map.addLayer({ id: 'saya', type: 'circle', source: 'saya', filter: ['==', ['get', 't'], 'p'], paint: { 'circle-radius': 7.5, 'circle-color': '#1a73e8', 'circle-stroke-color': '#ffffff', 'circle-stroke-width': 3 } });
    map.addSource('titik', { type: 'geojson', data: empty() });
    map.addLayer({ id: 'titik-halo', type: 'circle', source: 'titik', filter: ['==', ['get', 'p'], 1], paint: { 'circle-radius': 14, 'circle-color': c.route, 'circle-opacity': 0.25 } });
    map.addLayer({ id: 'titik', type: 'circle', source: 'titik', paint: { 'circle-radius': 7.5, 'circle-color': ['case', ['==', ['get', 'p'], 1], c.route, '#142024'], 'circle-stroke-color': '#ffffff', 'circle-stroke-width': 3 } });
    pasangLabelKec();
    map.on('zoom', () => el.classList.toggle('dekat', map.getZoom() > 13.3));
    map.on('moveend', declutter); declutter();
    map.on('click', e => {
      const ly = ['tempat-rute', 'tempat-utama', 'tempat'].filter(id => map.getLayer(id)), q = ly.length ? map.queryRenderedFeatures([[e.point.x - 10, e.point.y - 10], [e.point.x + 10, e.point.y + 10]], { layers: ly }) : [];
      if (q.length && G.TP) return S().pilihTempat(q[0].properties.i);
      S().klikPeta(e.lngLat.lng, e.lngLat.lat);
    });
    map.on('moveend', muatPetaOSM); map.on('zoomend', muatPetaOSM);
    map.on('dragstart', () => { if (S().T) S().aturIkuti(false); });
    map.on('mousemove', 'jalan', () => { map.getCanvas().style.cursor = S().picking ? 'crosshair' : 'pointer'; });
    map.on('mouseleave', 'jalan', () => { map.getCanvas().style.cursor = S().picking ? 'crosshair' : ''; });
    map.on('moveend', () => { clearTimeout(ambilHakCipta.tm); ambilHakCipta.tm = setTimeout(ambilHakCipta, 450); });
    siap = true; lastCat = new Int8Array(G.NS).fill(-1); kendali.siap = true;
    catJalan(); gambar();
    setBase(B().pilih, { otomatis: true });
    const muatHuruf = document.fonts ? Promise.all(['600 16px "Barlow Semi Condensed"', '500 16px "Barlow Semi Condensed"', 'italic 500 16px "Barlow Semi Condensed"'].map(f => document.fonts.load(f).catch(() => null))) : Promise.resolve();
    Promise.race([muatHuruf, new Promise(r => setTimeout(r, 2500))]).then(() => tambahLabel(warna()));
  });
  Object.assign(kendali, {
    fitNodes, fokusNode: n => siap && map.easeTo({ center: toLL(G.NX[n], G.NY[n]), zoom: Math.max(map.getZoom(), 13), duration: 500 }),
    pusatkan: (ll, z = 13, durasi = 500) => map && map.easeTo({ center: ll, zoom: Math.max(siap ? map.getZoom() : 0, z), duration: durasi }),
    terbangKe: bb => { if (siap && bb) map.fitBounds([[bb[0], bb[1]], [bb[2], bb[3]]], { padding: 40, duration: 600, maxZoom: 15 }); },
    zoom: () => (map ? map.getZoom() : 13),
  });
  const mq = matchMedia('(prefers-color-scheme: dark)'); mq.addEventListener?.('change', terapkanTema);
  const mo = new MutationObserver(terapkanTema); mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  const ro = new ResizeObserver(() => map && map.resize()); ro.observe(el);
  return () => { ro.disconnect(); mo.disconnect(); mq.removeEventListener?.('change', terapkanTema); map.remove(); map = null; siap = false; kendali.siap = false; mk = {}; kecLabels = []; };
}

export function fitNodes(list) {
  if (!siap || !list.length) return;
  let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
  for (const r of list) { const q = buildPoly(r); q.xs.forEach((x, i) => { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, q.ys[i]); y1 = Math.max(y1, q.ys[i]); }); }
  map.fitBounds([toLL(x0, y0), toLL(x1, y1)], { padding: 30, duration: 500, maxZoom: 15.5 });
}
export const zoomMasuk = () => siap && map.zoomIn();
export const zoomKeluar = () => siap && map.zoomOut();
export const seluruhKediri = () => siap && map.fitBounds([[111.79, -8.02], [112.42, -7.59]], { padding: 16, duration: 600 });
export function ikutiPosisi() {
  if (!siap) return; const s = S();
  if (s.T) { const [x, y] = posXY(s.T); return map.easeTo({ center: toLL(x, y), zoom: Math.max(map.getZoom(), 14.5) }); }
  if (s.gps && s.gpsStatus === 'ok') return map.easeTo({ center: [s.gps.lon, s.gps.lat], zoom: Math.max(map.getZoom(), 15) });
  const n = s.tab === 'rute' ? s.plan.start : s.loc;
  map.easeTo({ center: toLL(G.NX[n], G.NY[n]), zoom: Math.max(map.getZoom(), 13) });
}
export const ikutiSaatLacak = ll => { if (siap) map.jumpTo({ center: ll }); };

function pasangLabelKec() {
  for (const f of G.D.kecamatan.features) {
    const el = document.createElement('div'); el.className = 'kl' + (f.properties.kab === 'Kota Kediri' ? ' kota' : ''); el.textContent = f.properties.nama;
    kecLabels.push(new maplibregl.Marker({ element: el }).setLngLat([f.properties.lx, f.properties.ly]).addTo(map));
  }
}
function declutter() {
  const boxes = [], z = map.getZoom();
  const order = kecLabels.map((m, i) => i).sort((a, b) => (kecLabels[b].getElement().classList.contains('kota') ? 1 : 0) - (kecLabels[a].getElement().classList.contains('kota') ? 1 : 0));
  for (const i of order) {
    const m = kecLabels[i], el = m.getElement(), p = map.project(m.getLngLat()), w = el.textContent.length * 6.6 + 6, h = 15;
    const b = [p.x - w / 2, p.y - h / 2, p.x + w / 2, p.y + h / 2], hit = boxes.some(q => b[0] < q[2] && b[2] > q[0] && b[1] < q[3] && b[3] > q[1]);
    el.style.visibility = hit || z > 13.3 ? 'hidden' : 'visible'; if (!hit) boxes.push(b);
  }
  chipDeclutter();
}
function chipDeclutter() {   // label jarak antartitik: sembunyikan yang menumpuk penanda atau label lain
  const pins = [], placed = [];
  for (const k in mk) { if (!k.startsWith('chip')) { const p = map.project(mk[k].getLngLat()); pins.push([p.x - 2, p.y - 28, p.x + 28, p.y + 2]); } }
  for (const k in mk) {
    if (!k.startsWith('chip')) continue;
    const el = mk[k].getElement(), p = map.project(mk[k].getLngLat()), w = el.textContent.length * 6.5 + 16;
    const b = [p.x - w / 2, p.y - 10, p.x + w / 2, p.y + 10], hit = pins.concat(placed).some(q => b[0] < q[2] && b[2] > q[0] && b[1] < q[3] && b[3] > q[1]);
    el.style.visibility = hit ? 'hidden' : 'visible'; if (!hit) placed.push(b);
  }
}

// ---------- label jalan, desa, nomor rumah, dan ikon tempat
function garisLabel() {
  const by = new Map(), U = G.graf.seg.u, V = G.graf.seg.v, K = G.graf.seg.kelas;
  for (let s = 0; s < G.NS; s++) { const t = teksJalan(s); if (!t) continue; let g = by.get(t.text); if (!g) { g = { t, segs: [] }; by.set(t.text, g); } g.segs.push(s); }
  const feats = [];
  for (const { t, segs } of by.values()) {
    const at = new Map(); for (const s of segs) for (const n of [U[s], V[s]]) { if (!at.has(n)) at.set(n, []); at.get(n).push(s); }
    const used = new Set();
    // sambung ruas bernama sama menjadi garis yang selurus mungkin (belokan > 50° memutus garis) agar label muat
    const arah = (a, b) => [b[0] - a[0], b[1] - a[1]], sudut = (u, v) => Math.abs(Math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])) * 180 / Math.PI;
    const lanjut = (node, dirIn, keluar) => {
      let best, bs = 50;
      for (const s of at.get(node) || []) {
        if (used.has(s)) continue; const c = segCoords(s, keluar ? U[s] !== node : V[s] !== node);
        const d = keluar ? arah(c[0], c[Math.min(1, c.length - 1)]) : arah(c[Math.max(0, c.length - 2)], c[c.length - 1]); const a = sudut(dirIn, d); if (a < bs) { bs = a; best = s; }
      }
      return best;
    };
    for (const s0 of segs) {
      if (used.has(s0)) continue; used.add(s0);
      let coords = segCoords(s0), head = U[s0], tail = V[s0], k = K[s0];
      for (;;) { const nx = lanjut(tail, arah(coords[coords.length - 2], coords[coords.length - 1]), true); if (nx === undefined) break; used.add(nx); const rev = U[nx] !== tail; coords = coords.concat(segCoords(nx, rev).slice(1)); tail = rev ? U[nx] : V[nx]; k = Math.min(k, K[nx]); }
      for (;;) { const nx = lanjut(head, arah(coords[0], coords[1]), false); if (nx === undefined) break; used.add(nx); const rev = V[nx] !== head; coords = segCoords(nx, rev).slice(0, -1).concat(coords); head = rev ? V[nx] : U[nx]; k = Math.min(k, K[nx]); }
      feats.push({ type: 'Feature', properties: { n: t.text, k, g: t.gang }, geometry: { type: 'LineString', coordinates: coords } });
    }
  }
  return { type: 'FeatureCollection', features: feats };
}
function titikDesa() {
  const feats = [];
  for (const f of G.D.desaPoly.features) {
    const ring = f.geometry.type === 'Polygon' ? f.geometry.coordinates[0] : f.geometry.coordinates.map(p => p[0]).sort((a, b) => b.length - a.length)[0];
    let A = 0, cx = 0, cy = 0; for (let i = 0; i < ring.length - 1; i++) { const [x0, y0] = ring[i], [x1, y1] = ring[i + 1], c = x0 * y1 - x1 * y0; A += c; cx += (x0 + x1) * c; cy += (y0 + y1) * c; }
    if (Math.abs(A) < 1e-12) continue;
    feats.push({ type: 'Feature', properties: { n: f.properties.nama }, geometry: { type: 'Point', coordinates: [cx / (3 * A), cy / (3 * A)] } });
  }
  return { type: 'FeatureCollection', features: feats };
}
function tambahLabel(c) {
  if (!map || map.getSource('jalan-label')) return;
  const z = (a, b, c2, d) => ['interpolate', ['linear'], ['zoom'], a, b, c2, d];
  const jalanL = (id, filter, minzoom, font, size, tengah) => map.addLayer({ id, type: 'symbol', source: 'jalan-label', minzoom, filter,
    layout: { 'symbol-placement': tengah ? 'line-center' : 'line', 'text-field': ['get', 'n'], 'text-font': font, 'text-size': size, 'text-max-angle': 45, 'text-padding': 2,
      'symbol-spacing': z(12, 150, 17, 230), 'text-letter-spacing': 0.01, 'text-rotation-alignment': 'map', 'text-pitch-alignment': 'viewport', 'symbol-sort-key': ['get', 'k'] },
    paint: { 'text-color': id === 'lbl-gang' ? c.dim : c.ink, 'text-halo-color': c.map, 'text-halo-width': 1.7, 'text-halo-blur': 0.4 } }, 'sensor');
  map.addSource('desa-label', { type: 'geojson', data: titikDesa() });
  map.addLayer({ id: 'lbl-desa', type: 'symbol', source: 'desa-label', minzoom: 12.3,
    layout: { 'text-field': ['get', 'n'], 'text-font': FONT.ital, 'text-size': z(12.3, 12, 16, 15), 'text-letter-spacing': 0.04, 'text-padding': 8, 'text-max-width': 8 },
    paint: { 'text-color': c.dim, 'text-halo-color': c.map, 'text-halo-width': 1.6, 'text-opacity': z(12.3, 0, 12.8, 1) } }, 'kand');
  map.addSource('jalan-label', { type: 'geojson', data: garisLabel() });
  jalanL('lbl-gang', ['==', ['get', 'g'], 1], 15.2, FONT.med, z(15.2, 10.5, 18, 12.5), true);
  jalanL('lbl-jalan', ['all', ['==', ['get', 'g'], 0], ['>', ['get', 'k'], 2]], 13.9, FONT.med, z(13.9, 10.5, 18, 13.5));
  jalanL('lbl-jalan-besar', ['all', ['==', ['get', 'g'], 0], ['<=', ['get', 'k'], 2]], 12, FONT.semi, z(12, 10.5, 17, 14));
  map.addSource('nomor', { type: 'geojson', data: empty() });
  map.addLayer({ id: 'nomor', type: 'symbol', source: 'nomor', minzoom: 16.4, layout: { 'text-field': ['get', 't'], 'text-font': FONT.med, 'text-size': 10.5, 'text-padding': 1 },
    paint: { 'text-color': c.dim, 'text-halo-color': c.map, 'text-halo-width': 1.2 } }, 'sensor');
  for (const k in KAT) { const cv = ikonCanvas(k, 2), g = cv.getContext('2d'); map.addImage('t-' + k, g.getImageData(0, 0, cv.width, cv.height), { pixelRatio: 2 }); }
  map.addSource('tempat', { type: 'geojson', data: empty() });
  map.addSource('tempat-rute', { type: 'geojson', data: empty() });
  const tl = (id, src, minzoom, filter, size, teks) => map.addLayer({ id, type: 'symbol', source: src, minzoom, ...(filter ? { filter } : {}),
    layout: { 'icon-image': ['concat', 't-', ['get', 'k']], 'icon-size': size, 'symbol-sort-key': ['get', 'p'], 'icon-padding': 2,
      'text-field': teks, 'text-font': FONT.semi, 'text-size': z(12, 11, 17, 13), 'text-anchor': 'top', 'text-offset': [0, 0.95], 'text-max-width': 9, 'text-optional': true, 'text-padding': 3 },
    paint: { 'text-color': c.ink, 'text-halo-color': c.map, 'text-halo-width': 1.7 } }, 'titik-halo');
  tl('tempat', 'tempat', 13.2, ['>', ['get', 'p'], 2], z(13.2, 0.72, 16, 1), ['step', ['zoom'], '', 15, ['get', 'n']]);
  tl('tempat-utama', 'tempat', 11.2, ['<=', ['get', 'p'], 2], z(11.2, 0.7, 15, 1), ['step', ['zoom'], '', 13, ['get', 'n']]);
  tl('tempat-rute', 'tempat-rute', 10.5, null, z(10.5, 0.85, 15, 1.12), ['get', 'n']);
  for (const id of ['tempat', 'tempat-utama']) { map.on('mouseenter', id, () => { map.getCanvas().style.cursor = 'pointer'; }); map.on('mouseleave', id, () => { map.getCanvas().style.cursor = ''; }); }
  isiTempat(); gayaBasis(); pasangPetaOSM(); gambar();
}
export function isiTempat() {
  if (!G.TP || !siap || !map.getSource('tempat')) return;
  map.getSource('tempat').setData({ type: 'FeatureCollection', features: G.TP.list.map(p => ({ type: 'Feature', properties: { i: p.i, k: p.k, n: p.nama, p: prioritasTempat(p) }, geometry: { type: 'Point', coordinates: [p.lon, p.lat] } })) });
  map.getSource('nomor').setData({ type: 'FeatureCollection', features: G.TP.nomor.map(([lon, lat, t]) => ({ type: 'Feature', properties: { t }, geometry: { type: 'Point', coordinates: [lon, lat] } })) });
}

// ---------- detail peta OpenStreetMap per kecamatan (peta/<kode>.json dari ekstrak PBF), dimuat saat terlihat
const PETA = { indeks: null, status: 'belum', dimuat: new Set(), bgn: [], lahan: [], airPoly: [], air: [], jalan: [], ikon: [], dusun: [], antre: 0 };
export const statusPetaOSM = () => PETA;
const LAHAN_WARNA = { pertanian: ['#e7efd3', '#232a1d'], kebun: ['#dcebc9', '#1f2a1b'], hutan: ['#cfe3bf', '#1b2918'], semak: ['#e4eed8', '#222a1e'],
  permukiman: ['#efebe4', '#272422'], niaga: ['#f2e5df', '#2c2320'], industri: ['#e9e4ef', '#26222b'], makam: ['#dce7d7', '#20281e'],
  taman: ['#d2ecc8', '#1b2c17'], rawa: ['#d5e9e8', '#1b2d2c'], batuan: ['#e8e4dd', '#2a2825'], air: ['#bfdcf0', '#17303f'] };
const dekode = (a, o, sk) => { const out = []; let x = 0, y = 0; for (let i = 0; i < a.length; i += 2) { x += a[i]; y += a[i + 1]; out.push([o[0] + x / sk, o[1] + y / sk]); } return out; };
function muatPetaOSM() {
  if (!siap || map.getZoom() < 12.5) return;
  if (!PETA.indeks) {
    if (PETA.status !== 'belum') return;
    PETA.status = 'memuat';
    Promise.all([fetch(DASAR + 'peta/indeks.json').then(r => (r.ok ? r.json() : null)), fetch(DASAR + 'peta/dusun.json').then(r => (r.ok ? r.json() : [])).catch(() => [])])
      .then(([j, du]) => {
        PETA.indeks = j; PETA.status = j ? 'ada' : 'tidak ada'; if (!j) return;
        PETA.dusun = (du || []).map(([n, jenis, x, y, kd]) => ({ type: 'Feature', properties: { n, j: jenis, kd }, geometry: { type: 'Point', coordinates: [x, y] } }));
        pasangPetaOSM(); useApp.setState(st => ({ dataVer: st.dataVer + 1 })); muatPetaOSM();
      }).catch(() => { PETA.status = 'tidak ada'; });
    return;
  }
  const b = map.getBounds();
  for (const p of PETA.indeks.potongan) {
    if (PETA.dimuat.has(p.kode)) continue;
    const [w, so, e, n] = p.bbox;
    if (e < b.getWest() || w > b.getEast() || n < b.getSouth() || so > b.getNorth()) continue;
    PETA.dimuat.add(p.kode); PETA.antre++;
    fetch(DASAR + 'peta/' + p.berkas).then(r => (r.ok ? r.json() : null)).then(g => { PETA.antre--; if (g) tambahPotongan(g); })
      .catch(() => { PETA.antre--; PETA.dimuat.delete(p.kode); });
  }
}
function tambahPotongan(g) {
  const o = g.o, sk = g.skala, F = (geometry, properties) => ({ type: 'Feature', properties: properties || {}, geometry });
  for (const r of g.bangunan) { const c = dekode(r, o, sk); if (c.length < 3) continue; c.push(c[0]); PETA.bgn.push(F({ type: 'Polygon', coordinates: [c] })); }
  for (const k in g.lahan) for (const rings of g.lahan[k]) { const cs = rings.map(r => dekode(r, o, sk)).filter(r => r.length >= 4); if (cs.length) (k === 'air' ? PETA.airPoly : PETA.lahan).push(F({ type: 'Polygon', coordinates: cs }, { k })); }
  for (const [ww, n, a] of g.air) PETA.air.push(F({ type: 'LineString', coordinates: dekode(a, o, sk) }, { w: ww, n: n >= 0 ? g.nama[n] : '' }));
  for (const [hw, n, a] of g.jalan) PETA.jalan.push(F({ type: 'LineString', coordinates: dekode(a, o, sk) }, { h: g.kelas_jalan[hw], n: n >= 0 ? g.nama[n] : '' }));
  for (const [k, x, y] of g.ikon) PETA.ikon.push(F({ type: 'Point', coordinates: [o[0] + x / sk, o[1] + y / sk] }, { k }));
  clearTimeout(tambahPotongan.tm); tambahPotongan.tm = setTimeout(isiPetaOSM, PETA.antre ? 250 : 0);
}
function isiPetaOSM() {
  if (!map || !map.getSource('osm-bgn')) return;
  const fc = features => ({ type: 'FeatureCollection', features });
  map.getSource('osm-bgn').setData(fc(PETA.bgn)); map.getSource('osm-lahan').setData(fc(PETA.lahan.concat(PETA.airPoly)));
  map.getSource('osm-air').setData(fc(PETA.air)); map.getSource('osm-jalan').setData(fc(PETA.jalan)); map.getSource('osm-ikon').setData(fc(PETA.ikon));
}
function warnaPetaOSM() {
  if (!map.getLayer('osm-lahan')) return;
  const g = gelap() ? 1 : 0, c = warna();
  map.setPaintProperty('osm-lahan', 'fill-color', ['match', ['get', 'k'], ...Object.entries(LAHAN_WARNA).flatMap(([k, v]) => [k, v[g]]), LAHAN_WARNA.semak[g]]);
  map.setPaintProperty('osm-bgn', 'fill-color', g ? '#3a3631' : '#dcd5cb');
  map.setPaintProperty('osm-bgn', 'fill-outline-color', g ? '#4a453f' : '#c6bdb1');
  map.setPaintProperty('osm-air', 'line-color', g ? '#2f5d7c' : '#86b9de');
  map.setPaintProperty('osm-jalan', 'line-color', g ? '#4b4a47' : '#ffffff');
  map.setPaintProperty('osm-jalan-tepi', 'line-color', g ? '#2a2927' : '#d2ccc3');
  for (const id of ['osm-jalan-lbl', 'osm-air-lbl', 'lbl-dusun']) if (map.getLayer(id)) { map.setPaintProperty(id, 'text-color', id === 'osm-air-lbl' ? (g ? '#7fb3d6' : '#3f78a3') : c.dim); map.setPaintProperty(id, 'text-halo-color', c.map); }
}
function pasangPetaOSM() {
  if (!siap || !PETA.indeks || map.getSource('osm-bgn') || !map.getLayer('jalan')) return;
  const kosong = empty(), z = (a, b, cc, d) => ['interpolate', ['linear'], ['zoom'], a, b, cc, d];
  // lebar menurut jenis dan zoom: interpolate di luar, match di tiap titik henti (MapLibre hanya mengizinkan satu ekspresi zoom)
  const zm = (z0, p0, d0, z1, p1, d1, k) => ['interpolate', ['linear'], ['zoom'], z0, ['match', ['get', k], ...p0, d0], z1, ['match', ['get', k], ...p1, d1]];
  for (const id of ['osm-bgn', 'osm-lahan', 'osm-air', 'osm-jalan', 'osm-ikon']) map.addSource(id, { type: 'geojson', data: kosong, tolerance: 0.3, buffer: 32 });
  map.addSource('osm-dusun', { type: 'geojson', data: { type: 'FeatureCollection', features: PETA.dusun } });
  map.addLayer({ id: 'osm-lahan', type: 'fill', source: 'osm-lahan', minzoom: 12.5, paint: { 'fill-color': '#e4eed8', 'fill-opacity': z(12.5, 0, 13.2, 1) } }, 'sungai');
  map.addLayer({ id: 'osm-air', type: 'line', source: 'osm-air', minzoom: 12.5, layout: { 'line-cap': 'round', 'line-join': 'round' },
    paint: { 'line-color': '#86b9de', 'line-width': zm(12.5, ['river', 2, 'canal', 1.4, 'stream', 0.8], 0.4, 17, ['river', 7, 'canal', 4, 'stream', 2.5], 1.6, 'w') } }, 'desa-line');
  map.addLayer({ id: 'osm-bgn', type: 'fill', source: 'osm-bgn', minzoom: 14.3, paint: { 'fill-color': '#dcd5cb', 'fill-outline-color': '#c6bdb1', 'fill-opacity': z(14.3, 0, 15, 1) } }, 'desa-line');
  map.addLayer({ id: 'osm-jalan-tepi', type: 'line', source: 'osm-jalan', minzoom: 14, layout: { 'line-cap': 'round', 'line-join': 'round' },
    paint: { 'line-color': '#d2ccc3', 'line-width': zm(14, ['service', 1.6, 'track', 1.6], 1.2, 18, ['service', 6, 'track', 5], 4, 'h') } }, 'jalan');
  map.addLayer({ id: 'osm-jalan', type: 'line', source: 'osm-jalan', minzoom: 14, layout: { 'line-cap': 'round', 'line-join': 'round' },
    paint: { 'line-color': '#ffffff', 'line-width': zm(14, ['service', 0.8, 'track', 0.8], 0.6, 18, ['service', 4.4, 'track', 3.4], 2.6, 'h'),
      'line-dasharray': ['match', ['get', 'h'], 'track', ['literal', [3, 2]], 'path', ['literal', [2, 1.5]], 'footway', ['literal', [2, 1.5]], ['literal', [1, 0]]] } }, 'jalan');
  const lbl = { 'text-font': FONT.med, 'text-padding': 2, 'text-max-angle': 40 };
  map.addLayer({ id: 'osm-jalan-lbl', type: 'symbol', source: 'osm-jalan', minzoom: 16, filter: ['!=', ['get', 'n'], ''],
    layout: { ...lbl, 'symbol-placement': 'line', 'text-field': ['get', 'n'], 'text-size': z(16, 10.5, 18, 12), 'symbol-spacing': 200 }, paint: { 'text-color': '#666', 'text-halo-color': '#fff', 'text-halo-width': 1.4 } });
  map.addLayer({ id: 'osm-air-lbl', type: 'symbol', source: 'osm-air', minzoom: 13.5, filter: ['all', ['!=', ['get', 'n'], ''], ['match', ['get', 'w'], ['river', 'canal'], true, false]],
    layout: { ...lbl, 'text-font': FONT.ital, 'symbol-placement': 'line', 'text-field': ['get', 'n'], 'text-size': z(13.5, 11, 17, 13), 'symbol-spacing': 320 }, paint: { 'text-color': '#3f78a3', 'text-halo-color': '#fff', 'text-halo-width': 1.4 } });
  if (map.hasImage('t-masjid')) map.addLayer({ id: 'osm-ikon', type: 'symbol', source: 'osm-ikon', minzoom: 15.3,
    layout: { 'icon-image': ['concat', 't-', ['get', 'k']], 'icon-size': z(15.3, 0.6, 18, 0.85), 'icon-allow-overlap': false, 'icon-padding': 1 }, paint: { 'icon-opacity': 0.85 } });
  map.addLayer({ id: 'lbl-dusun', type: 'symbol', source: 'osm-dusun', minzoom: 13.4,
    layout: { 'text-field': ['get', 'n'], 'text-font': FONT.ital, 'text-size': z(13.4, 10.5, 17, 13), 'text-padding': 6, 'text-max-width': 8, 'text-optional': true },
    paint: { 'text-color': '#666', 'text-halo-color': '#fff', 'text-halo-width': 1.5 } });
  if (map.getLayer('sungai')) map.setLayerZoomRange('sungai', 0, 12.6);   // sungai OSM lebih rinci saat diperbesar
  warnaPetaOSM(); gayaBasis(); isiPetaOSM();
}

// ---------- tema, warna ISPU ruas, sensor dan asap
function terapkanTema() {
  if (!siap) return; const c = warna();
  map.setPaintProperty('bg', 'background-color', c.map);
  map.setPaintProperty('kec-fill', 'fill-color', ['case', ['==', ['get', 'kab'], 'Kota Kediri'], c.kota, c.kab]);
  map.setPaintProperty('sungai', 'fill-color', c.air); map.setPaintProperty('desa-line', 'line-color', c.kecline); map.setPaintProperty('kec-line', 'line-color', c.kecline);
  map.setPaintProperty('uji-line', 'line-color', c.teal); map.setPaintProperty('kec-sorot', 'line-color', c.teal); map.setPaintProperty('desa-sorot', 'line-color', c.teal);
  for (const id of ['lbl-desa', 'lbl-gang', 'lbl-jalan', 'lbl-jalan-besar', 'nomor', 'tempat', 'tempat-utama', 'tempat-rute']) {
    if (!map.getLayer(id)) continue;
    map.setPaintProperty(id, 'text-color', ['lbl-desa', 'lbl-gang', 'nomor'].includes(id) ? c.dim : c.ink); map.setPaintProperty(id, 'text-halo-color', c.map);
  }
  gayaBasis(); warnaPetaOSM();
}
export function catJalan() {
  if (!siap) return;
  for (let s = 0; s < G.NS; s++) { const c = catIdx(G.FI[s]); if (c !== lastCat[s]) { lastCat[s] = c; map.setFeatureState({ source: 'jalan', id: s }, { c }); } }
  const t = S().t, fs = [];
  for (const e of evAll()) {
    const tau = (t - e.t0) / e.dur; if (tau <= 0 || tau >= 1) continue; const [cx, cy] = evCenter(e, t), g = Math.sin(Math.PI * tau) ** 1.5;
    for (const [k, o] of [[2.2, 0.10], [1.4, 0.14], [0.7, 0.2]]) fs.push({ type: 'Feature', properties: { o: o * g }, geometry: { type: 'Polygon', coordinates: circlePoly(cx, cy, e.r * k) } });
  }
  map.getSource('asap').setData({ type: 'FeatureCollection', features: fs });
  const slot = Math.min(143, Math.floor(t / 10));
  if (slot !== slotLalu || catJalan.paksa) {
    slotLalu = slot; catJalan.paksa = false;
    map.getSource('sensor').setData({ type: 'FeatureCollection', features: G.D.sensor.map(sn => ({ type: 'Feature', properties: { c: sn.pm25[slot] == null ? '#8a8f90' : colorOf(ispu('pm25', sn.pm25[slot])) }, geometry: { type: 'Point', coordinates: [sn.lon, sn.lat] } })) });
  }
}
export function sensorUlang() { catJalan.paksa = true; catJalan(); }

// ---------- rute, penanda, sorotan wilayah
function pin(label, color) { const el = document.createElement('div'); el.className = 'pin'; el.style.background = color; const s = document.createElement('span'); s.textContent = label; el.appendChild(s); return el; }
function syncMarkers(list) {
  const keep = new Set(list.map(m => m.key));
  for (const k in mk) if (!keep.has(k)) { mk[k].remove(); delete mk[k]; }
  for (const m of list) {
    const ll = m.ll || toLL(G.NX[m.node], G.NY[m.node]), chip = m.cls === 'chip', sig = chip ? 'chip' : `${m.label}|${m.color}|${m.drag ? 1 : 0}|${m.title || ''}`;
    let o = mk[m.key];
    if (o && o._sig !== sig) { o.remove(); delete mk[m.key]; o = null; }
    if (!o) {
      const el = chip ? Object.assign(document.createElement('div'), { className: 'legchip' }) : pin(m.label, m.color);
      if (m.title) el.title = m.title;
      o = new maplibregl.Marker({ element: el, anchor: chip ? 'center' : 'bottom-left', offset: chip ? [0, 0] : [-2, 2], draggable: !!m.drag }).setLngLat(ll);
      o._sig = sig; o._key = m.key;
      if (m.drag) o.on('dragstart', () => window.addEventListener('mouseup', () => map.fire('mouseup'), { once: true }));   // lepas di luar peta tetap mengakhiri geser
      if (m.drag) o.on('dragend', () => { const p = o.getLngLat(), [x, y] = toXY(p.lng, p.lat); S().geser(o._key, nearestNode(x, y)); });
      o.addTo(map); mk[m.key] = o;
    } else o.setLngLat(ll);
    if (chip) o.getElement().textContent = m.label;
  }
}
export function bersihkanPenanda() { for (const k in mk) { mk[k].remove(); delete mk[k]; } }
const rutePlan = s => (s.T || s.tab !== 'rute' ? null : (s.rmode === 'rek' ? s.cands[s.sel] : s.cust.route));

export function gambar() {
  if (!siap) return;
  const s = S(), T = s.T, P = s.plan, kand = [], titik = [], mks = [], teal = cssColor('--color-teal');
  let rute = [], lalu = [];
  if (T) {
    const [x, y] = posXY(T), cur = toLL(x, y), p = T.poly, a = T.r.nodes[0], b = T.r.nodes[T.r.nodes.length - 1];
    lalu = [line(polyLL(p, 0, T.pi).concat([cur]))]; rute = [line([cur].concat(polyLL(p, T.pi + 1, p.xs.length - 1)))];
    titik.push({ type: 'Feature', properties: { p: 1 }, geometry: { type: 'Point', coordinates: cur } });
    mks.push({ key: 'ts', node: a, label: a === b ? 'SF' : 'S', color: teal }); if (a !== b) mks.push({ key: 'tf', node: b, label: 'F', color: '#142024' });
  } else if (s.tab === 'rute' && s.rmode === 'rek') {
    s.cands.forEach((r, i) => { const l = line(polyLL(buildPoly(r), 0, 1e9)); if (i === s.sel) rute = [l]; else kand.push(l); });
    mks.push({ key: 'rs', node: P.start, label: 'S', color: teal, drag: true, title: L('Geser untuk memindahkan start', 'Drag to move the start') });
    const r = s.cands[s.sel]; if (r && r.kind === 'satu_arah') mks.push({ key: 'rf', node: r.nodes[r.nodes.length - 1], label: 'F', color: '#142024' });
  } else if (s.tab === 'rute') {
    const c = s.cust, r = c.route, k = c.pts.length, loop = k >= 2 && c.pts[k - 1] === c.pts[0];
    if (r) rute = [line(polyLL(buildPoly(r), 0, 1e9))];
    c.pts.forEach((p, i) => {
      if (loop && i === k - 1) return; const lab = i === 0 ? (loop ? 'SF' : 'S') : (i === k - 1 ? 'F' : String(i));
      mks.push({ key: 'c' + i, node: p, label: lab, color: i === 0 ? teal : (i === k - 1 ? '#142024' : '#5b6b6e'), drag: true, title: L('Geser untuk mengubah titik', 'Drag to move this point') });
    });
    if (r) r.legs.forEach((lg, i) => { if (!lg.len) return; const q = buildPoly(lg), m = Math.floor(q.xs.length / 2); mks.push({ key: 'chip' + i, ll: toLL(q.xs[m], q.ys[m]), label: fmtKm(lg.len), cls: 'chip' }); });
  }
  let hist = [];
  if (!T && s.tab === 'riwayat' && G.HM) {
    const sel = s.hist.sel && G.H.find(h => h.id === s.hist.sel);
    if (sel) {
      const r = histRoute(sel), a = r.nodes[0], b = r.nodes[r.nodes.length - 1], U = G.graf.seg.u;
      hist = r.segs.map((sg, i) => ({ type: 'Feature', properties: { c: sel.kat[i] ?? 0 }, geometry: { type: 'LineString', coordinates: segCoords(sg, U[sg] !== r.nodes[i]) } }));
      mks.push({ key: 'hs', node: a, label: a === b ? 'SF' : 'S', color: teal }); if (a !== b) mks.push({ key: 'hf', node: b, label: 'F', color: '#142024' });
    } else for (const h of histList(s)) kand.push(line(polyLL(buildPoly(histRoute(h)), 0, 1e9)));
  }
  const redup = s.tab === 'riwayat';
  if (redupLalu !== redup) {
    redupLalu = redup; gayaBasis(); map.setPaintProperty('kand', 'line-color', redup ? teal : '#7d8b8d');
    map.setPaintProperty('sensor', 'circle-opacity', redup ? 0.25 : 1); map.setPaintProperty('sensor', 'circle-stroke-opacity', redup ? 0.25 : 1);
  }
  map.getSource('hist').setData({ type: 'FeatureCollection', features: hist });
  const g = s.gps, saya = [];
  if (!T && g && s.gpsStatus === 'ok') {
    if (g.acc > 15) saya.push({ type: 'Feature', properties: { t: 'a' }, geometry: { type: 'Polygon', coordinates: circlePoly(g.x, g.y, Math.min(g.acc, 3000)) } });
    saya.push({ type: 'Feature', properties: { t: 'p' }, geometry: { type: 'Point', coordinates: [g.lon, g.lat] } });
  }
  map.getSource('saya').setData({ type: 'FeatureCollection', features: saya });
  if (!T && s.tab === 'udara') titik.push({ type: 'Feature', properties: { p: 0 }, geometry: { type: 'Point', coordinates: toLL(G.NX[s.loc], G.NY[s.loc]) } });
  map.getSource('kand').setData({ type: 'FeatureCollection', features: kand });
  map.getSource('rute').setData({ type: 'FeatureCollection', features: rute });
  map.getSource('lalu').setData({ type: 'FeatureCollection', features: lalu });
  map.getSource('titik').setData({ type: 'FeatureCollection', features: titik });
  const pr = rutePlan(s), sg = s.sorot && pr && s.sorot.r === pr ? steps(pr)[s.sorot.k] : null;
  map.getSource('sorot').setData({ type: 'FeatureCollection', features: sg ? [line(polyLL(buildPoly(subRoute(pr, sg)), 0, 1e9))] : [] });
  if (map.getSource('tempat-rute')) {
    const rr = T ? T.r : pr;
    map.getSource('tempat-rute').setData({ type: 'FeatureCollection', features: tempatDiRute(rr).map(p => ({ type: 'Feature', properties: { i: p.i, k: p.k, n: p.nama, p: 0 }, geometry: { type: 'Point', coordinates: [p.lon, p.lat] } })) });
  }
  const w = s.tab === 'udara' ? s.wilSorot : null;
  map.setFilter('kec-sorot', ['==', ['id'], w && w.k >= 0 ? w.k : -1]);
  map.setFilter('desa-sorot', ['==', ['id'], w && w.d >= 0 ? w.d : -1]);
  syncMarkers(mks); chipDeclutter();
}

// ---------- peta dasar: vektor AtrackFit, OpenStreetMap, Google Maps, Google Satelit (Map Tiles API).
// Ubin dari luar butuh akses ke server peta (pratinjau artifact di claude.ai memblokirnya); bila gagal, peta kembali
// ke vektor AtrackFit. Isi Google hanya ditampilkan, tidak disalin ke dataset.
let nBasis = 0, pantau = null;
export async function setBase(b, o = {}) {
  if (!BASES.includes(b)) b = 'vektor';
  const st = B();
  if (googleBasis(b) && !st.gkey) { S().aturBaseOpen(true); st.ubah({ err: L('Masukkan API key Google Maps Platform dulu.', 'Enter a Google Maps Platform API key first.') }); return; }
  if (!o.otomatis) { st.ubah({ pilih: b }); try { localStorage.setItem('atrackfit-peta', b); } catch (e) { /* abaikan */ } }
  st.ubah({ err: '' });
  const n = ++nBasis;
  if (!siap) return;
  let tiles = null, maxzoom = 19;
  if (b === 'osm') tiles = ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'];
  else if (googleBasis(b)) {
    st.ubah({ aktif: b });
    try {
      const ss = await sesiGoogle(b, B().gkey); if (n !== nBasis) return;
      B().ubah({ gsesi: ss, gcr: '' });
      tiles = [`https://tile.googleapis.com/v1/2dtiles/{z}/{x}/{y}?session=${encodeURIComponent(ss.session)}&key=${encodeURIComponent(B().gkey)}`]; maxzoom = 22;
    } catch (e) { if (n !== nBasis) return; return gagalBasis(b, e); }
  }
  if (map.getLayer('basis')) map.removeLayer('basis'); if (map.getSource('basis')) map.removeSource('basis');
  B().ubah({ aktif: b, ok: { ...B().ok, [b]: false } }); clearTimeout(pantauBasis.tm);
  if (tiles) {
    map.addSource('basis', { type: 'raster', tiles, tileSize: 256, minzoom: 0, maxzoom });
    map.addLayer({ id: 'basis', type: 'raster', source: 'basis', paint: { 'raster-fade-duration': 120 } }, 'kec-fill');
    pantauBasis(b, n);
  }
  gayaBasis();
}
function pantauBasis(b, n) {
  let gagal = 0;
  if (pantau) { map.off('sourcedata', pantau[0]); map.off('error', pantau[1]); }
  const ok = e => {
    if (e.sourceId === 'basis' && e.tile && B().aktif === b && !B().ok[b]) {
      const g = { ...B().gagal }; delete g[b];
      B().ubah({ ok: { ...B().ok, [b]: true }, gagal: g }); gayaBasis(); if (googleBasis(b)) ambilHakCipta();
    }
  };
  const err = e => { if (e.sourceId === 'basis' && B().aktif === b && !B().ok[b] && ++gagal >= 3) gagalBasis(b, { jenis: 'blokir' }); };
  pantau = [ok, err]; map.on('sourcedata', ok); map.on('error', err);
  pantauBasis.tm = setTimeout(() => { if (B().aktif === b && nBasis === n && !B().ok[b]) gagalBasis(b, { jenis: 'blokir' }); }, 8000);
}
function gagalBasis(b, e) {
  const jenis = (e && e.jenis) || 'blokir', nama = namaBasis(b), pesan = (e && e.pesan) || '';
  B().ubah({ gagal: { ...B().gagal, [b]: jenis }, aktif: 'vektor' });
  if (map.getLayer('basis')) map.removeLayer('basis'); if (map.getSource('basis')) map.removeSource('basis');
  clearTimeout(pantauBasis.tm); gayaBasis();
  S().aturInfo({
    txt: () => (jenis === 'kunci'
      ? L(`Google menolak API key (${pesan}). Pastikan Map Tiles API aktif di proyek Google Cloud dan kunci mengizinkan domain ini. Peta memakai data vektor AtrackFit.`, `Google rejected the API key (${pesan}). Make sure the Map Tiles API is enabled in your Google Cloud project and the key allows this domain. The map uses AtrackFit vector data.`)
      : L(`${nama} tidak bisa dimuat di tampilan ini${DIBINGKAI ? ' (pratinjau Claude memblokir gambar dan permintaan ke server luar)' : ''}, jadi peta memakai data vektor AtrackFit. ${nama} tampil saat aplikasi dibuka dari localhost atau hosting sendiri.`, `${nama} could not load in this view${DIBINGKAI ? ' (the Claude preview blocks images and requests to outside servers)' : ''}, so the map uses AtrackFit vector data. ${nama} shows when the app runs from localhost or your own hosting.`)),
    sampai: Date.now() + 14000,
  });
  setTimeout(() => { const i = S().info; if (i && Date.now() >= i.sampai) S().aturInfo(null); }, 14100);
}
export function gayaBasis() {
  if (!siap) return;
  const st = B(), s = S(), ras = st.aktif !== 'vektor' && st.ok[st.aktif], set = (id, v) => { if (map.getLayer(id)) map.setLayoutProperty(id, 'visibility', v ? 'visible' : 'none'); };
  for (const id of ['kec-fill', 'sungai', 'desa-line', 'lbl-desa', 'lbl-gang', 'lbl-jalan', 'lbl-jalan-besar', 'nomor', 'osm-lahan', 'osm-air', 'osm-bgn', 'osm-jalan', 'osm-jalan-tepi', 'osm-jalan-lbl', 'osm-air-lbl', 'osm-ikon', 'lbl-dusun']) set(id, !ras);
  set('jalan', s.ispuJalan);
  map.setPaintProperty('jalan', 'line-width', ras ? WJ.ras : WJ.vek);
  map.setPaintProperty('jalan', 'line-opacity', s.tab === 'riwayat' ? 0.3 : ras ? 0.75 : 1);
  if (map.getLayer('basis')) map.setPaintProperty('basis', 'raster-brightness-max', gelap() ? 0.82 : 1);
  if (st.luar !== !!ras) st.ubah({ luar: !!ras });
}
async function ambilHakCipta() {   // teks hak cipta Google untuk area yang terlihat (wajib ditampilkan)
  const st = B();
  if (!siap || !googleBasis(st.aktif) || !st.ok[st.aktif] || !st.gsesi) return;
  try { const t = await hakCiptaGoogle(st.gsesi, st.gkey, map); if (t) B().ubah({ gcr: t }); } catch (e) { /* abaikan */ }
}
