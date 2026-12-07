// API backend (FastAPI di balik nginx, /api). Tidak wajib: tanpa backend (mis. pratinjau statis) aplikasi tetap
// berjalan dari berkas /data dan menyimpan sesi di peramban.
const ambil = (p, o = {}) => {
  const c = new AbortController(), tm = setTimeout(() => c.abort(), o.timeout || 4000);
  return fetch('api/' + p, { ...o, signal: c.signal, headers: { 'Content-Type': 'application/json', ...(o.headers || {}) } })
    .then(r => { clearTimeout(tm); if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); });
};
export const statusApi = () => ambil('status').catch(() => null);
export const sesiApi = () => ambil('sesi').then(j => (Array.isArray(j.sesi) ? j.sesi : [])).catch(() => []);
export const kirimSesi = h => ambil('sesi', { method: 'POST', body: JSON.stringify(h, (k, v) => (k === '_r' || k === 'd' ? undefined : v)) }).catch(() => null);
export const hapusSesiDemo = () => ambil('sesi', { method: 'DELETE' }).catch(() => null);
