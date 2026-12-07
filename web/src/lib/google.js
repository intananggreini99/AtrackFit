// Tautan Google Maps (Maps URLs) dan sesi ubin Google Map Tiles API. Isi Google hanya ditampilkan, tidak disalin.
import { G, toLL } from './data';
import { bahasa } from './i18n';

const llStr = n => { const [lon, lat] = toLL(G.NX[n], G.NY[n]); return `${lat.toFixed(6)},${lon.toFixed(6)}`; };
export const gmCari = q => 'https://www.google.com/maps/search/?api=1&query=' + encodeURIComponent(q);
export const gmTitik = n => gmCari(llStr(n));
export function gmRute(r, sport) {   // start, 3 titik di sepanjang rute (batas Google Maps di peramban ponsel), finish
  const nodes = r.nodes, segs = r.segs, len = G.graf.seg.len, tot = segs.reduce((q, s) => q + len[s], 0), wp = [];
  let acc = 0, k = 0; const f = [0.25, 0.5, 0.75];
  for (let i = 0; i < segs.length && k < f.length; i++) { acc += len[segs[i]]; while (k < f.length && acc >= f[k] * tot) { wp.push(llStr(nodes[i + 1])); k++; } }
  const tm = sport === 'bersepeda' ? 'bicycling' : 'walking';
  return `https://www.google.com/maps/dir/?api=1&origin=${encodeURIComponent(llStr(nodes[0]))}&destination=${encodeURIComponent(llStr(nodes[nodes.length - 1]))}&waypoints=${wp.map(encodeURIComponent).join('%7C')}&travelmode=${tm}`;
}

export async function sesiGoogle(b, kunciApi) {
  const bhs = bahasa() === 'en' ? 'en-GB' : 'id-ID', kunci = 'atrackfit-gsesi-' + b, sidik = kunciApi.slice(-6) + '|' + bhs;
  try { const c = JSON.parse(localStorage.getItem(kunci) || 'null'); if (c && c.sidik === sidik && c.expiry * 1000 > Date.now() + 36e5) return c; } catch (e) { /* abaikan */ }
  const body = b === 'gsat' ? { mapType: 'satellite', language: bhs, region: 'ID', layerTypes: ['layerRoadmap'], overlay: false, scale: 'scaleFactor2x', highDpi: true }
    : { mapType: 'roadmap', language: bhs, region: 'ID', scale: 'scaleFactor2x', highDpi: true };
  let r;
  try { r = await fetch('https://tile.googleapis.com/v1/createSession?key=' + encodeURIComponent(kunciApi), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }); } catch (e) { throw { jenis: 'blokir' }; }
  const j = await r.json().catch(() => ({}));
  if (!r.ok || !j.session) throw { jenis: 'kunci', pesan: (j.error && j.error.message) || ('HTTP ' + r.status) };
  const c = { session: j.session, expiry: +j.expiry || Math.round(Date.now() / 1000 + 86400), sidik };
  try { localStorage.setItem(kunci, JSON.stringify(c)); } catch (e) { /* abaikan */ }
  return c;
}
export async function hakCiptaGoogle(sesi, kunciApi, peta) {
  const bd = peta.getBounds(), q = `session=${encodeURIComponent(sesi.session)}&key=${encodeURIComponent(kunciApi)}&zoom=${Math.round(peta.getZoom())}&north=${bd.getNorth().toFixed(5)}&south=${bd.getSouth().toFixed(5)}&east=${bd.getEast().toFixed(5)}&west=${bd.getWest().toFixed(5)}`;
  const j = await (await fetch('https://tile.googleapis.com/tile/v1/viewport?' + q)).json();
  return typeof j.copyright === 'string' ? j.copyright : '';
}

// "-7.8166, 112.0118", "-7,8166 112,0118", atau tautan Google Maps (@lat,lon atau ?q=lat,lon)
export function bacaKoordinat(s) {
  s = String(s || '').trim();
  const u = s.match(/@(-?\d+\.\d+),\s*(-?\d+\.\d+)/) || s.match(/[?&](?:q|query|ll|center)=(-?\d+\.\d+)(?:,|%2C)\s*(-?\d+\.\d+)/i);
  let a, b;
  if (u) { a = +u[1]; b = +u[2]; } else {
    const t = s.includes('.') ? s : s.replace(/(\d),(\d)/g, '$1.$2'), nums = [...t.matchAll(/-?\d+(?:\.\d+)?/g)].map(m => +m[0]);
    if (nums.length < 2) return null; [a, b] = nums;
  }
  let lat = a, lon = b; if (Math.abs(a) > 90 && Math.abs(b) <= 90) { lat = b; lon = a; }
  return Math.abs(lat) <= 90 && Math.abs(lon) <= 180 ? { lat, lon } : null;
}
