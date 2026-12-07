// Kerangka aplikasi responsif.
//   sempit (ponsel, tablet tegak): kepala, peta di atas, panel di bawah, navigasi bawah
//   lebar (>= 1024 px, atau >= 640 px mendatar: iPad mendatar, laptop, desktop): rail navigasi, panel samping, peta penuh
import { useEffect, useRef, useState } from 'react';
import { G, ambilJSON, gridAt, pasangGraf, pasangUdara, toLL } from './lib/data';
import { fmtN, hhmm } from './lib/format';
import { L, bahasa } from './lib/i18n';
import { posXY } from './lib/lacak';
import { muatRiwayat } from './lib/riwayat';
import { muatTempat } from './lib/tempat';
import { sesiApi, statusApi } from './lib/api';
import { useApp } from './store';
import { ikutiSaatLacak } from './peta/peta';
import { IkonAngin, IkonInfo, IkonJam, NAV } from './komponen/Ikon';
import { Chip, cx } from './komponen/Ui';
import PetaKotak from './komponen/PetaKotak';
import Tentang from './komponen/Tentang';
import Udara from './tab/Udara';
import Rute from './tab/Rute';
import Aktivitas from './tab/Aktivitas';
import Riwayat from './tab/Riwayat';
import Profil from './tab/Profil';

const menitSekarang = () => { const d = new Date(); return d.getHours() * 60 + d.getMinutes(); };
const tanggalLokal = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
const jamAwal = m => (m.langsung && m.tanggal === tanggalLokal() ? menitSekarang() : (m.t_awal ?? 990));

async function muatSemua() {
  const S = useApp.getState();
  const [graf, udara] = await Promise.all([ambilJSON('graf.json'), ambilJSON('udara.json', true)]);
  await pasangGraf(graf);
  await pasangUdara(udara);
  S.dataSiap(jamAwal(udara.meta));
  S.deteksiLokasi(false);
  ambilJSON('tempat.json').then(t => { muatTempat(t); S.tempatSiap(); }).catch(() => {});
  const api = await statusApi();
  S.aturApi(api);
  const [r, sesi] = await Promise.all([ambilJSON('riwayat.json', true).catch(() => ({ meta: {}, sesi: [] })), api ? sesiApi() : []]);
  muatRiwayat(r, sesi);
  S.riwayatSiap();
}

// data udara diperbarui pipeline Airflow tiap jam: periksa ulang tiap 5 menit
async function periksaUdara() {
  try {
    const u = await ambilJSON('udara.json', true);
    if (u.meta.dibuat !== G.D.meta.dibuat || u.meta.tanggal !== G.D.meta.tanggal) { await pasangUdara(u); useApp.getState().udaraBaru(); }
  } catch (e) { /* server sementara tidak tersedia: coba lagi nanti */ }
  useApp.getState().aturApi(await statusApi());
}

const TAB = { udara: Udara, rute: Rute, aktivitas: Aktivitas, riwayat: Riwayat, profil: Profil };
const NAMA_TAB = { udara: ['Udara', 'Air'], rute: ['Rute', 'Route'], aktivitas: ['Aktivitas', 'Activity'], riwayat: ['Riwayat', 'History'], profil: ['Profil', 'Profile'] };

const Merek = ({ className }) => <div className={cx('font-angka text-[22px] font-bold leading-none tracking-tight', className)}>Atrack<span className="text-rute">Fit</span></div>;

function Jam() {
  const t = useApp(s => s.t);
  return <Chip title={L('Jam data yang ditampilkan', 'Time of the data shown')}><IkonJam />{hhmm(t)}</Chip>;
}

function Cuaca({ className }) {
  const s = useApp(), h = Math.min(23, Math.floor(s.t / 60));
  if (!s.siap) return null;
  const [x, y] = s.T ? posXY(s.T) : [G.NX[s.loc], G.NY[s.loc]], g = gridAt(x, y);
  if (g.suhu[h] == null) return null;
  const teks = `${fmtN(g.suhu[h], 0)}°C, RH ${Math.round(g.rh[h])}%, ${L('angin', 'wind')} ${fmtN(g.angin[h] ?? 0, 0)} ${L('km/j', 'km/h')}`;
  const judul = L(`${teks}. Cuaca dari API IQAir, ${g.nama}`, `${teks}. Weather from the IQAir API, ${g.nama}`);
  return <Chip className={className} title={judul} aria-label={judul}>{fmtN(g.suhu[h], 0)}°C, RH {Math.round(g.rh[h])}%, <IkonAngin />{fmtN(g.angin[h] ?? 0, 0)} {L('km/j', 'km/h')}</Chip>;
}

function PilihBahasa({ tegak }) {
  const setLang = useApp(s => s.setLang); useApp(s => s.lang);
  return (
    <div role="group" aria-label={L('Bahasa', 'Language')} className={cx('flex shrink-0 rounded-full border border-garis p-0.5', tegak && 'flex-col')}>
      {['id', 'en'].map(l => (
        <button key={l} lang={l} onClick={() => setLang(l)} aria-pressed={bahasa() === l} title={l === 'id' ? 'Bahasa Indonesia' : 'English'}
          className="min-h-7 rounded-full px-2.5 font-angka text-[13px] font-semibold text-redup aria-pressed:bg-teal aria-pressed:text-teal-isi">{l.toUpperCase()}</button>))}
    </div>
  );
}

function Rail({ bukaTentang }) {
  const tab = useApp(s => s.tab), setTab = useApp(s => s.setTab);
  return (
    <nav aria-label={L('Menu utama', 'Main menu')} className="scroll-tipis hidden w-[calc(76px+env(safe-area-inset-left))] shrink-0 flex-col items-center gap-1 overflow-y-auto border-r border-garis bg-dasar pb-[max(0.75rem,env(safe-area-inset-bottom))] pl-[env(safe-area-inset-left)] pt-[max(0.75rem,env(safe-area-inset-top))] lebar:flex xl:w-[calc(84px+env(safe-area-inset-left))] pendek:gap-0 pendek:py-1.5">
      <div className="mb-3 grid size-11 shrink-0 place-items-center rounded-2xl bg-teal pendek:hidden font-angka text-lg font-bold text-teal-isi" aria-hidden="true"><span>A<span className="text-rute">F</span></span></div>
      {Object.keys(NAMA_TAB).map(k => (
        <button key={k} data-tab={k} onClick={() => setTab(k)} aria-current={tab === k ? 'page' : undefined}
          className="flex w-[64px] shrink-0 flex-col items-center gap-0.5 rounded-xl py-2 text-[11.5px] pendek:py-1 text-redup transition-colors hover:bg-panel aria-[current=page]:bg-teal/10 aria-[current=page]:font-semibold aria-[current=page]:text-teal xl:w-[72px] xl:text-xs">
          {NAV[k]}<span>{L(...NAMA_TAB[k])}</span>
        </button>))}
      <span className="flex-1" />
      <PilihBahasa tegak />
      <button onClick={bukaTentang} className="mt-2 grid size-10 shrink-0 place-items-center pendek:hidden rounded-xl text-redup hover:bg-panel" aria-label={L('Tentang AtrackFit', 'About AtrackFit')} title={L('Tentang AtrackFit', 'About AtrackFit')}><IkonInfo className="size-5" /></button>
    </nav>
  );
}

function NavBawah() {
  const tab = useApp(s => s.tab), setTab = useApp(s => s.setTab);
  return (
    <nav aria-label={L('Menu utama', 'Main menu')} className="grid shrink-0 grid-cols-5 border-t border-garis bg-dasar pb-aman lebar:hidden">
      {Object.keys(NAMA_TAB).map(k => (
        <button key={k} data-tab={k} onClick={() => setTab(k)} aria-current={tab === k ? 'page' : undefined}
          className="flex min-h-[54px] flex-col items-center justify-center gap-0.5 pt-1.5 text-xs text-redup aria-[current=page]:font-semibold aria-[current=page]:text-teal md:text-[13px]">
          {NAV[k]}<span>{L(...NAMA_TAB[k])}</span>
        </button>))}
    </nav>
  );
}

export default function App() {
  const siap = useApp(s => s.siap), galat = useApp(s => s.galat), tab = useApp(s => s.tab);
  useApp(s => s.lang);
  const panel = useRef(null);
  const [tentang, setTentang] = useState(false);
  useEffect(() => {
    muatSemua().catch(e => useApp.getState().galatData(e.message));
    const iv = setInterval(periksaUdara, 5 * 60 * 1000);
    const jam = setInterval(() => { if (G.D?.meta.langsung && G.D.meta.tanggal === tanggalLokal()) useApp.getState().jamOtomatis(menitSekarang()); }, 60 * 1000);
    let lalu = performance.now(), id = 0;
    const loop = now => {
      const dt = Math.min(0.2, (now - lalu) / 1000); lalu = now;
      const s = useApp.getState();
      if (s.T && !s.T.done && !s.T.paused) { s.lanjut(dt); const T = useApp.getState().T; if (useApp.getState().follow && T) { const [x, y] = posXY(T); ikutiSaatLacak(toLL(x, y)); } }
      id = requestAnimationFrame(loop);
    };
    id = requestAnimationFrame(loop);
    return () => { clearInterval(iv); clearInterval(jam); cancelAnimationFrame(id); };
  }, []);
  useEffect(() => { if (panel.current) panel.current.scrollTop = 0; }, [tab]);
  const Isi = TAB[tab];
  return (
    <div className="flex h-dvh flex-col overflow-hidden bg-latar text-tinta lebar:flex-row">
      <Rail bukaTentang={() => setTentang(true)} />
      <header className="flex shrink-0 items-center gap-2 border-b border-garis bg-dasar px-4 pb-2 pt-[max(0.625rem,env(safe-area-inset-top))] lebar:hidden">
        <Merek className="mr-auto" />
        <Jam /><Cuaca className="hidden min-[420px]:inline-flex" />
        <PilihBahasa />
        <button id="tentang-kepala" onClick={() => setTentang(true)} className="grid size-9 shrink-0 place-items-center rounded-full text-redup hover:bg-panel" aria-label={L('Tentang AtrackFit', 'About AtrackFit')}><IkonInfo className="size-5" /></button>
      </header>
      <div className="flex min-h-0 flex-1 flex-col lebar:flex-row-reverse">
        <div className={cx('relative shrink-0 border-b border-garis bg-peta sempit:h-[42svh] sempit:md:h-[48svh] lebar:min-w-0 lebar:flex-1 lebar:border-b-0', tab === 'profil' && 'sempit:hidden')}>
          {siap && <PetaKotak />}
        </div>
        <section id="panel" ref={panel} aria-live="polite"
          className="scroll-tipis min-h-0 flex-1 overflow-y-auto bg-dasar lebar:w-[clamp(330px,calc(28vw_+_90px),500px)] lebar:flex-none lebar:border-r lebar:border-garis">
          <div className="sticky top-0 z-10 hidden items-center gap-2 border-b border-garis bg-dasar/95 px-5 py-3 backdrop-blur lebar:flex">
            <Merek className="mr-auto" /><Jam /><Cuaca className="hidden xl:inline-flex" />
          </div>
          <div className="mx-auto max-w-3xl px-4 pb-8 pt-4 md:px-6 lebar:px-5">
            {galat ? <><h2 className="font-angka text-xl font-bold">{L('Data tidak termuat', 'Data did not load')}</h2><p className="mt-2 text-sm text-redup">{galat}</p><p className="mt-2 text-sm text-redup">{L('Jalankan DAG atrackfit_muat_awal di Airflow agar berkas data/graf.json dan data/udara.json tersedia.', 'Run the atrackfit_muat_awal DAG in Airflow so data/graf.json and data/udara.json exist.')}</p></>
              : siap ? <Isi bukaTentang={() => setTentang(true)} /> : <><h2 className="font-angka text-xl font-bold">{L('Memuat peta Kediri', 'Loading the Kediri map')}</h2><p className="mt-2 text-sm text-redup">{L('Menyiapkan 63 ribu ruas jalan dan 43 sensor.', 'Preparing 63 thousand road segments and 43 sensors.')}</p></>}
          </div>
        </section>
      </div>
      <NavBawah />
      {tentang && <Tentang tutup={() => setTentang(false)} />}
      {siap && <datalist id="titik-list">{G.D.titik.map(t => <option key={'t' + t.node + t.nama} value={t.nama} />)}{G.TP && G.TP.list.map(p => <option key={'p' + p.i} value={`${p.nama}, ${p.desa}`} />)}</datalist>}
    </div>
  );
}
