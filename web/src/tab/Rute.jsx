// Tab Rute: rekomendasi 5-7 rute dari target jarak dan intensitas, atau rute buatan sendiri di peta; detail jalan.
import { useEffect, useState } from 'react';
import { G } from '../lib/data';
import { INT_TXT, SPORT, hrTarget, intName, sportName, vNow } from '../lib/fisiologi';
import { fmtKm, fmtM, fmtN, hhmm, mnt } from '../lib/format';
import { gmTitik } from '../lib/google';
import { L } from '../lib/i18n';
import { colorOf } from '../lib/ispu';
import { aksiKe, alamat, fmtDesa, labelJalan, lewat, steps, tanpaNama } from '../lib/jalan';
import { namaRute, tagTxt } from '../lib/rute';
import { ikonURL, tempatDiRute } from '../lib/tempat';
import { useApp } from '../store';
import { kendali } from '../peta/kendali';
import { IkonGps, IkonSport, Panah } from '../komponen/Ikon';
import { Alamat, Badge, DuaKolom, GmLink, GmRute, Judul, Kendali, Label, Lipat, Metrik, Redup, Sakelar, SegTombol, Segmen, Sel, TagJalan, TempatPatokan, Tombol, TombolHantu, cx, kelasMasukan, namaLokasi } from '../komponen/Ui';

export function GpsBar() {
  const s = useApp(), st = s.gpsStatus, g = s.gps;
  const [koor, setKoor] = useState('');
  if (st === 'mencari') return <div id="gpsbar" className="mt-2.5 flex items-center gap-2.5 rounded-xl bg-panel px-3 py-2.5 text-sm text-redup" role="status"><span className="animate-pulse text-gps"><IkonGps /></span><span>{L('Mencari lokasi Anda untuk titik start…', 'Finding your location for the start…')}</span></div>;
  if (!st || st === 'idle' || st === 'ok') return null;
  const txt = {
    blokir: L('Tampilan ini tidak memberi izin lokasi (misalnya pratinjau artifact di claude.ai), jadi start memakai titik bawaan. Lokasi terdeteksi otomatis bila aplikasi dibuka sendiri dari localhost atau hosting HTTPS. Untuk sekarang, tempel koordinat Anda atau ketuk peta.', 'This view does not allow location access (for example the artifact preview on claude.ai), so the start uses the default point. Your location is detected automatically when the app runs on its own from localhost or HTTPS hosting. For now, paste your coordinates or tap the map.'),
    tolak: L('Izin lokasi ditolak, jadi start memakai titik bawaan. Izinkan lokasi untuk halaman ini di pengaturan peramban lalu tekan Coba lagi, atau tempel koordinat.', 'Location permission was denied, so the start uses the default point. Allow location for this page in your browser settings and press Try again, or paste your coordinates.'),
    habis: L('Lokasi belum didapat dalam 15 detik (sinyal GPS lemah). Coba lagi di tempat terbuka, atau tempel koordinat.', 'No location within 15 seconds (weak GPS signal). Try again outdoors, or paste your coordinates.'),
    gagal: L('Perangkat tidak bisa menentukan lokasi. Coba lagi, atau tempel koordinat.', 'Your device could not determine its location. Try again, or paste your coordinates.'),
    tidak_ada: L('Peramban ini tidak mendukung deteksi lokasi. Tempel koordinat atau ketuk peta.', 'This browser does not support location detection. Paste your coordinates or tap the map.'),
    tidak_aman: L('Deteksi lokasi hanya berjalan di halaman HTTPS atau localhost. Tempel koordinat atau ketuk peta.', 'Location detection only works on HTTPS or localhost pages. Paste your coordinates or tap the map.'),
    luar: g ? L(`Lokasi ${g.src === 'gps' ? 'Anda' : 'itu'} sekitar ${fmtN(g.d / 1000, 0)} km dari jaringan jalan Kediri, di luar wilayah layanan. Start tetap di titik bawaan.`, `${g.src === 'gps' ? 'You are' : 'That point is'} about ${fmtN(g.d / 1000, 0)} km from the Kediri road network, outside the service area. The start stays at the default point.`) : '',
  }[st] || '';
  const pakai = () => s.pakaiKoordinat(koor);
  return (
    <div id="gpsbar" className="mt-2.5 flex items-start gap-2.5 rounded-xl border border-ts/60 bg-ts/10 px-3 py-2.5 text-[13.5px] leading-snug" role="status">
      <span className="mt-px text-redup"><IkonGps /></span>
      <div className="min-w-0 flex-1"><span>{txt}</span>
        {['tolak', 'habis', 'gagal', 'luar'].includes(st) && <Kendali className="mt-1.5"><TombolHantu onClick={() => s.deteksiLokasi(true)}><IkonGps />{L('Coba lagi', 'Try again')}</TombolHantu></Kendali>}
        <details className="mt-1" open={!!s.koorErr || undefined}><summary className="inline-flex min-h-9 cursor-pointer items-center text-sm font-semibold text-teal underline underline-offset-[3px]">{L('Tempel koordinat', 'Paste coordinates')}</summary>
          <div className="mt-1 grid grid-cols-[1fr_auto] gap-1.5"><input type="text" id="koor" inputMode="decimal" placeholder="-7.8166, 112.0118" autoComplete="off" aria-label={L('Koordinat lintang dan bujur', 'Latitude and longitude')}
            className={kelasMasukan} value={koor} onChange={e => setKoor(e.target.value)} onKeyDown={e => e.key === 'Enter' && pakai()} /><TombolHantu onClick={pakai}>{L('Pakai', 'Use')}</TombolHantu></div>
          <span className="mt-1 block text-[12.5px] text-redup">{L('Lintang, bujur, atau tautan Google Maps.', 'Latitude, longitude, or a Google Maps link.')}</span>
          {s.koorErr && <span className="block text-[13px] font-semibold text-sts" role="alert">{s.koorErr}</span>}</details></div></div>);
}

export function AsalStart({ n }) {
  const s = useApp(), g = s.gps;
  if (!(s.startSrc === 'gps' && g && s.gpsStatus === 'ok' && n === g.n)) return null;
  const sumber = g.src === 'gps' ? L(`Lokasi Anda saat ini (GPS${g.acc ? `, akurasi ±${Math.round(g.acc)} m` : ''})`, `Your current location (GPS${g.acc ? `, ±${Math.round(g.acc)} m` : ''})`) : L('Lokasi dari koordinat yang Anda tempel', 'Location from your pasted coordinates');
  return <span className="inline-flex items-start gap-1.5 text-[13px] font-semibold text-gps"><IkonGps />{sumber}{g.d > 40 ? L(`; start di jalan terdekat, ${fmtM(g.d)} dari posisi itu`, `; start on the nearest road, ${fmtM(g.d)} away`) : ''}</span>;
}

const Bulat = ({ warna, children, className }) => <b className={cx('grid size-7 shrink-0 place-items-center rounded-full border-2 border-white font-angka text-xs font-bold text-white shadow-sm', className)} style={{ background: warna }}>{children}</b>;

export function DetailJalan({ r, judul }) {
  const s = useApp(), st = steps(r), nm = new Set(), gg = new Set(); let belok = 0; const ntp = tempatDiRute(r).length;
  st.forEach((g, k) => { if (!g.J.kosong) (g.J.g ? gg : nm).add(labelJalan(g.J)); if (k && g.act !== 'lurus') belok++; });
  const end = alamat(r.nodes[r.nodes.length - 1], s.namaTitik), loop = r.nodes[0] === r.nodes[r.nodes.length - 1];
  const on = s.sorot && s.sorot.r === r ? s.sorot.k : -1;
  const baris = 'grid w-full grid-cols-[28px_1fr_auto] items-start gap-2.5 rounded-lg px-1.5 py-2 text-left text-sm';
  return (
    <Lipat open={s.jlOpen} onToggle={e => s.aturJlOpen(e.currentTarget.open)}
      judul={<span>{judul}: <span className="font-normal text-redup">{L(`${nm.size} jalan, ${gg.size} gang, ${belok} belokan${ntp ? `, ${ntp} tempat` : ''}`, `${nm.size} road${nm.size === 1 ? '' : 's'}, ${gg.size} alley${gg.size === 1 ? '' : 's'}, ${belok} turn${belok === 1 ? '' : 's'}${ntp ? `, ${ntp} place${ntp === 1 ? '' : 's'}` : ''}`)}</span></span>}>
      <ol id="langkah" className="-mx-1.5 grid gap-0.5">
        {st.map((g, k) => (
          <li key={k}><button onClick={() => s.sorotLangkah(k)} aria-pressed={k === on} title={L('Lihat di peta', 'Show on map')} className={cx(baris, 'transition-colors hover:bg-panel aria-pressed:bg-rute/10 aria-pressed:ring-1 aria-pressed:ring-rute')}>
            <span className="grid size-7 place-items-center">{k ? <Panah a={g.ang} /> : <Bulat warna="#0e5a61">S</Bulat>}</span>
            <span className="min-w-0"><b className="font-semibold">{k ? aksiKe(g.act) : L('Mulai di', 'Start on')}</b> {labelJalan(g.J)}<TagJalan J={g.J} /><span className="block text-[12.5px] text-redup">{fmtDesa(g.desa)}</span>
              {g.lm && g.lm.length > 0 && <span className="mt-0.5 block text-[12.5px]">{L('Melewati', 'Passes')} {g.lm.slice(0, 3).map((p, i) => <span key={p.i}>{i ? ', ' : ''}<img className="mr-1 inline size-3.5 align-[-2px]" src={ikonURL(p.k)} alt="" />{p.nama}</span>)}{g.lm.length > 3 ? L(` dan ${g.lm.length - 3} tempat lain`, ` and ${g.lm.length - 3} more`) : ''}</span>}</span>
            <strong className="whitespace-nowrap pt-0.5 text-[13px] font-semibold tabular-nums text-redup">{fmtM(g.len)}</strong></button></li>))}
        <li><div className={baris}><span className="grid size-7 place-items-center"><Bulat warna="#142024">F</Bulat></span><span><b className="font-semibold">{L('Finish di', 'Finish at')}</b> {loop ? L('titik start', 'the start') : end.label}<span className="block text-[12.5px] text-redup">{end.desa}</span></span>
          <strong className="whitespace-nowrap pt-0.5 text-[13px] font-semibold tabular-nums">{fmtKm(r.len)}</strong></div></li>
      </ol>
      <Redup className="mb-3 mt-1">{L('Ketuk satu langkah untuk melihat bagian jalannya di peta.', 'Tap a step to see that stretch on the map.')}</Redup>
    </Lipat>);
}

const BadLine = ({ r }) => (r.bad.length ? <p className="mt-1 text-[13px] text-redup">{L('Melewati ruas di atas ambang', 'Passes roads above threshold')}: {r.bad.slice(0, 2).map(b => (b[0] || tanpaNama()) + ' (ISPU ' + b[1] + ')').join(', ')}</p> : null);
const KV = ({ r }) => {
  const sel = (lab, v) => <span className="min-w-0 text-[11.5px] leading-tight text-redup">{lab}<strong className="mt-0.5 block font-angka text-base font-bold text-tinta">{v}</strong></span>;
  return <div className="mt-2 grid grid-cols-4 gap-1.5">{sel(L('Jarak', 'Distance'), fmtKm(r.len))}{sel(L('Waktu', 'Time'), `${Math.round(r.dur)} ${mnt()}`)}{sel(L('Dosis PM2.5', 'PM2.5 dose'), `${fmtN(r.dose, 1)} µg`)}{sel(L('Udara baik', 'Good air'), `${Math.round(r.baik * 100)}%`)}</div>;
};

function Seg({ k, v, label, ikon }) {
  const P = useApp(s => s.plan), aturPlan = useApp(s => s.aturPlan);
  return <SegTombol onClick={() => aturPlan(k, v)} aktif={P[k] === v}>{ikon}{label}</SegTombol>;
}

export default function Rute() {
  const s = useApp(), P = s.plan;
  useApp(x => x.dataVer);
  const [cari, setCari] = useState(null);
  useEffect(() => { setCari(null); }, [P.start]);
  const kepala = (<>
    <Judul>{L('Rencanakan olahraga', 'Plan your workout')}</Judul>
    <Segmen label={L('Jenis olahraga', 'Sport')}>{Object.keys(SPORT).map(k => <Seg key={k} k="sport" v={k} label={sportName(k)} ikon={<IkonSport k={k} />} />)}</Segmen>
    <Segmen label={L('Cara membuat rute', 'How to make a route')} className="mt-2">
      <SegTombol onClick={() => s.aturRmode('rek')} aktif={s.rmode === 'rek'}>{L('Rekomendasi', 'Suggestions')}</SegTombol>
      <SegTombol onClick={() => s.aturRmode('sendiri')} aktif={s.rmode === 'sendiri'}>{L('Buat sendiri di peta', 'Draw on the map')}</SegTombol></Segmen>
  </>);
  const intens = (<>
    <Label>{L('Intensitas', 'Intensity')}</Label>
    <Segmen label={L('Intensitas', 'Intensity')}>{['santai', 'sedang', 'berat'].map(k => <Seg key={k} k="intens" v={k} label={intName(k)} />)}</Segmen>
    <Redup className="mt-1.5">{L(...INT_TXT[P.intens])} {L(`Perkiraan ${fmtN(vNow(P) * 3.6, 1)} km/jam, denyut ${Math.round(hrTarget(s.prof, P.intens))} bpm.`, `About ${fmtN(vNow(P) * 3.6, 1)} km/h, heart rate ${Math.round(hrTarget(s.prof, P.intens))} bpm.`)}</Redup>
  </>);
  const gpsOk = s.gps && s.gpsStatus === 'ok';

  if (s.rmode === 'rek') {
    const a = alamat(P.start, s.namaTitik), nmStart = namaLokasi(s, P.start, alamat);
    const rencanakan = () => { s.rencanakan(); setTimeout(() => document.getElementById('hasil-rute')?.scrollIntoView({ block: 'start' }), 0); };
    return (<DuaKolom>
      <div>
        {kepala}<GpsBar />
        <Label htmlFor="st">{L('Titik start', 'Start point')}</Label>
        <div className="grid grid-cols-[1fr_auto_auto] gap-1.5"><input type="search" id="st" list="titik-list" className={kelasMasukan} value={cari ?? nmStart} autoComplete="off" placeholder={L('Cari desa, jalan, sekolah, taman, atau tempat lain', 'Search a village, street, school, park, or place')}
          onChange={e => setCari(e.target.value)} onBlur={() => { if (cari != null) { s.cariStart(cari.trim()); setCari(null); } }} onKeyDown={e => { if (e.key === 'Enter') { s.cariStart((cari ?? '').trim()); setCari(null); } }} />
          <TombolHantu className="w-11 px-0 text-gps" onClick={() => s.deteksiLokasi(true)} aria-label={L('Pakai lokasi saya sebagai start', 'Use my location as the start')} title={L('Pakai lokasi saya sebagai start', 'Use my location as the start')}><IkonGps /></TombolHantu>
          <TombolHantu onClick={() => kendali.fokusNode(P.start)}>{L('Lihat di peta', 'Show on map')}</TombolHantu></div>
        <Alamat judul={L('Start di', 'Start at')} a={a}><AsalStart n={P.start} /></Alamat>
        <GmLink href={gmTitik(P.start)}>{L('Lihat start di Google Maps', 'See the start in Google Maps')}</GmLink>
        <Redup>{L('Ketuk peta atau geser penanda S untuk memindahkan start.', 'Tap the map or drag the S marker to move the start.')}</Redup>
        <Label htmlFor="dist">{L('Target jarak', 'Target distance')} <b className="font-angka text-base font-bold text-tinta">{fmtN(P.dist, 1)} km</b></Label>
        <input type="range" id="dist" className="h-8 w-full" min="1" max="21" step="0.5" value={P.dist} onChange={e => s.aturJarak(+e.target.value)} onPointerUp={s.jarakSelesai} onKeyUp={s.jarakSelesai} />
        {intens}
        <Tombol id="rencanakan" onClick={rencanakan}>{L('Tampilkan rekomendasi rute', 'Show route suggestions')} {hhmm(s.t)}</Tombol>
      </div>
      <div className="mt-6 empty:hidden sempit:md:mt-0">
        {s.cands.length > 0 ? (<>
          <Judul id="hasil-rute" className="scroll-mt-3 lebar:scroll-mt-[72px]">{L(`${s.cands.length} rekomendasi untuk ${fmtN(P.dist, 1)} km, ${intName(P.intens).toLowerCase()}`, `${s.cands.length} suggestions for ${fmtN(P.dist, 1)} km, ${intName(P.intens).toLowerCase()}`)}</Judul>
          {s.cands.length < 5 && <Redup>{L(`Jaringan jalan di sekitar titik ini terbatas, jadi hanya ada ${s.cands.length} rute yang cukup berbeda. Pindahkan start ke jalan yang lebih ramai cabang atau buat rute sendiri di peta.`, `The road network around this point is sparse, so only ${s.cands.length} distinct routes were found. Move the start to a better-connected road or draw your own route.`)}</Redup>}
          <div className="grid gap-2">{s.cands.map((r, i) => (
            <button key={i} data-kandidat={i} onClick={() => s.pilihKandidat(i)} aria-pressed={i === s.sel}
              className="block w-full rounded-2xl border-2 border-transparent bg-panel px-3.5 py-3 text-left text-[15px] transition-colors hover:border-garis aria-pressed:border-rute aria-pressed:bg-dasar aria-pressed:shadow-md">
              <div className="flex items-center justify-between gap-2"><b className="font-angka text-lg font-bold leading-tight">{i + 1}. {namaRute(r.type)}</b><Badge v={r.max} /></div>
              {r.tags.length > 0 && <div className="mt-1 flex flex-wrap gap-1">{r.tags.map((t, j) => <span key={j} className="rounded-full bg-teal/10 px-2 text-xs font-semibold leading-5 text-teal">{tagTxt(t)}</span>)}</div>}
              <KV r={r} /><p className="mt-1.5 text-[13px] leading-snug text-redup">{lewat(r)}</p><BadLine r={r} /></button>))}</div>
          <DetailJalan r={s.cands[s.sel]} judul={L(`Detail jalan rute ${s.sel + 1}`, `Directions for route ${s.sel + 1}`)} />
          <GmRute r={s.cands[s.sel]} i={s.sel + 1} sport={P.sport} />
          <Tombol go id="mulai-rute" onClick={() => s.mulaiRute(s.cands[s.sel])}>{L(`Mulai rute ${s.sel + 1}`, `Start route ${s.sel + 1}`)}</Tombol>
          <TombolHantu lebar onClick={s.sesuaikan}>{L(`Sesuaikan rute ${s.sel + 1} di peta`, `Adjust route ${s.sel + 1} on the map`)}</TombolHantu>
        </>) : (s.planned && <Redup>{L('Tidak ada rute yang mendekati target dari titik ini. Ubah target jarak atau pindahkan start ke jalan yang lebih ramai cabang.', 'No route comes close to the target from this point. Change the target distance or move the start to a better-connected road.')}</Redup>)}
      </div>
    </DuaKolom>);
  }

  const c = s.cust;
  if (c.pts.length >= 2 && c.key !== G.fieldKey) setTimeout(s.custSegarkan, 0);
  const r = c.route, k = c.pts.length, loop = k >= 2 && c.pts[k - 1] === c.pts[0];
  const lab = i => (i === 0 ? (loop ? 'SF' : 'S') : (i === k - 1 ? 'F' : String(i))), col = i => (i === 0 ? '#0e5a61' : (i === k - 1 ? '#142024' : '#5b6b6e'));
  const hint = (k === 0 ? L('Ketuk peta atau ikon tempat (taman, sekolah, kantor, dll.) untuk menaruh titik start.', 'Tap the map or a place icon (park, school, office, etc.) to set the start.')
    : k === 1 ? L('Ketuk lagi untuk checkpoint atau finish. Titik terakhir menjadi finish.', 'Tap again for a checkpoint or the finish. The last point is the finish.')
      : L('Ketuk peta atau ikon tempat untuk menambah checkpoint; geser penanda untuk mengubah titik.', 'Tap the map or a place icon to add a checkpoint; drag a marker to move it.')) + ' ' + L('Perbesar peta untuk melihat nama jalan, nomor jalan, dan gang.', 'Zoom in to see street names, numbers, and alleys.');
  const dev = r ? r.len / 1000 - P.dist : 0;
  return (<DuaKolom>
    <div>
      {kepala}<GpsBar />
      <p id="petunjuk" className="mt-2.5 rounded-xl border border-dashed border-teal/50 px-3 py-2 text-sm text-redup">{hint}</p>
      {k === 0 && gpsOk && <TombolHantu lebar onClick={s.gpsCustom}><IkonGps />{L('Start dari lokasi saya', 'Start from my location')}</TombolHantu>}
      {r && <>
        <Metrik className="mt-2.5"><Sel besar label={L('Jarak total', 'Total distance')} nilai={fmtKm(r.len)} />
          <Sel label={L('Waktu', 'Time')} nilai={`${Math.round(r.dur)} ${mnt()}`} /><Sel label={L('Dosis PM2.5', 'PM2.5 dose')} nilai={`${fmtN(r.dose, 1)} µg`} />
          <Sel label={L('ISPU maks', 'Max ISPU')} nilai={r.max} warna={colorOf(r.max)} /></Metrik>
        <Redup className="mt-1.5">{L(`Target ${fmtN(P.dist, 1)} km: ${Math.abs(dev) < 0.05 ? 'pas' : (dev > 0 ? 'lebih ' : 'kurang ') + fmtN(Math.abs(dev), 2) + ' km'}.${loop ? ' Rute kembali ke start.' : ''}`, `Target ${fmtN(P.dist, 1)} km: ${Math.abs(dev) < 0.05 ? 'on target' : fmtN(Math.abs(dev), 2) + ' km ' + (dev > 0 ? 'over' : 'short')}.${loop ? ' The route returns to the start.' : ''}`)}</Redup>
        <BadLine r={r} /></>}
      {k > 0 && <ol id="titik-rute" className="mt-3 grid gap-2.5">
        {c.pts.map((p, i) => {
          if (loop && i === k - 1) return null;
          const a = alamat(p, s.namaTitik);
          return (<li key={i} className="grid grid-cols-[28px_1fr_auto] items-start gap-2.5 text-sm"><Bulat warna={col(i)}>{lab(i)}</Bulat>
            <span className="flex min-w-0 flex-col"><span className="text-[13px] text-redup">{i === 0 ? 'Start' : i === k - 1 ? 'Finish' : 'Checkpoint ' + i}</span>{i === 0 && <AsalStart n={p} />}<TempatPatokan a={a} /><b className="font-semibold">{a.label}</b><TagJalan J={a.J} /><span className="text-[13px] text-redup">{a.desa}</span></span>
            <strong className="whitespace-nowrap text-[13px] font-semibold tabular-nums">{i === 0 ? '' : r ? '+' + fmtKm(r.legs[i - 1].len) : ''}</strong></li>);
        })}
        {loop && <li className="grid grid-cols-[28px_1fr_auto] items-center gap-2.5 text-sm"><Bulat warna="#0e5a61">SF</Bulat><span>{L('Finish di start', 'Finish at the start')}</span><strong className="whitespace-nowrap text-[13px] font-semibold tabular-nums">{r ? '+' + fmtKm(r.legs[k - 2].len) : ''}</strong></li>}
      </ol>}
      <Kendali>{k >= 2 && !loop && <TombolHantu onClick={s.custLoop}>{L('Finish di start', 'Finish at the start')}</TombolHantu>}
        {k > 0 && <><TombolHantu onClick={s.custUndo}>{L('Hapus titik terakhir', 'Remove last point')}</TombolHantu><TombolHantu onClick={s.custHapus}>{L('Hapus semua', 'Clear all')}</TombolHantu></>}</Kendali>
    </div>
    <div className="mt-2 sempit:md:mt-0">
      {r && <><DetailJalan r={r} judul={L('Detail jalan', 'Directions')} /><GmRute r={r} sport={P.sport} /></>}
      <Sakelar label={L('Antar titik lewat jalan paling bersih', 'Connect points via the cleanest roads')} sub={L('Mati: jalur terpendek antar titik', 'Off: shortest path between points')} checked={c.clean} onChange={s.custBersih} />
      {intens}
      {r && <Tombol go id="mulai-rute" onClick={() => s.mulaiRute(r)}>{L('Mulai rute ini', 'Start this route')}</Tombol>}
    </div>
  </DuaKolom>);
}
