// Komponen antarmuka dasar (gaya TailwindCSS) dan potongan kecil bersama.
import { G } from '../lib/data';
import { fmtN } from '../lib/format';
import { gmRute } from '../lib/google';
import { L } from '../lib/i18n';
import { catIdx, catName, colorOf, ispu } from '../lib/ispu';
import { tagJalan } from '../lib/jalan';
import { ikonURL } from '../lib/tempat';
import { twMerge } from 'tailwind-merge';
import { IkonGm } from './Ikon';

// gabung kelas; kelas yang datang belakangan menang bila mengatur properti yang sama (mis. mt-3 lalu mt-2)
export const cx = (...a) => twMerge(a.filter(Boolean).join(' '));

// ---------- tipografi dan wadah
export const Judul = ({ className, ...p }) => <h2 className={cx('mb-2 mt-6 font-angka text-xl font-bold leading-tight first:mt-0 md:text-[22px]', className)} {...p} />;
export const Kartu = ({ className, ...p }) => <div className={cx('mt-2.5 rounded-2xl bg-panel px-3.5 py-3 text-[15px] leading-snug', className)} {...p} />;
export const Redup = ({ className, as: T = 'p', ...p }) => <T className={cx('text-sm text-redup', className)} {...p} />;
export const Catatan = ({ className, ...p }) => <p className={cx('mt-4 text-xs leading-relaxed text-redup', className)} {...p} />;
export const Label = ({ className, ...p }) => <label className={cx('mb-1 mt-3.5 block text-[13px] text-redup', className)} {...p} />;
export const kelasMasukan = 'min-h-11 w-full rounded-[10px] border border-garis bg-dasar px-2.5 text-base text-tinta placeholder:text-redup/70';
// dua kolom di tablet tegak (md) bila panel lebar; satu kolom di panel samping (lebar) dan ponsel
export const DuaKolom = ({ className, ...p }) => <div className={cx('sempit:md:grid sempit:md:grid-cols-2 sempit:md:gap-x-6', className)} {...p} />;

// ---------- tombol
export const Tombol = ({ go, className, ...p }) => (
  <button className={cx('mt-4 min-h-12 w-full rounded-2xl px-4 font-angka text-lg font-bold transition hover:brightness-110 active:scale-[.99]',
    go ? 'bg-rute text-white' : 'bg-teal text-teal-isi', className)} {...p} />
);
export const TombolHantu = ({ lebar, className, ...p }) => (
  <button className={cx('inline-flex min-h-11 items-center justify-center gap-1.5 rounded-xl border border-garis bg-dasar px-3 text-sm font-semibold transition-colors hover:border-teal disabled:opacity-60',
    lebar && 'mt-2 w-full', className)} {...p} />
);
export const TautanTeks = ({ className, ...p }) => <button className={cx('py-1.5 text-sm font-semibold text-teal underline underline-offset-[3px]', className)} {...p} />;
export const Kendali = ({ className, ...p }) => <div className={cx('mt-2.5 flex flex-wrap gap-1.5', className)} {...p} />;
export const Segmen = ({ label, className, ...p }) => <div role="group" aria-label={label} className={cx('grid auto-cols-fr grid-flow-col gap-1 rounded-xl bg-panel p-1', className)} {...p} />;
export const SegTombol = ({ aktif, className, ...p }) => (
  <button aria-pressed={!!aktif} className={cx('flex min-h-10 items-center justify-center gap-1.5 rounded-[9px] px-1 text-sm font-semibold text-redup transition-colors aria-pressed:bg-dasar aria-pressed:text-teal aria-pressed:shadow-sm', className)} {...p} />
);
export const Chip = ({ className, ...p }) => <span className={cx('inline-flex items-center gap-1.5 whitespace-nowrap rounded-full bg-panel px-2.5 py-1 text-[13px] text-redup', className)} {...p} />;

// ---------- angka
export const Metrik = ({ className, ...p }) => <div className={cx('grid grid-cols-3 gap-2', className)} {...p} />;
export function Sel({ label, nilai, besar, warna, catatan, id }) {
  return (
    <div id={id} className={cx('rounded-xl bg-panel px-2.5 py-2', besar && 'col-span-3 flex flex-wrap items-baseline justify-between gap-x-2')}>
      <span className="block text-xs text-redup">{label}</span>
      <strong className={cx('whitespace-nowrap font-angka font-bold leading-tight', besar ? 'text-[44px]' : 'text-2xl')} style={warna ? { color: warna } : undefined}>{nilai}</strong>
      {catatan && <span className="-mt-0.5 basis-full text-right text-[12.5px] font-medium text-redup">{catatan}</span>}
    </div>
  );
}

// ---------- isian
export function Sakelar({ label, sub, checked, onChange }) {
  return (
    <label className="flex items-center justify-between gap-2.5 border-b border-garis py-2.5 text-[15px]">
      <span>{label}{sub && <><br /><span className="text-sm text-redup">{sub}</span></>}</span>
      <input type="checkbox" className="size-[22px] shrink-0" checked={checked} onChange={e => onChange(e.target.checked)} />
    </label>
  );
}
export function Lipat({ judul, open, onToggle, children, className }) {
  return (
    <details className={cx('group mt-3 rounded-xl border border-garis bg-dasar px-3', className)} open={open} onToggle={onToggle}>
      <summary className="flex min-h-11 cursor-pointer items-center gap-2 py-2 text-sm font-semibold">
        <svg viewBox="0 0 24 24" aria-hidden="true" className="size-4 shrink-0 fill-none stroke-current stroke-2 transition-transform group-open:rotate-90"><path d="M9 6l6 6-6 6" /></svg>{judul}
      </summary>
      {children}
    </details>
  );
}

// ---------- ISPU
export const Badge = ({ v, pendek }) => (
  <span className="inline-block whitespace-nowrap rounded-full px-2 text-xs font-semibold leading-5 text-white" style={{ background: colorOf(v), ...(catIdx(v) === 2 ? { color: '#222' } : {}) }}>{v}{pendek ? '' : ' ' + catName(catIdx(v))}</span>
);
export function BadgePM({ pm }) {
  const v = ispu('pm25', pm);
  return <span className="inline-block whitespace-nowrap rounded-full px-2 text-xs font-semibold leading-5 text-white" style={{ background: colorOf(v), ...(catIdx(v) === 2 ? { color: '#222' } : {}) }} title={`ISPU ${v}, ${catName(catIdx(v)).toLowerCase()}`}>PM2.5 {fmtN(pm, 0)}</span>;
}
export const Titik = ({ warna, className }) => <span className={cx('size-3 shrink-0 rounded-full', className)} style={{ background: warna }} />;
export function Baris({ warna, children, kanan }) {
  return <div className="grid grid-cols-[12px_1fr_auto] items-center gap-2.5 text-sm"><Titik warna={warna} /><span>{children}</span>{kanan}</div>;
}

// ---------- tautan Google Maps, nama jalan, tempat patokan
export const GmLink = ({ href, children, className }) => (
  <a className={cx('inline-flex min-h-9 items-center gap-1.5 text-sm font-semibold text-teal underline underline-offset-[3px]', className)} href={href} target="_blank" rel="noopener noreferrer"><IkonGm />{children}</a>
);
export const GmRute = ({ r, i, sport }) => (
  <div className="mt-1.5 flex flex-wrap items-center gap-x-3">
    <GmLink href={gmRute(r, sport)}>{i ? L(`Buka rute ${i} di Google Maps`, `Open route ${i} in Google Maps`) : L('Buka rute ini di Google Maps', 'Open this route in Google Maps')}</GmLink>
    <span className="basis-full text-[12.5px] text-redup">{L('Google Maps menyusun jalurnya sendiri lewat start, tiga titik rute ini, dan finish; warna ISPU tidak ikut.', 'Google Maps plans its own path through the start, three points of this route, and the finish; ISPU colours are not included.')}</span>
  </div>
);
export function TagJalan({ J }) {
  const t = J ? tagJalan(J) : [];
  return t.length ? <span className="my-1 flex flex-wrap gap-1">{t.map(([i, x], k) => <span key={k} className="rounded-md border border-garis bg-panel px-1.5 text-xs leading-[18px] text-tinta">{i && <i className="mr-1 not-italic text-redup">{i}</i>}{x}</span>)}</span> : null;
}
export const TempatPatokan = ({ a }) => (a.tempat
  ? <span className="inline-flex items-center gap-1.5 font-semibold"><img className="size-4" src={ikonURL(a.tempat.k)} alt="" />{a.bernama ? '' : L('Dekat ', 'Near ')}{a.tempat.nama}</span> : null);
export const Alamat = ({ judul, a, children }) => (
  <div className="mt-1.5 flex flex-col text-sm"><span className="text-[13px] text-redup">{judul}</span>{children}<TempatPatokan a={a} /><b className="font-semibold">{a.label}</b><TagJalan J={a.J} /><span className="text-[13px] text-redup">{a.desa}</span></div>
);
export const namaLokasi = (s, n, alamat) => {
  if (s.gps && s.gpsStatus === 'ok' && n === s.gps.n && s.startSrc === 'gps') return `${L('Lokasi saya', 'My location')}: ${alamat(n, s.namaTitik).label}`;
  const ti = s.namaTitik.get(n); if (ti !== undefined && G.TP) return `${G.TP.list[ti].nama}, ${G.TP.list[ti].desa}`;
  const t = G.D.titik.find(x => x.node === n); if (t) return t.nama;
  const a = alamat(n, s.namaTitik); return `${a.label}, ${a.desa}`;
};
