// Kotak peta: MapLibre + tombol, legenda ISPU, sumber data, kartu tempat/peringatan, dan lembar peta dasar.
import { useEffect, useRef, useState } from 'react';
import { G } from '../lib/data';
import { gmCari } from '../lib/google';
import { L, val } from '../lib/i18n';
import { ikonURL, katName, KAT } from '../lib/tempat';
import { useApp } from '../store';
import { BASES, DIBINGKAI, googleBasis, namaBasis, useBasis } from '../peta/basis';
import { buatPeta, catJalan, gambar, gayaBasis, ikutiPosisi, isiTempat, seluruhKediri, sensorUlang, setBase, zoomKeluar, zoomMasuk, bersihkanPenanda } from '../peta/peta';
import { IkonTutup, PETA_IKON } from './Ikon';
import { GmLink, Sakelar, TautanTeks, TombolHantu, cx, kelasMasukan } from './Ui';

function MapView() {
  const ref = useRef(null);
  useEffect(() => {
    const hapus = buatPeta(ref.current);
    let jadwal = 0;
    const gambarNanti = () => { if (!jadwal) jadwal = requestAnimationFrame(() => { jadwal = 0; gambar(); }); };
    const lepas = useApp.subscribe((s, p) => {
      if (s.fieldVer !== p.fieldVer || s.dataVer !== p.dataVer) catJalan();
      if (s.dataVer !== p.dataVer) { isiTempat(); sensorUlang(); }
      if (s.lang !== p.lang) bersihkanPenanda();
      if (s.ispuJalan !== p.ispuJalan || s.tab !== p.tab) gayaBasis();
      if (s.lang !== p.lang && googleBasis(useBasis.getState().aktif)) setBase(useBasis.getState().aktif, { otomatis: true });
      gambarNanti();
    });
    return () => { lepas(); cancelAnimationFrame(jadwal); hapus(); };
  }, []);
  // gaya posisi inline: CSS MapLibre (.maplibregl-map{position:relative}) tidak berlapis, jadi mengalahkan kelas Tailwind
  return <div id="map" ref={ref} style={{ position: 'absolute', inset: 0 }} aria-label={L('Peta ISPU per ruas jalan Kota dan Kabupaten Kediri', 'Map of air quality (ISPU) per road in Kediri City and Regency')} />;
}

function Atribusi() {
  useApp(s => s.dataVer); useApp(s => s.lang);
  const aktif = useBasis(s => s.aktif), TP = G.TP, n = TP ? TP.list.length : 0, ada = TP ? [...new Set(TP.list.map(p => p.k))] : [];
  const lg = ada.sort((a, b) => (KAT[a][2] - KAT[b][2]) || a.localeCompare(b));
  const meta = G.D?.meta || {};
  return (
    <>
      <b className="text-tinta">{L('Detail peta', 'Map details')}</b>: {L('nama jalan, nomor jalan, dan gang dari RBI Kota Kediri dan © kontributor OpenStreetMap; nama desa dan kelurahan.', 'street names, numbers, and alleys from RBI Kota Kediri and © OpenStreetMap contributors; village names.')}
      {n > 0 && <><div className="my-1 grid grid-cols-2 gap-x-2.5 gap-y-[3px] sm:grid-cols-3">{lg.map(k => <span key={k} className="flex items-center gap-1.5 text-tinta"><img className="size-[15px] shrink-0" src={ikonURL(k)} alt="" />{katName(k)}</span>)}</div>
        {L(`${n} tempat dari ${TP.meta.sumber.length} sumber terbuka`, `${n} places from ${TP.meta.sumber.length} open sources`)}: {TP.meta.sumber.join('; ')}.<br /></>}
      {' '}{L('Jalan Kabupaten, bangunan, guna lahan, sungai, tempat, dan nama dusun: © kontributor OpenStreetMap (ODbL), ekstrak PBF BBBike 6 Desember 2026. Jalan Kota: RBI Kota Kediri.', 'Regency roads, buildings, land use, rivers, places, and hamlet names: © OpenStreetMap contributors (ODbL), BBBike PBF extract of 6 December 2026. City roads: RBI Kota Kediri.')}
      {' '}{L('Batas resmi 390 desa/kelurahan dan 29 kecamatan: idn-area-boundary dengan kode Kemendagri. Peta: MapLibre GL JS.', 'Official boundaries of 390 villages and 29 districts: idn-area-boundary with Kemendagri codes. Map: MapLibre GL JS.')}
      {' '}{meta.mode === 'asli' ? L('Polusi: estimasi dari sensor dan API asli (pipeline Airflow).', 'Pollution: estimated from real sensors and APIs (Airflow pipeline).') : L('Polusi: data simulasi berformat sensor, diestimasi pipeline Airflow.', 'Pollution: simulated sensor-format data, estimated by the Airflow pipeline.')}
      <br />{L('Peta dasar sekarang', 'Current base map')}: <b className="text-tinta">{namaBasis(aktif)}</b>{aktif === 'osm' ? L(' (© kontributor OpenStreetMap, ODbL)', ' (© OpenStreetMap contributors, ODbL)') : googleBasis(aktif) ? ' (Google Maps, Map Tiles API)' : ''}.
    </>
  );
}

function LembarBasis({ tutup }) {
  const st = useBasis(), ispuJalan = useApp(s => s.ispuJalan), aturIspuJalan = useApp(s => s.aturIspuJalan);
  const [kunci, setKunci] = useState('');
  const desk = {
    vektor: L('Data AtrackFit dari OpenStreetMap (ekstrak PBF): semua jalan dan gang, bangunan, sawah, kebun, sungai, dusun, dan tempat. Selalu tersedia, juga di pratinjau Claude.', 'AtrackFit data from OpenStreetMap (PBF extract): every road and alley, buildings, fields, orchards, rivers, hamlets, and places. Always available, also in the Claude preview.'),
    osm: L('Semua jalan dan gang beserta namanya, bangunan, toko, sekolah, dan nomor rumah dari OpenStreetMap. Tanpa kunci.', 'Every street and alley with its name, buildings, shops, schools, and house numbers from OpenStreetMap. No key needed.'),
    google: L('Nama jalan, gang, sekolah, toko, dan tempat dari Google. Perlu API key dengan Map Tiles API.', 'Street, alley, school, shop, and place names from Google. Needs an API key with the Map Tiles API.'),
    gsat: L('Citra satelit Google dengan nama jalan dan tempat. Memakai API key yang sama.', 'Google satellite imagery with street and place names. Uses the same API key.'),
  };
  const status = b => (st.gagal[b] === 'blokir' ? <em className="not-italic font-semibold text-sts">{L(' Tidak bisa dimuat di tampilan ini.', ' Cannot load in this view.')}</em>
    : st.gagal[b] === 'kunci' ? <em className="not-italic font-semibold text-sts">{L(' API key ditolak.', ' API key rejected.')}</em>
      : (st.aktif === b && b !== 'vektor' && !st.ok[b] ? <b className="text-teal"> {L('Memuat…', 'Loading…')}</b> : null));
  const simpan = () => {
    const v = kunci.trim();
    if (!/^[A-Za-z0-9_-]{20,}$/.test(v)) return st.ubah({ err: L('Format API key tidak dikenali. Kunci Google biasanya diawali AIza.', 'API key format not recognised. Google keys usually start with AIza.') });
    try { localStorage.setItem('atrackfit-gkey', v); } catch (e) { /* abaikan */ }
    const g = { ...st.gagal }; delete g.google; delete g.gsat; st.ubah({ gkey: v, gagal: g }); setKunci(''); setBase('google');
  };
  const hapus = () => {
    try { ['atrackfit-gkey', 'atrackfit-gsesi-google', 'atrackfit-gsesi-gsat'].forEach(k => localStorage.removeItem(k)); } catch (e) { /* abaikan */ }
    const g = { ...st.gagal }; delete g.google; delete g.gsat; st.ubah({ gkey: '', gagal: g }); if (googleBasis(st.aktif)) setBase('osm');
  };
  return (
    <div className="scroll-tipis absolute right-[54px] top-2.5 z-[4] max-h-[calc(100%-20px)] w-[min(330px,calc(100%-66px))] overflow-auto rounded-2xl bg-dasar px-3 pb-3 pt-2 text-[13.5px] leading-snug text-tinta shadow-2xl"
      role="dialog" aria-label={L('Peta dasar', 'Base map')} onKeyDown={e => e.key === 'Escape' && tutup()}>
      <h3 className="mb-0.5 flex items-center justify-between font-angka text-[17px] font-bold">{L('Peta dasar', 'Base map')}
        <button onClick={tutup} className="grid size-9 place-items-center rounded-full text-redup hover:bg-panel" aria-label={L('Tutup', 'Close')}><IkonTutup /></button></h3>
      {BASES.map(b => (
        <label key={b} className="grid cursor-pointer grid-cols-[20px_1fr] items-start gap-2 rounded-xl px-1.5 py-[7px] hover:bg-panel">
          <input type="radio" name="basis" value={b} checked={st.aktif === b} className="mt-0.5 size-[17px]" onChange={() => { const g = { ...st.gagal }; delete g[b]; st.ubah({ gagal: g }); setBase(b); }} />
          <span className={st.gagal[b] ? 'opacity-60' : ''}><b className="block text-sm font-semibold">{namaBasis(b)}</b><span className="text-[12.5px] text-redup">{desk[b]}{status(b)}</span></span>
        </label>))}
      <Sakelar label={L('Warna ISPU di jalan', 'ISPU colours on roads')} checked={ispuJalan} onChange={aturIspuJalan} />
      <div className="mt-2 grid gap-1.5">
        <label className="text-[13px] text-redup" htmlFor="gkey">{L('API key Google Maps Platform', 'Google Maps Platform API key')}</label>
        <div className="grid grid-cols-[1fr_auto] gap-1.5"><input type="password" id="gkey" autoComplete="off" spellCheck="false" value={kunci} onChange={e => setKunci(e.target.value)} onKeyDown={e => e.key === 'Enter' && simpan()}
          className={kelasMasukan} placeholder={st.gkey ? L(`Tersimpan, berakhiran ${st.gkey.slice(-4)}`, `Saved, ends in ${st.gkey.slice(-4)}`) : 'AIza…'} /><TombolHantu onClick={simpan}>{L('Simpan', 'Save')}</TombolHantu></div>
        {st.err && <span className="text-[13px] font-semibold text-sts" role="alert">{st.err}</span>}
        <span className="text-[12.5px] text-redup">{L('Aktifkan Map Tiles API di Google Cloud dan batasi kunci ke domain aplikasi Anda. Kunci hanya disimpan di peramban ini.', 'Enable the Map Tiles API in Google Cloud and restrict the key to your app\'s domain. The key is stored only in this browser.')}
          {st.gkey && <> <TautanTeks className="py-0 text-[12.5px]" onClick={hapus}>{L('Hapus kunci', 'Remove key')}</TautanTeks></>}</span>
      </div>
      {DIBINGKAI && <p className="mt-2 text-[12.5px] text-redup">{L('Di pratinjau Claude hanya peta vektor AtrackFit yang bisa tampil. OpenStreetMap dan Google Maps aktif saat aplikasi dibuka dari localhost atau hosting sendiri; tautan Buka di Google Maps tetap berfungsi di sini.', 'In the Claude preview only the AtrackFit vector map can show. OpenStreetMap and Google Maps work when the app is opened from localhost or your own hosting; the Open in Google Maps links still work here.')}</p>}
    </div>
  );
}

const kotakAtas = 'absolute left-2.5 right-14 z-[3] max-w-md rounded-xl shadow-lg';

function Lapisan() {
  const s = useApp(), a = s.alert;
  const [, paksa] = useState(0);
  useEffect(() => { if (!s.info) return; const t = setTimeout(() => paksa(x => x + 1), Math.max(0, s.info.sampai - Date.now()) + 50); return () => clearTimeout(t); }, [s.info]);
  const k = s.kartu && G.TP ? G.TP.list[s.kartu.i] : null;
  const tutupGelap = 'min-h-8 rounded-lg bg-white px-3 text-sm font-semibold text-[#142024]';
  return (
    <>
      {a && s.tab !== 'profil' && (
        <div className={cx(kotakAtas, 'top-2.5 px-3 py-2.5 text-sm leading-snug text-white')} style={{ background: a.kind === 'ok' ? '#0e5a61' : '#d7263d' }} role="alert">
          <b className="block font-angka text-base font-bold">{val(a.title)}</b>{val(a.txt)}
          <div className="mt-2 flex gap-1.5">{a.kind === 'ask'
            ? <><button className={tutupGelap} onClick={s.terimaAlert}>{L('Ganti rute', 'Change route')}</button><button className={tutupGelap} onClick={s.tutupAlert}>{L('Tetap', 'Keep')}</button></>
            : <button className={tutupGelap} onClick={s.tutupAlert}>{L('Tutup', 'Close')}</button>}</div>
        </div>)}
      {k && (
        <div className={cx(kotakAtas, a ? 'bottom-10' : 'top-2.5', 'grid grid-cols-[28px_1fr_auto] items-start gap-2.5 bg-dasar px-3 py-2.5 text-[13px] leading-snug text-tinta')} role="status">
          <img className="size-7" src={ikonURL(k.k)} alt="" />
          <div className="min-w-0"><b className="block font-angka text-base font-bold leading-tight">{k.nama}</b>
            <span className="line-clamp-2 text-[12.5px] text-redup">{katName(k.k)}{k.alamat ? ', ' + k.alamat : ', ' + k.desa}</span>
            {s.kartu.aksi && <div className="mt-0.5 font-semibold">{s.kartu.aksi}</div>}
            <GmLink className="min-h-7 text-[13px]" href={gmCari(`${k.nama}, ${k.desa}, Kediri`)}>{L('Buka di Google Maps', 'Open in Google Maps')}</GmLink>
            <div className="text-[11.5px] text-redup">{L('Sumber', 'Source')}: {k.src}</div></div>
          <button onClick={s.tutupKartu} className="grid size-8 place-items-center rounded-full text-redup hover:bg-panel" aria-label={L('Tutup', 'Close')}><IkonTutup /></button></div>)}
      {s.info && Date.now() < s.info.sampai && (
        <div className={cx(kotakAtas, a || s.kartu ? 'bottom-[58px]' : 'top-2.5', 'grid grid-cols-[1fr_auto] items-start gap-1.5 bg-dasar py-2 pl-3 pr-1.5 text-[13px] leading-snug text-tinta')} role="status">
          <span>{val(s.info.txt)} <TautanTeks className="py-0 text-[13px]" onClick={() => { s.aturInfo(null); s.aturBaseOpen(true); }}>{L('Pengaturan peta dasar', 'Base map settings')}</TautanTeks></span>
          <button onClick={() => s.aturInfo(null)} className="grid size-8 place-items-center rounded-full text-redup hover:bg-panel" aria-label={L('Tutup', 'Close')}><IkonTutup /></button></div>)}
    </>
  );
}

function HakCipta() {
  const st = useBasis(), b = st.aktif, ok = b !== 'vektor' && st.ok[b];
  if (!ok) return null;
  return <div className="pointer-events-none absolute inset-x-0 bottom-0 z-[2] flex items-end justify-between gap-2.5 pb-[3px] pl-2 pr-1.5 text-[10.5px] leading-tight">
    {b === 'osm' ? <><span /><a className="pointer-events-auto max-w-[70%] rounded bg-white/85 px-1.5 py-px text-right text-[#3c4043] no-underline" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">© {L('kontributor OpenStreetMap', 'OpenStreetMap contributors')}</a></>
      : <><span className="px-0.5 pb-1 pt-2.5 font-[Roboto,Arial,sans-serif] text-[15px] font-medium leading-none text-white [text-shadow:0_0_2px_#000,0_0_3px_#000c]" role="img" aria-label="Google Maps">Google Maps</span><span className="max-w-[70%] rounded bg-white/85 px-1.5 py-px text-right text-[#3c4043]">{st.gcr}</span></>}
  </div>;
}

export default function PetaKotak() {
  const follow = useApp(s => s.follow), baseOpen = useApp(s => s.baseOpen), aturBaseOpen = useApp(s => s.aturBaseOpen), aturIkuti = useApp(s => s.aturIkuti);
  useApp(s => s.lang);
  const luar = useBasis(s => s.luar);
  const [info, setInfo] = useState(false);
  const tombol = (id, lab, ikon, onClick, extra = {}) => (
    <button id={id} aria-label={lab} title={lab} onClick={onClick} {...extra}
      className="grid size-9 place-items-center rounded-[10px] border border-garis bg-dasar text-tinta shadow-sm transition-colors hover:border-teal aria-pressed:border-rute aria-pressed:text-rute aria-expanded:border-teal aria-expanded:text-teal lebar:size-10">{ikon}</button>);
  const lg = [['Baik', 'Good', 'var(--color-baik)'], ['Sedang', 'Moderate', 'var(--color-sedang)'], ['Tdk sehat', 'Unhealthy', 'var(--color-ts)'], ['Sgt tdk sehat', 'Very unhealthy', 'var(--color-sts)'], ['Bahaya', 'Hazardous', 'var(--color-bhy)']];
  return (
    <div className="absolute inset-0 overflow-hidden" id="mapbox">
      <MapView />
      <div className={cx('absolute right-[max(0.625rem,env(safe-area-inset-right))] top-2.5 z-[2] flex flex-col gap-1.5', luar ? 'bottom-[26px]' : 'bottom-2.5')}>
        {tombol('zin', L('Perbesar peta', 'Zoom in'), PETA_IKON.zin, zoomMasuk)}
        {tombol('zout', L('Perkecil peta', 'Zoom out'), PETA_IKON.zout, zoomKeluar)}
        <span className="flex-1" />
        {tombol('zbase', L('Peta dasar: AtrackFit, OpenStreetMap, atau Google Maps', 'Base map: AtrackFit, OpenStreetMap, or Google Maps'), PETA_IKON.basis, () => aturBaseOpen(!baseOpen), { 'aria-expanded': baseOpen })}
        {tombol('zfit', L('Tampilkan seluruh Kediri', 'Show all of Kediri'), PETA_IKON.fit, () => { seluruhKediri(); aturIkuti(false); })}
        {tombol('zme', L('Ikuti posisi', 'Follow position'), PETA_IKON.ikuti, () => { aturIkuti(true); ikutiPosisi(); }, { 'aria-pressed': follow })}
        {tombol('zinfo', L('Sumber data peta', 'Map data sources'), PETA_IKON.info, () => setInfo(!info), { 'aria-expanded': info })}
      </div>
      {info && <div id="attrib" className={cx('scroll-tipis absolute right-[52px] z-[2] max-h-[calc(100%-20px)] max-w-[min(460px,calc(100%-64px))] overflow-auto rounded-md bg-dasar/90 px-1.5 py-1 text-[10.5px] leading-snug text-redup backdrop-blur', luar ? 'bottom-[30px]' : 'bottom-2.5')}><Atribusi /></div>}
      <div className={cx('absolute left-2.5 z-[2] flex overflow-hidden rounded-lg text-[11px] font-semibold shadow', luar ? 'bottom-[30px]' : 'bottom-2.5')} aria-label={L('Kategori ISPU', 'ISPU category')}>
        {lg.map(([id, en, c], i) => <span key={i} className="px-1.5 py-[3px] text-white sm:px-2" style={{ background: c, ...(i === 2 ? { color: '#222' } : {}) }}>{L(id, en)}</span>)}
      </div>
      <div id="overlay"><Lapisan /></div>
      <HakCipta />
      {baseOpen && <LembarBasis tutup={() => { aturBaseOpen(false); document.getElementById('zbase')?.focus(); }} />}
    </div>
  );
}
