// Tab Udara: ISPU di lokasi, prediksi 30 menit, APD, ISPU per jam, kecamatan terburuk, sensor, SPKU, IQAir, detail wilayah.
import { useMemo } from 'react';
import { G, evAt, gridAt, nearestSeg, segAir, toLL, worstKec } from '../lib/data';
import { apd, thr } from '../lib/fisiologi';
import { fmtLuas, fmtN, fmtRibu, fmtTgl, hhmm, mnt } from '../lib/format';
import { gmTitik } from '../lib/google';
import { L } from '../lib/i18n';
import { catIdx, catName, colorOf, ispu } from '../lib/ispu';
import { alamat, tanpaNama } from '../lib/jalan';
import { katName, tempatDiDesa } from '../lib/tempat';
import { wilayahDi } from '../lib/wilayah';
import { useApp } from '../store';
import { GpsBar } from './Rute';
import { Badge, Baris, Catatan, DuaKolom, GmLink, Judul, Kartu, Label, Lipat, Redup, TombolHantu, cx, namaLokasi } from '../komponen/Ui';

const HARI_EN = { Senin: 'Monday', Selasa: 'Tuesday', Rabu: 'Wednesday', Kamis: 'Thursday', Jumat: 'Friday', Sabtu: 'Saturday', Minggu: 'Sunday' };
export const hariIni = () => L(G.D.meta.hari, HARI_EN[G.D.meta.hari] || G.D.meta.hari);
const jam2 = h => String(h).padStart(2, '0');

function Jenjang({ sek }) {
  if (!sek) return null;
  const J = [['tk', 'TK'], ['kb', 'KB'], ['sd', 'SD'], ['smp', 'SMP'], ['sma', 'SMA'], ['smk', 'SMK'], ['slb', 'SLB'], ['pkbm', 'PKBM'], ['sps', 'SPS'], ['tpa', 'TPA']];
  const sem = sek.sem ? `${sek.sem.slice(0, 4)}/${sek.sem.slice(4)}` : '';
  return (<>
    <p className="mt-2 text-[13.5px]">{L('Satuan pendidikan di kecamatan ini (Dapodik ', 'Education units in this district (Dapodik ')}{sem}): <b>{sek.sekolah}</b>{L(', belum termasuk madrasah Kemenag.', ', not counting Ministry of Religious Affairs madrasahs.')}</p>
    <div className="mt-1.5 flex flex-wrap gap-1.5">{J.filter(([k]) => sek[k]).map(([k, n]) => <span key={k} className="rounded-md bg-dasar px-2 py-0.5 text-xs text-redup">{n} <b className="text-tinta">{sek[k]}</b></span>)}</div>
  </>);
}

const kelasWil = 'grid w-full grid-cols-[1fr_auto] gap-x-2 rounded-lg px-2.5 py-2 text-left text-sm transition-colors hover:bg-panel aria-pressed:bg-panel aria-pressed:ring-1 aria-pressed:ring-teal';

function DaftarWilayah() {
  const wilKec = useApp(s => s.wilKec), sorotKec = useApp(s => s.sorotKec), sorotDesa = useApp(s => s.sorotDesa);
  const K = G.D.kecamatan.features.map((f, i) => ({ i, ...f.properties })), kab = K.filter(k => k.kab === 'Kabupaten Kediri'), kota = K.filter(k => k.kab !== 'Kabupaten Kediri');
  const nDesa = G.D.desaPoly.features.length;
  const jml = k => (k.kel ? L(`${k.desa ? k.desa + ' desa, ' : ''}${k.kel} kel.`, `${k.desa ? k.desa + ' vil., ' : ''}${k.kel} urban vil.`) : L(`${k.desa} desa`, `${k.desa} villages`));
  const baris = k => (
    <div key={k.i} className="contents">
      <button onClick={() => sorotKec(k.i, true)} aria-pressed={wilKec === k.i} className={kelasWil}>
        <b className="font-semibold">{k.nama}</b><strong className="text-right font-angka font-semibold tabular-nums">{fmtLuas(k.luas)}</strong>
        <span className="text-xs text-redup">{k.kode}, {jml(k)}{k.sek ? L(`, ${k.sek.sekolah} sekolah`, `, ${k.sek.sekolah} schools`) : ''}</span>
        <span className="text-right text-xs text-redup">{L(`${fmtN(k.km, 1)} km jalan`, `${fmtN(k.km, 1)} km roads`)}</span></button>
      {wilKec === k.i && <div className="col-span-full mb-2 ml-3 grid gap-0.5 border-l-2 border-teal pl-2 sempit:sm:grid-cols-2">
        {G.D.desaPoly.features.map((f, j) => ({ j, ...f.properties })).filter(d => d.kec === k.nama && d.kab === k.kab).sort((a, b) => a.nama.localeCompare(b.nama)).map(d => (
          <button key={d.j} className="rounded-md px-2 py-1.5 text-left text-sm hover:bg-panel" onClick={() => { sorotDesa(d.j, true); document.getElementById('wilayah')?.scrollIntoView({ block: 'start', behavior: 'smooth' }); }}>
            <b className="block font-semibold">{d.nama}</b>
            <span className="text-xs text-redup">{d.jenis === 'kelurahan' ? 'Kel.' : 'Desa'}, {fmtLuas(d.luas)}{d.ruas ? '' : L(', belum ada jalan', ', no roads yet')}</span></button>))}</div>}
    </div>);
  const subjudul = 'col-span-full mb-1 mt-2 font-angka text-base font-bold';
  return (
    <Lipat open={wilKec >= 0} judul={L(`Semua wilayah: ${kab.length} kecamatan Kabupaten Kediri, ${kota.length} kecamatan Kota Kediri, ${nDesa} desa/kelurahan`, `All areas: ${kab.length} districts in Kediri Regency, ${kota.length} in Kediri City, ${nDesa} villages`)}>
      <div className="grid gap-x-3 gap-y-0.5 sempit:sm:grid-cols-2"><h3 className={subjudul}>Kabupaten Kediri</h3>{kab.map(baris)}<h3 className={subjudul}>Kota Kediri</h3>{kota.map(baris)}</div>
      <Redup className="mb-3 mt-1">{L('Ketuk kecamatan untuk menyorot batasnya dan melihat desanya; ketuk desa untuk detailnya. Batas resmi tahun 2023, kode Kemendagri.', 'Tap a district to highlight it and list its villages; tap a village for details. Official 2023 boundaries, Kemendagri codes.')}</Redup>
    </Lipat>);
}

const Kop = ({ jenis, nama, kode, className }) => (
  <div className={cx('flex flex-wrap items-baseline justify-between gap-x-3', className)}>
    <b className="font-angka text-lg font-bold leading-tight">{jenis} {nama}</b><span className="text-xs tabular-nums text-redup">{L('kode', 'code')} {kode}</span></div>);
const Angka = ({ nilai, label }) => <div className="rounded-lg bg-dasar px-2.5 py-2 text-xs leading-tight text-redup"><strong className="mb-0.5 block font-angka text-lg font-bold text-tinta">{nilai}</strong>{label}</div>;

function Wilayah() {
  const wilLL = useApp(s => s.wilLL), loc = useApp(s => s.loc), sorotDesa = useApp(s => s.sorotDesa), sorotKec = useApp(s => s.sorotKec);
  useApp(s => s.dataVer);
  const [lon, lat] = wilLL || toLL(G.NX[loc], G.NY[loc]), di = wilayahDi(lon, lat, G.D.desaPoly), ki = wilayahDi(lon, lat, G.D.kecamatan);
  if (di < 0 && ki < 0) return <><Judul>{L('Detail wilayah', 'Area details')}</Judul><Redup>{L('Titik ini di luar Kota dan Kabupaten Kediri.', 'This point is outside Kediri City and Regency.')}</Redup></>;
  const d = di >= 0 ? G.D.desaPoly.features[di].properties : null, k = ki >= 0 ? G.D.kecamatan.features[ki].properties : null;
  const tp = d ? tempatDiDesa(d.nama, d.kec) : [], per = {};
  for (const p of tp) (per[p.k] = per[p.k] || []).push(p.nama);
  const daftar = Object.entries(per).sort((a, b) => b[1].length - a[1].length);
  return (<>
    <Judul>{L('Detail wilayah', 'Area details')}</Judul>
    <Kartu id="wilayah" className="scroll-mt-3">
      {d && <>
        <Kop jenis={d.jenis === 'kelurahan' ? L('Kelurahan', 'Urban village') : L('Desa', 'Village')} nama={d.nama} kode={d.kode} />
        <Redup>Kec. {d.kec}, {d.kab}</Redup>
        <div className="mt-2.5 grid grid-cols-2 gap-2 sm:grid-cols-4 lebar:grid-cols-2">
          <Angka nilai={fmtLuas(d.luas)} label={L('luas', 'area')} />
          <Angka nilai={`${fmtN(d.km, 1)} km`} label={L(`jalan di graf rute, ${d.ruas} ruas`, `roads in the route graph, ${d.ruas} segments`)} />
          <Angka nilai={d.bgn == null ? '–' : fmtRibu(d.bgn)} label={L('bangunan di OSM', 'buildings in OSM')} />
          <Angka nilai={tp.length} label={L('tempat bernama', 'named places')} /></div>
        {d.dusun && d.dusun.length > 0 && <p className="mt-2.5 text-[13.5px]"><b>{L(`Dusun/lingkungan di OSM (${d.dusun.length})`, `Hamlets in OSM (${d.dusun.length})`)}</b>: {d.dusun.join(', ')}</p>}
        {daftar.length > 0 && <div className="mt-2 grid gap-1 text-[13.5px]">{daftar.map(([kat, xs]) => <div key={kat}><b>{katName(kat)} {xs.length}</b>: {xs.slice(0, 4).join(', ')}{xs.length > 4 ? L(` dan ${xs.length - 4} lagi`, ` and ${xs.length - 4} more`) : ''}</div>)}</div>}
        {!d.ruas && <p className="mt-2.5 rounded-lg border-l-4 border-ts bg-dasar px-2.5 py-1.5 text-[13px]">{L('Belum ada ruas jalan desa ini di graf rute AtrackFit. Rute dari dan ke desa ini memakai jalan terdekat di sekitarnya.', 'No road of this village is in the AtrackFit route graph. Routes to and from this village use the nearest roads around it.')}</p>}
        <TombolHantu className="mt-2.5" onClick={() => sorotDesa(di, false)}>{L('Sorot desa di peta', 'Highlight village on map')}</TombolHantu>
      </>}
      {k && <>
        <Kop className={d ? 'mt-4 border-t border-garis pt-3' : ''} jenis={L('Kecamatan', 'District')} nama={k.nama} kode={k.kode} />
        <Redup>{k.kab}: {k.kel ? L(`${k.desa ? k.desa + ' desa, ' : ''}${k.kel} kelurahan`, `${k.desa ? k.desa + ' villages, ' : ''}${k.kel} urban villages`) : L(`${k.desa} desa`, `${k.desa} villages`)}, {L('luas', 'area')} {fmtLuas(k.luas)}, {L(`jalan di peta ${fmtN(k.km, 1)} km`, `${fmtN(k.km, 1)} km of mapped roads`)}</Redup>
        <Jenjang sek={k.sek} />
        <TombolHantu className="mt-2.5" onClick={() => sorotKec(ki, false)}>{L('Sorot kecamatan di peta', 'Highlight district on map')}</TombolHantu>
      </>}
    </Kartu>
    <DaftarWilayah />
  </>);
}

export function StatusPipa() {
  const api = useApp(s => s.api), m = G.D.meta, ev = m.evaluasi || {};
  const dibuat = m.dibuat ? new Date(m.dibuat) : null, umur = dibuat ? (Date.now() - dibuat) / 6e4 : null;
  const nama = { lur_residual: L('Model LUR + koreksi residual', 'LUR model + residual correction'), latar_iqair: L('Latar IQAir saja', 'IQAir background only'), idw_sensor: L('IDW sensor saja', 'Sensor IDW only') };
  return (<>
    <p id="status-pipa" className="mt-2.5 flex items-start gap-2 text-[13px] leading-snug text-redup">
      <i className={cx('mt-[5px] size-2.5 shrink-0 rounded-full', umur == null ? 'bg-redup' : umur > 120 ? 'bg-ts' : 'bg-baik')} aria-hidden="true" /><span>
        {dibuat ? L(`Data udara diolah Airflow ${fmtTgl(dibuat, { day: 'numeric', month: 'short' })} ${hhmm(dibuat.getHours() * 60 + dibuat.getMinutes())} WIB`, `Air data processed by Airflow on ${fmtTgl(dibuat, { day: 'numeric', month: 'short' })} at ${hhmm(dibuat.getHours() * 60 + dibuat.getMinutes())} WIB`) : ''}
        {m.jam_terakhir != null && L(`; estimasi sampai ${jam2(m.jam_terakhir)}:59, jam berikutnya perkiraan`, `; estimates up to ${jam2(m.jam_terakhir)}:59, later hours are forecasts`)}
        {api ? L('; server API tersambung', '; API server connected') : L('; mode berkas statis', '; static file mode')}</span></p>
    {Object.keys(ev).length > 0 && <Lipat judul={L('Akurasi estimasi hari ini (mode simulasi)', 'Estimate accuracy today (simulation mode)')} className="mt-2">
      <div className="grid grid-cols-[1fr_auto_auto] gap-x-4 gap-y-1 text-[13px]">
        <b className="text-redup">{L('Metode', 'Method')}</b><b className="text-right text-redup">RMSE</b><b className="text-right text-redup">R²</b>
        {Object.entries(ev).sort((a, b) => a[1].rmse - b[1].rmse).map(([k, v]) => <div key={k} className="contents"><span>{nama[k] || k}</span><span className="text-right tabular-nums">{fmtN(v.rmse, 2)}</span><span className="text-right tabular-nums">{fmtN(v.r2, 2)}</span></div>)}</div>
      <Redup className="mb-3 mt-1.5 text-[12.5px]">{L(`PM2.5 per ruas dibanding nilai benar dataset simulasi, rata-rata ${Object.values(ev)[0].jam} jam, µg/m³. Kalibrasi sensor A1: RMSE uji ${m.kalibrasi_rmse_uji ?? '–'} µg/m³.`, `Road-level PM2.5 against the simulated ground truth, mean of ${Object.values(ev)[0].jam} hours, µg/m³. Sensor calibration A1: test RMSE ${m.kalibrasi_rmse_uji ?? '–'} µg/m³.`)}</Redup></Lipat>}
  </>);
}

function KartuSumber({ judul, ket, kanan }) {
  return <Kartu className="flex items-center justify-between gap-3"><span><b>{judul}</b><br /><span className="text-[13px] text-redup">{ket}</span></span>{kanan}</Kartu>;
}

export default function Udara() {
  const s = useApp(), fieldVer = s.fieldVer, loc = s.loc;
  const x = G.NX[loc], y = G.NY[loc];
  const sg = useMemo(() => nearestSeg(x, y), [x, y]);
  const a = segAir(sg, s.t), f = segAir(sg, s.t + 30), sm = evAt(x, y, s.t, true)[0], ad = apd(a, s.plan.intens, sm, s.prof), th = thr(s.prof), h = Math.min(23, Math.floor(s.t / 60));
  const col = colorOf(a.ispu), teksGelap = catIdx(a.ispu) === 2;
  const bars = useMemo(() => Array.from({ length: 24 }, (_, i) => segAir(sg, i * 60 + 30).ispu), [sg, fieldVer]);   // eslint-disable-line
  const wk = useMemo(() => worstKec().slice(0, 4), [fieldVer]);   // eslint-disable-line
  const slot = Math.min(143, Math.floor(s.t / 10)), sens = G.D.sensor.map(sn => ({ ...sn, d: Math.hypot(sn.x - x, sn.y - y), v: sn.pm25[slot] })).sort((p, q) => p.d - q.d);
  const sp = G.D.spku, q = gridAt(x, y), pk = G.D.meta.perkiraan_mulai;
  const ApdKotak = ({ on, judul, txt }) => (
    <div className={cx('rounded-xl border-2 px-3 py-2.5 text-[13.5px] leading-snug', on ? 'border-rute bg-rute/10' : 'border-transparent bg-panel text-redup')}>
      <b className="block font-angka text-base font-bold text-tinta">{judul}</b>{txt}</div>);
  return (<>
    {s.gpsStatus === 'mencari' && <GpsBar />}
    {a.ispu >= th.warn && <div className={cx('mb-2.5 rounded-2xl px-3.5 py-3 text-[15px] leading-snug', teksGelap ? 'text-[#1d1d1d]' : 'text-white')} style={{ background: col }} role="alert">
      <b className="font-angka text-base font-bold">{L('Peringatan udara buruk', 'Poor air alert')}</b><br />
      {L(`ISPU ${a.ispu} melewati ambang profil Anda (${th.warn}).`, `ISPU ${a.ispu} is above your profile threshold (${th.warn}).`)} {ad.txt}</div>}
    <DuaKolom>
      <div>
        <div id="aq" className={cx('flex items-center gap-4 rounded-2xl px-4 py-3.5', teksGelap ? 'text-[#1d1d1d]' : 'text-white')} style={{ background: col }}>
          <div id="aq-angka" className="font-angka text-[64px] font-bold leading-none tabular-nums md:text-[72px]">{a.ispu}</div>
          <div className="min-w-0 text-[13.5px] leading-snug">
            <div className="font-angka text-2xl font-bold leading-tight">{catName(catIdx(a.ispu))}</div>
            <span className="block truncate font-semibold">{namaLokasi(s, loc, alamat)}</span>
            <span className="block opacity-95">{L(`PM2.5 ${fmtN(a.pm25, 1)} µg/m³, polutan dominan ${a.dom}`, `PM2.5 ${fmtN(a.pm25, 1)} µg/m³, dominant pollutant ${a.dom}`)}</span>
            <span className="block opacity-95">{L('Prediksi', 'Forecast')} {hhmm(s.t + 30)}: ISPU {f.ispu}, {catName(catIdx(f.ispu)).toLowerCase()}</span></div></div>
        <GmLink className="mt-1" href={gmTitik(loc)}>{L('Lihat lokasi ini di Google Maps', 'See this place in Google Maps')}</GmLink>
        <StatusPipa />
        <Label htmlFor="jam">{G.D.meta.langsung && !s.tManual ? L(`Waktu ${hhmm(s.t)} WIB. Geser untuk melihat jam lain; ketuk peta untuk pindah lokasi.`, `Time ${hhmm(s.t)} WIB. Slide to see other hours; tap the map to change location.`) : L(`Waktu ${hhmm(s.t)}. Ketuk peta untuk pindah lokasi.`, `Time ${hhmm(s.t)}. Tap the map to change location.`)}</Label>
        <input type="range" id="jam" className="h-8 w-full" min="0" max="1430" step="10" value={Math.round(s.t)} disabled={!!(s.T && !s.T.done)} onChange={e => s.ubahJam(+e.target.value)} />
        <Judul>{L('Rekomendasi APD', 'Protective gear')}</Judul>
        <div className="grid grid-cols-2 gap-2">
          <ApdKotak on={ad.n95} judul={L('Masker N95', 'N95 mask')} txt={ad.n95 ? L('Disarankan', 'Recommended') : L('Belum perlu', 'Not needed yet')} />
          <ApdKotak on={ad.goggles} judul={L('Kacamata pelindung', 'Goggles')} txt={ad.goggles ? L('Disarankan, ada asap atau debu', 'Recommended: smoke or dust') : L('Belum perlu', 'Not needed yet')} /></div>
        <Redup className="mt-2">{ad.txt}</Redup>
      </div>
      <div className="mt-6 sempit:md:mt-0">
        <Judul>{L('ISPU hari ini di lokasi Anda', 'Today\'s ISPU at your location')}</Judul>
        <div className="flex h-24 items-end gap-[2px] md:h-28" role="img" aria-label={L('ISPU per jam', 'ISPU per hour')}>
          {bars.map((v, i) => <i key={i} tabIndex={-1} className={cx('min-w-0 flex-1 rounded-t-[3px]', i === h && 'outline-2 outline-offset-1 outline-tinta')}
            style={{ height: `${Math.max(6, Math.min(100, v / 1.5))}%`, background: colorOf(v), opacity: pk != null && i >= pk ? 0.5 : 1 }}
            title={`${jam2(i)}:00 ISPU ${v}${pk != null && i >= pk ? L(' (perkiraan)', ' (forecast)') : ''}`} />)}</div>
        <div className="mt-1 flex justify-between text-xs tabular-nums text-redup"><span>00</span><span>06</span><span>12</span><span>18</span><span>23</span></div>
        {pk != null && pk < 24 && <Redup className="mt-1 text-[12.5px]">{L(`Batang pudar mulai ${jam2(pk)}:00: perkiraan dari pola harian 7 hari terakhir.`, `Faded bars from ${jam2(pk)}:00: forecast from the last 7 days' daily pattern.`)}</Redup>}
        <Judul>{L('Kecamatan dengan ruas terburuk sekarang', 'Districts with the worst roads now')}</Judul>
        <div className="grid gap-2.5">{wk.map(w => <Baris key={w.k} warna={colorOf(w.v)} kanan={<Badge v={w.v} />}>Kec. {w.k}<br /><span className="text-[13px] text-redup">{G.graf.namaJalan[G.graf.seg.nama[w.s]] || tanpaNama()}</span></Baris>)}</div>
        <Judul>{L('Sensor terdekat', 'Nearest sensors')}</Judul>
        <div className="grid gap-2.5">{sens.slice(0, 5).map(sn => <Baris key={sn.id} warna={sn.v == null ? '#8a8f90' : colorOf(ispu('pm25', sn.v))}
          kanan={<strong className="whitespace-nowrap text-right font-angka text-[15px] font-semibold">{sn.v == null ? L('tidak mengirim', 'no data') : sn.v + ' µg/m³'}</strong>}>
          {sn.nama}<br /><span className="text-[13px] text-redup">{sn.id}, {fmtN(sn.d / 1000, 1)} km, {sn.kom} {L('tiap', 'every')} {sn.interval / 60} {mnt()}</span></Baris>)}</div>
        <KartuSumber judul={`SPKU ${sp.nama}`} kanan={sp.ispu[h] != null && <Badge v={sp.ispu[h]} />}
          ket={sp.ispu[h] == null ? L('Belum ada data ISPU resmi untuk jam ini.', 'No official ISPU for this hour yet.') : L(`ISPU resmi, rata-rata 24 jam, parameter kritis ${sp.kritis[h] || '-'}`, `Official ISPU, 24-hour average, critical parameter ${sp.kritis[h] || '-'}`)} />
        {q && q.pm25 && q.pm25[h] != null && <KartuSumber judul={`IQAir ${q.nama}`} kanan={<Badge v={ispu('pm25', q.pm25[h])} />}
          ket={L(`Latar regional dari API IQAir (model berbasis satelit): US AQI ${q.aqius[h]}, PM2.5 ${fmtN(q.pm25[h], 1)} µg/m³, ${q.suhu[h]}°C, RH ${q.rh[h]}%, angin ${fmtN(q.angin[h], 0)} km/j`, `Regional background from the IQAir API (satellite-based model): US AQI ${q.aqius[h]}, PM2.5 ${fmtN(q.pm25[h], 1)} µg/m³, ${q.suhu[h]}°C, RH ${q.rh[h]}%, wind ${fmtN(q.angin[h], 0)} km/h`)} />}
      </div>
    </DuaKolom>
    <Wilayah />
    <Catatan>{G.D.meta.mode === 'asli'
      ? L(`Data sensor dan API asli untuk ${G.D.meta.hari}, ${fmtTgl(G.D.meta.tanggal)}. ISPU per ruas bersifat indikatif (nilai 1 jam), bukan angka resmi.`, `Real sensor and API data for ${hariIni()}, ${fmtTgl(G.D.meta.tanggal)}. Road-level ISPU is indicative (1-hour value), not an official figure.`)
      : L(`Data simulasi berformat sensor untuk ${G.D.meta.hari}, ${fmtTgl(G.D.meta.tanggal)}, diolah pipeline Airflow. ISPU per ruas bersifat indikatif (nilai 1 jam), bukan angka resmi.`, `Simulated sensor-format data for ${hariIni()}, ${fmtTgl(G.D.meta.tanggal)}, processed by the Airflow pipeline. Road-level ISPU is indicative (1-hour value), not an official figure.`)}</Catatan>
  </>);
}
