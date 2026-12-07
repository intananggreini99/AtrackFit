// Tab Aktivitas: olahraga yang sedang berjalan (navigasi, metrik, peringatan, pengalihan) dan ringkasan setelah selesai.
import { useState } from 'react';
import { segAir } from '../lib/data';
import { SPD, SPORT, sportName, thr } from '../lib/fisiologi';
import { fmtKm, fmtM, fmtN, fmtPace, hhmm, mnt } from '../lib/format';
import { L, val } from '../lib/i18n';
import { colorOf } from '../lib/ispu';
import { aksiKe, labelJalan, steps } from '../lib/jalan';
import { useApp } from '../store';
import { Chip, DuaKolom, Judul, Kartu, Kendali, Metrik, Redup, Sel, Tombol, TombolHantu } from '../komponen/Ui';

function Navi({ T }) {
  const st = steps(T.r); let k = 0; while (k + 1 < st.length && st[k + 1].d0 <= T.pos) k++;
  const cur = st[k], nx = st[k + 1], Lt = T.poly.cum[T.poly.cum.length - 1];
  return (<div id="navi" className="mt-2.5 grid gap-2 sempit:sm:grid-cols-2">
    <div className="rounded-xl bg-panel px-3 py-2.5"><span className="block text-xs text-redup">{L('Sekarang di', 'Now on')}</span><b className="font-angka text-lg font-bold leading-tight">{labelJalan(cur.J)}</b></div>
    <div className="rounded-xl bg-teal px-3 py-2.5 text-teal-isi"><span className="block text-xs opacity-80">{L('Berikutnya', 'Next')}</span><b className="font-angka text-lg font-bold leading-tight">{nx ? L(`${aksiKe(nx.act)} ${labelJalan(nx.J)}, ${fmtM(Math.max(0, nx.d0 - T.pos))} lagi`, `${aksiKe(nx.act)} ${labelJalan(nx.J)} in ${fmtM(Math.max(0, nx.d0 - T.pos))}`) : L(`Finish, ${fmtM(Math.max(0, Lt - T.pos))} lagi`, `Finish in ${fmtM(Math.max(0, Lt - T.pos))}`)}</b></div>
  </div>);
}
const Log = ({ T }) => (
  <ol id="log" className="mt-1 grid gap-1.5 text-sm leading-snug">{T.log.map((l, i) => <li key={i} className="grid grid-cols-[44px_1fr] gap-2 rounded-lg bg-panel px-3 py-2"><b className="font-angka font-bold tabular-nums">{hhmm(l.t)}</b><span>{val(l.txt)}</span></li>)}</ol>);

export default function Aktivitas() {
  const s = useApp(), T = s.T;
  const [terkirim, setTerkirim] = useState(false);
  if (!T) return (<div className="max-w-xl">
    <Judul>{L('Belum ada aktivitas', 'No activity yet')}</Judul>
    <Redup>{L('Di tab Rute, pilih salah satu dari 5–7 rekomendasi atau buat rute sendiri di peta, lalu tekan Mulai. Selama olahraga, AtrackFit memantau udara 500 m di depan dan mengubah rute bila perlu.', 'In the Route tab, pick one of the 5–7 suggestions or draw your own route on the map, then press Start. While you exercise, AtrackFit watches the air 500 m ahead and reroutes when needed.')}</Redup>
    <Tombol onClick={() => s.setTab('rute')}>{L('Buka tab Rute', 'Open the Route tab')}</Tombol>
    <TombolHantu lebar onClick={() => s.setTab('riwayat')}>{L('Lihat riwayat dan progres', 'See history and progress')}</TombolHantu>
  </div>);
  if (T.done) return (<DuaKolom>
    <div>
      <Judul>{L(`Ringkasan ${sportName(T.sport).toLowerCase()}`, `${sportName(T.sport)} summary`)}</Judul>
      <Metrik id="ringkasan"><Sel besar label={L('Dosis PM2.5 terhirup', 'PM2.5 dose inhaled')} nilai={`${fmtN(T.dose, 1)} µg`} />
        <Sel label={L('Jarak', 'Distance')} nilai={fmtKm(T.pos)} /><Sel label={L('Durasi', 'Time')} nilai={`${Math.round(s.t - T.t0)} ${mnt()}`} />
        <Sel label={L('Pengalihan', 'Reroutes')} nilai={T.reroute} /></Metrik>
      <Kartu>{L(`Perkiraan dosis rute awal ${fmtN(T.dPlan, 1)} µg.`, `Estimated dose for the original route ${fmtN(T.dPlan, 1)} µg.`)}
        {T.saved > 0 && <> {L('Pengalihan rute menghindari sekitar', 'Rerouting avoided about')} <b>{fmtN(T.saved, 1)} µg</b> PM2.5.</>}{' '}
        {L(`Waktu di ruas di atas ambang: ${fmtN(T.above, 1)} menit. ISPU tertinggi di depan: ${T.maxI}.`, `Time on roads above threshold: ${fmtN(T.above, 1)} min. Highest ISPU ahead: ${T.maxI}.`)}
        {s.api && T.hid && <> {L('Sesi tersimpan di server AtrackFit.', 'Session saved to the AtrackFit server.')}</>}</Kartu>
      {T.hid && <Tombol onClick={() => s.bukaSesi(T.hid)}>{L('Lihat di riwayat', 'View in history')}</Tombol>}
      <Kendali><TombolHantu disabled={terkirim} onClick={() => setTerkirim(true)}>{terkirim ? (s.prof.strava ? L('Terkirim ke Strava (simulasi)', 'Sent to Strava (simulated)') : L('Tersimpan (simulasi)', 'Saved (simulated)')) : (s.prof.strava ? L('Kirim ke Strava', 'Send to Strava') : L('Simpan ke Health Connect', 'Save to Health Connect'))}</TombolHantu>
        <TombolHantu onClick={s.olahragaLagi}>{L('Olahraga lagi', 'Exercise again')}</TombolHantu></Kendali>
    </div>
    <div className="mt-6 sempit:md:mt-0"><Judul>{L('Catatan', 'Log')}</Judul><Log T={T} /></div>
  </DuaKolom>);
  const el = (s.t - T.t0) * 60, v = SPORT[T.sport].v * SPD[T.intens], sg = T.r.segs[T.si] ?? T.r.segs[0], a = segAir(sg, s.t), sepeda = T.sport === 'bersepeda';
  return (<DuaKolom>
    <div>
      <div className="flex items-start justify-between gap-3"><Judul className="mb-0">{L(`${sportName(T.sport)} sedang berjalan`, `${sportName(T.sport)} in progress`)}</Judul><Chip id="simclock" className="font-angka text-sm font-semibold text-tinta">{hhmm(s.t)}</Chip></div>
      <Redup className="mt-1">{L(`Memantau ISPU ruas 500 m di depan tiap 30 detik. Ambang profil: ISPU ${thr(s.prof).warn}.`, `Checking ISPU on the next 500 m every 30 seconds. Profile threshold: ISPU ${thr(s.prof).warn}.`)}</Redup>
      <Navi T={T} />
      <Metrik id="live" className="mt-2.5">
        <Sel besar label={L('Dosis PM2.5', 'PM2.5 dose')} nilai={`${fmtN(T.dose, 1)} µg`} />
        <Sel label={L('Durasi', 'Time')} nilai={`${String(Math.floor(el / 60)).padStart(2, '0')}:${String(Math.floor(el % 60)).padStart(2, '0')}`} />
        <Sel label={L('Jarak', 'Distance')} nilai={fmtKm(T.pos)} />
        <Sel label={sepeda ? L('Kecepatan', 'Speed') : 'Pace'} nilai={sepeda ? fmtN(v, 1) + ' ' + L('km/j', 'km/h') : fmtPace(60 / v)} />
        <Sel label={L('Detak jantung', 'Heart rate')} nilai={`${Math.round(T.hr)} bpm`} />
        <Sel label={L('PM2.5 di sini', 'PM2.5 here')} nilai={`${fmtN(a.pm25, 0)} µg/m³`} />
        <Sel label="ISPU" nilai={a.ispu} warna={colorOf(a.ispu)} />
      </Metrik>
      <Kendali><TombolHantu onClick={s.jeda}>{T.paused ? L('Lanjutkan', 'Resume') : L('Jeda', 'Pause')}</TombolHantu><TombolHantu onClick={s.selesai}>{L('Selesai', 'Finish')}</TombolHantu>
        <select id="spd" aria-label={L('Kecepatan simulasi', 'Simulation speed')} className="min-h-11 rounded-xl border border-garis bg-dasar px-2 text-sm font-semibold" value={s.speed} onChange={e => s.aturKecepatan(+e.target.value)}>
          {[1, 10, 30, 60].map(x => <option key={x} value={x}>{L('Simulasi', 'Simulation')} {x}×</option>)}</select></Kendali>
      <Tombol go id="lonjakan" onClick={s.lonjakan}>{L('Demo: munculkan lonjakan polusi di depan', 'Demo: create a pollution spike ahead')}</Tombol>
    </div>
    <div className="mt-6 sempit:md:mt-0"><Judul>{L('Peringatan dan pengalihan', 'Alerts and reroutes')}</Judul><Log T={T} /></div>
  </DuaKolom>);
}
