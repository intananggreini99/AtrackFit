// Tab Riwayat: progres mingguan dan bulanan, grafik jarak, tren 8 minggu, kalender, daftar sesi, detail sesi (split per km).
import { Fragment } from 'react';
import { G } from '../lib/data';
import { SPORT, sportName } from '../lib/fisiologi';
import { addDays, fmtDur, fmtJam, fmtKm, fmtN, fmtPace, fmtTgl, hariSaja, hhmm, kmh, menitHari, mnt, rentang, senin } from '../lib/format';
import { L } from '../lib/i18n';
import { catIdx, catName, colorOf, ispu } from '../lib/ispu';
import { alamat } from '../lib/jalan';
import { dalam, harian, hematOf, histRoute, judulSesi, minOff, nSesi, nowDate, periode, ringkas } from '../lib/riwayat';
import { useApp } from '../store';
import { IkonKanan, IkonKiri, IkonSport } from '../komponen/Ikon';
import { Alamat, BadgePM, Catatan, DuaKolom, GmRute, Judul, Kartu, Metrik, Redup, SegTombol, Segmen, Sel, TautanTeks, Tombol, cx } from '../komponen/Ui';

const kecepatanTxt = (sp, v) => (sp === 'bersepeda' ? `${fmtN(v, 1)} ${kmh()}` : `${fmtPace(60 / v)} /km`);
const posTip = (i, n) => (i < 2 ? 'tl' : i > n - 3 ? 'tr' : '');
const RUANG_LABEL = 20;   // px di atas batang tertinggi untuk label angka
const labelBatang = 'absolute left-1/2 -translate-x-1/2 whitespace-nowrap font-angka text-xs font-bold not-italic text-tinta';

function GrafikMinggu({ p, list, t }) {
  const today = hariSaja(nowDate(t));
  const hari = Array.from({ length: 7 }, (_, i) => { const d = addDays(p.a, i), x = harian(list, d); return { d, km: x.reduce((q, h) => q + h.jarak / 1000, 0), n: x.length, fut: d > today, now: +d === +today }; });
  const mx = Math.max(1, ...hari.map(h => h.km)), iMax = hari.findIndex(h => h.km === mx && h.km > 0);
  return (<div id="grafik-minggu" role="img" aria-label={L('Jarak per hari dalam minggu ini; rincian ada di daftar aktivitas di bawah', 'Distance per day this week; details are in the activity list below')}>
    <div className="flex h-36 items-end gap-2 border-b border-garis md:h-40" style={{ paddingTop: RUANG_LABEL }}>{hari.map((h, i) => (
      <div key={i} tabIndex={0} className={cx('relative flex h-full flex-1 items-end justify-center rounded-t-md outline-none hover:bg-panel focus-visible:bg-panel', posTip(i, 7))}
        data-tip={`${fmtTgl(h.d, { weekday: 'long', day: 'numeric', month: 'short' })}\n${h.fut ? L('Belum terjadi', 'Upcoming') : h.n ? `${nSesi(h.n)}, ${fmtKm(h.km * 1000)}` : L('Istirahat', 'Rest day')}`}>
        {h.km ? <>{i === iMax && <em className={labelBatang} style={{ bottom: `calc(${(h.km / mx * 100).toFixed(1)}% + 3px)` }}>{fmtN(h.km, 1)} km</em>}<i className="block w-full max-w-9 rounded-t-[4px] bg-teal" style={{ height: `${(h.km / mx * 100).toFixed(1)}%` }} /></>
          : (h.fut ? null : <i className="mb-px block h-[3px] w-full max-w-9 rounded-full bg-garis" />)}
      </div>))}</div>
    <div className="mt-1 grid grid-cols-7 gap-2 text-center text-xs leading-tight text-redup">{hari.map((h, i) => <span key={i} className={h.now ? 'font-bold text-tinta' : ''}>{fmtTgl(h.d, { weekday: 'short' })}<br />{h.d.getDate()}</span>)}</div>
  </div>);
}

function GrafikTren({ off }) {
  const s = useApp(), tg = s.prof.target;
  const W = Array.from({ length: 8 }, (_, i) => { const o = off - 7 + i, p = periode('minggu', o, s.t), x = G.H.filter(h => dalam(h, p, s.hist.sport, s.t)); return { o, p, km: x.reduce((q, h) => q + h.jarak / 1000, 0), n: x.length }; });
  const mx = Math.max(tg * 1.15, ...W.map(w => w.km), 1);
  return (<>
    <div id="grafik-tren">
      <div className="relative flex h-32 items-end gap-2 border-b border-garis md:h-36" style={{ paddingTop: RUANG_LABEL }}>
        {W.map((w, i) => (
          <button key={i} onClick={() => s.histAtur({ mode: 'minggu', off: w.o })} aria-pressed={w.o === off} className={cx('group relative flex h-full flex-1 items-end justify-center rounded-t-md outline-none hover:bg-panel focus-visible:bg-panel', posTip(i, 8))}
            data-tip={`${rentang(w.p.a, addDays(w.p.b, -1))}\n${fmtKm(w.km * 1000)}, ${nSesi(w.n)}`} aria-label={`${rentang(w.p.a, addDays(w.p.b, -1))}: ${fmtKm(w.km * 1000)}`}>
            {w.o === off && w.km > 0 && <em className={labelBatang} style={{ bottom: `calc(${(w.km / mx * 100).toFixed(1)}% + 3px)` }}>{fmtN(w.km, 1)}</em>}
            <i className="block w-full max-w-8 rounded-t-[4px] bg-teal/35 group-aria-pressed:bg-teal" style={{ height: `${Math.max(w.km ? 2 : 0, w.km / mx * 100).toFixed(1)}%` }} /></button>))}
        <div className="pointer-events-none absolute inset-x-0 border-t-2 border-dashed border-rute" style={{ bottom: `calc((100% - ${RUANG_LABEL}px) * ${(tg / mx).toFixed(3)})` }} /></div>
      <div className="mt-1 grid grid-cols-8 gap-2 text-center text-xs tabular-nums text-redup">{W.map((w, i) => <span key={i} className={w.o === off ? 'font-bold text-tinta' : ''}>{fmtTgl(w.p.a, { day: 'numeric', month: 'numeric' })}</span>)}</div></div>
    <Redup className="mt-1.5">{L(`Jarak per minggu; ketuk batang untuk membuka minggu itu. Garis putus oranye: target ${fmtN(tg, 0)} km per minggu.`, `Distance per week; tap a bar to open that week. Dashed orange line: goal of ${fmtN(tg, 0)} km per week.`)}</Redup>
  </>);
}

// tingkat warna kalender: satu warna (teal), makin pekat makin jauh
const TINGKAT = { '': 'bg-panel text-redup', s1: 'bg-teal/20', s2: 'bg-teal/45', s3: 'bg-teal/75 text-teal-isi', s4: 'bg-teal text-teal-isi' };

function Kalender({ p, list, t }) {
  const today = hariSaja(nowDate(t)), lead = (p.a.getDay() + 6) % 7, sel = [];
  for (let k = 1; k <= p.n; k++) {
    const d = new Date(p.a.getFullYear(), p.a.getMonth(), k), x = harian(list, d), km = x.reduce((q, h) => q + h.jarak / 1000, 0), col = (lead + k - 1) % 7;
    const st = !km ? '' : km < 3 ? 's1' : km < 6 ? 's2' : km < 9 ? 's3' : 's4', fut = d > today;
    sel.push(<div key={k} data-d={k} tabIndex={0}
      className={cx('relative grid aspect-square place-items-center rounded-lg text-sm font-semibold tabular-nums outline-none', TINGKAT[st], +d === +today && 'ring-2 ring-rute', fut && 'opacity-40', col < 2 ? 'tl' : col > 4 ? 'tr' : '')}
      data-tip={`${fmtTgl(d, { weekday: 'long', day: 'numeric', month: 'short' })}\n${fut ? L('Belum terjadi', 'Upcoming') : x.length ? `${nSesi(x.length)}, ${fmtKm(km * 1000)}` : L('Istirahat', 'Rest day')}`}>{k}</div>);
  }
  const kotak = c => <i className={cx('inline-block size-3.5 rounded-[3px]', TINGKAT[c], c === '' && 'border border-garis')} />;
  return (<div className="max-w-md">
    <div id="kalender" className="grid grid-cols-7 gap-1" role="img" aria-label={L('Kalender jarak harian; rincian ada di daftar aktivitas di bawah', 'Calendar of daily distance; details are in the activity list below')}>
      {Array.from({ length: 7 }, (_, i) => <span key={'h' + i} className="pb-1 text-center text-xs text-redup">{fmtTgl(addDays(senin(p.a), i), { weekday: 'short' })}</span>)}
      {Array.from({ length: lead }, (_, i) => <span key={'k' + i} />)}{sel}</div>
    <div className="mt-2 flex flex-wrap items-center gap-1.5 text-xs text-redup"><span className="mr-1">{L('Jarak per hari', 'Distance per day')}</span>{kotak('')}0{kotak('s1')}&lt;3{kotak('s2')}3–6{kotak('s3')}6–9{kotak('s4')}9+ km</div>
  </div>);
}

function ItemSesi({ h }) {
  const bukaSesi = useApp(s => s.bukaSesi), v = h.jarak / 1000 / (h.durasi / 60);
  return (<button data-sesi={h.id} onClick={() => bukaSesi(h.id)} className="grid w-full grid-cols-[36px_1fr_auto] items-center gap-3 rounded-xl px-2 py-2.5 text-left transition-colors hover:bg-panel">
    <span className="grid size-9 place-items-center rounded-full bg-panel text-teal"><IkonSport k={h.jenis} /></span>
    <span className="min-w-0"><b className="block truncate font-semibold">{judulSesi(h)}</b><span className="block text-[13px] text-redup">{hhmm(menitHari(h.d))}, {fmtDur(h.durasi)}, {kecepatanTxt(h.jenis, v)}{h.demo ? L(', sesi demo', ', demo session') : ''}</span></span>
    <span className="flex flex-col items-end gap-1"><strong className="whitespace-nowrap font-angka text-base font-bold">{fmtKm(h.jarak)}</strong><BadgePM pm={h.pm25} /></span></button>);
}

function Sesi({ h }) {
  const s = useApp(), a = alamat(h.n0, s.namaTitik), loop = h.n0 === h.n1, b = loop ? null : alamat(h.n1, s.namaTitik), v = h.jarak / 1000 / (h.durasi / 60), isp = ispu('pm25', h.pm25), t0 = menitHari(h.d), hm = hematOf(h), sepeda = h.jenis === 'bersepeda';
  const udara = h.demo
    ? L(`Perkiraan dosis rute awal ${fmtN(h.dosis_pilih, 1)} µg.${h.alih > 0 ? ` ${h.reroute} pengalihan rute menghindari sekitar ${fmtN(h.alih, 1)} µg.` : ''} Waktu di ruas di atas ambang ${fmtN(h.atas, 1)} menit.`, `Estimated dose for the original route ${fmtN(h.dosis_pilih, 1)} µg.${h.alih > 0 ? ` ${h.reroute} reroute${h.reroute === 1 ? '' : 's'} avoided about ${fmtN(h.alih, 1)} µg.` : ''} Time on roads above threshold ${fmtN(h.atas, 1)} min.`)
    : L(`AtrackFit memberi ${h.kandidat} pilihan rute. Rute yang dipakai diperkirakan ${fmtN(h.dosis_pilih, 1)} µg, rute terpendek ${fmtN(h.dosis_terpendek, 1)} µg${hm > 0.05 ? `: hemat ${fmtN(hm, 1)} µg (${fmtN(100 * hm / h.dosis_terpendek, 0)}%)` : ', jadi sama bersihnya'}. Waktu di ruas di atas ambang ${fmtN(h.atas, 1)} menit.`, `AtrackFit offered ${h.kandidat} route options. The route used was estimated at ${fmtN(h.dosis_pilih, 1)} µg versus ${fmtN(h.dosis_terpendek, 1)} µg for the shortest${hm > 0.05 ? `: ${fmtN(hm, 1)} µg less (${fmtN(100 * hm / h.dosis_terpendek, 0)}%)` : ', so equally clean'}. Time on roads above threshold ${fmtN(h.atas, 1)} min.`);
  return (<>
    <TautanTeks id="kembali" className="inline-flex items-center gap-1 no-underline" onClick={() => s.histAtur({ sel: null })}><IkonKiri />{L('Kembali ke riwayat', 'Back to history')}</TautanTeks>
    <DuaKolom>
      <div>
        <Judul className="mt-1">{judulSesi(h)}</Judul>
        <Redup>{fmtTgl(h.d, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}, {hhmm(t0)}–{hhmm(t0 + h.durasi)}{h.demo ? L(', sesi demo', ', demo session') : ''}</Redup>
        <div className="mt-1 grid gap-x-4 sm:grid-cols-2 lebar:grid-cols-1">
          <Alamat judul={loop ? L('Start dan finish di', 'Start and finish at') : L('Start di', 'Start at')} a={{ ...a, J: null }} />
          {b && <Alamat judul={L('Finish di', 'Finish at')} a={{ ...b, J: null }} />}</div>
        <Metrik id="metrik-sesi" className="mt-2.5"><Sel besar label={L('Jarak', 'Distance')} nilai={fmtKm(h.jarak)} />
          <Sel label={L('Durasi', 'Time')} nilai={fmtDur(h.durasi)} /><Sel label={sepeda ? `${L('Kecepatan', 'Speed')} (${kmh()})` : 'Pace /km'} nilai={sepeda ? fmtN(v, 1) : fmtPace(60 / v)} />
          <Sel label={L('Detak jantung', 'Heart rate')} nilai={`${h.hr} bpm`} /><Sel label={L('Dosis PM2.5', 'PM2.5 dose')} nilai={`${fmtN(h.dosis, 1)} µg`} />
          <Sel label={L('PM2.5 rata-rata', 'Avg PM2.5')} nilai={fmtN(h.pm25, 1)} /><Sel label="ISPU" nilai={isp} warna={colorOf(isp)} /></Metrik>
        <Kartu>{udara} {L(`Detak jantung maksimum ${h.hr_maks} bpm.`, `Max heart rate ${h.hr_maks} bpm.`)}</Kartu>
        <Redup className="mt-1.5">{L('Warna rute di peta: ISPU indikatif tiap ruas saat sesi berlangsung.', 'Route colours on the map: indicative ISPU on each road during the session.')}</Redup>
      </div>
      <div className="mt-6 sempit:md:mt-0">
        {h.split && h.split.length > 0 && <><Judul>{L('Split per km', 'Splits per km')}</Judul>
          <table id="split" className="w-full border-collapse text-sm tabular-nums">
            <thead><tr className="border-b border-garis text-left text-xs text-redup"><th className="py-1.5 font-semibold">Km</th><th className="py-1.5 font-semibold">{sepeda ? kmh() : L('Pace /km', 'Pace /km')}</th><th className="py-1.5 font-semibold">bpm</th><th className="py-1.5 font-semibold">PM2.5</th></tr></thead>
            <tbody>{h.split.map((q, i) => <tr key={i} className="border-b border-garis/60"><td className="py-1.5">{q[3] < 1000 ? fmtN((i * 1000 + q[3]) / 1000, 2) : i + 1}</td><td className="py-1.5">{sepeda ? fmtN(q[3] / 1000 / (q[0] / 60), 1) : fmtPace(q[0] / (q[3] / 1000))}</td><td className="py-1.5">{q[1]}</td>
              <td className="py-1.5"><span className="mr-1.5 inline-block size-2.5 rounded-full align-middle" style={{ background: colorOf(ispu('pm25', q[2])) }} />{fmtN(q[2], 0)}</td></tr>)}</tbody></table></>}
        {h.rating && <Redup className="mt-3">{L('Kenyamanan rute menurut pengguna', 'Route comfort rated by the user')}: <span className="text-base tracking-wider text-ts" aria-hidden="true">{'★'.repeat(h.rating)}<i className="not-italic text-garis">{'★'.repeat(5 - h.rating)}</i></span> {h.rating}/5</Redup>}
        <GmRute r={histRoute(h)} sport={h.jenis} />
        <Tombol id="ulang-sesi" onClick={s.ulangSesi}>{L('Ulangi rute ini dengan udara sekarang', 'Repeat this route with current air')}</Tombol>
        <Redup className="mt-1.5">{L('Rute dibuka di tab Rute sebagai rute buatan sendiri, lengkap dengan ISPU dan dosis saat ini; titiknya bisa digeser.', 'The route opens in the Route tab as your own route, with current ISPU and dose; its points can be dragged.')}</Redup>
      </div>
    </DuaKolom>
  </>);
}

export default function Riwayat() {
  const s = useApp(); useApp(x => x.histVer);
  if (!G.HM) return <><Judul>{L('Riwayat dan progres', 'History and progress')}</Judul><Redup>{L('Memuat riwayat…', 'Loading history…')}</Redup></>;
  const Hs = s.hist;
  if (Hs.sel) { const h = G.H.find(x => x.id === Hs.sel); if (h) return <Sesi h={h} />; }
  const mg = Hs.mode === 'minggu', p = periode(Hs.mode, Hs.off, s.t), q = periode(Hs.mode, Hs.off - 1, s.t);
  const list = G.H.filter(h => dalam(h, p, Hs.sport, s.t)), R = ringkas(list), Q = ringkas(G.H.filter(h => dalam(h, q, Hs.sport, s.t))), lo = minOff(Hs.mode, s.t);
  const judul = mg ? rentang(p.a, addDays(p.b, -1)) : fmtTgl(p.a, { month: 'long', year: 'numeric' });
  const sub = Hs.off === 0 ? (mg ? L('Minggu ini', 'This week') : L('Bulan ini', 'This month')) : Hs.off === -1 ? (mg ? L('Minggu lalu', 'Last week') : L('Bulan lalu', 'Last month')) : L(`${-Hs.off} ${mg ? 'minggu' : 'bulan'} lalu`, `${-Hs.off} ${mg ? 'weeks' : 'months'} ago`);
  const dk = R.km - Q.km, delta = Q.n || R.n ? `${dk >= 0 ? '+' : '−'}${fmtN(Math.abs(dk), 1)} km ${L('dari', 'vs')} ${mg ? L('minggu sebelumnya', 'the week before') : L('bulan sebelumnya', 'the month before')}` : '';
  const tgt = mg ? s.prof.target : s.prof.target * p.n / 7, pr = R.km / tgt, today = hariSaja(nowDate(s.t)), sisaH = Hs.off === 0 ? Math.max(0, Math.round((p.b - today) / 864e5) - 1) : 0;
  const capai = pr >= 1 ? L('Target tercapai.', 'Goal reached.') : Hs.off === 0 ? L(`Kurang ${fmtN(tgt - R.km, 1)} km, ${sisaH} hari lagi.`, `${fmtN(tgt - R.km, 1)} km to go, ${sisaH} day${sisaH === 1 ? '' : 's'} left.`) : L(`Kurang ${fmtN(tgt - R.km, 1)} km dari target.`, `${fmtN(tgt - R.km, 1)} km short of the goal.`);
  const sports = Object.keys(SPORT).filter(k => R.per[k]), mxk = Math.max(0.1, ...sports.map(k => R.per[k].km));
  const pct = R.pendek > 0 ? 100 * (R.pendek - R.pilih) / R.pendek : 0;
  const hari = new Map(); for (const h of [...list].reverse()) { const k = h.mulai.slice(0, 10); if (!hari.has(k)) hari.set(k, []); hari.get(k).push(h); }
  const isp = ispu('pm25', R.pm);
  const tombolPeriode = 'grid size-11 place-items-center rounded-xl border border-garis bg-dasar transition-colors hover:border-teal disabled:opacity-35 disabled:hover:border-garis';
  return (<>
    <Judul>{L('Riwayat dan progres', 'History and progress')}</Judul>
    <div className="grid gap-2 sempit:md:grid-cols-2 sempit:md:gap-x-6">
      <Segmen label={L('Periode', 'Period')}><SegTombol onClick={() => s.histAtur({ mode: 'minggu', off: 0 })} aktif={mg}>{L('Mingguan', 'Weekly')}</SegTombol><SegTombol onClick={() => s.histAtur({ mode: 'bulan', off: 0 })} aktif={!mg}>{L('Bulanan', 'Monthly')}</SegTombol></Segmen>
      <div id="filter-olahraga" className="flex flex-wrap items-center gap-1.5" role="group" aria-label={L('Jenis olahraga', 'Sport')}>{['semua', ...Object.keys(SPORT)].map(k => (
        <button key={k} onClick={() => s.histAtur({ sport: k })} aria-pressed={Hs.sport === k}
          className="inline-flex min-h-9 items-center gap-1.5 rounded-full border border-garis bg-dasar px-3 text-sm font-semibold text-redup transition-colors hover:border-teal aria-pressed:border-teal aria-pressed:bg-teal aria-pressed:text-teal-isi">
          {k === 'semua' ? L('Semua', 'All') : <><IkonSport k={k} className="size-4" />{sportName(k)}</>}</button>))}</div>
    </div>
    <div id="periode" className="mt-3 grid grid-cols-[44px_1fr_44px] items-center gap-2">
      <button className={tombolPeriode} onClick={s.histPrev} aria-label={mg ? L('Minggu sebelumnya', 'Previous week') : L('Bulan sebelumnya', 'Previous month')} disabled={Hs.off <= lo}><IkonKiri /></button>
      <div className="text-center"><b className="block font-angka text-lg font-bold leading-tight">{judul}</b><span className="text-[13px] text-redup">{sub}</span></div>
      <button className={tombolPeriode} onClick={s.histNext} aria-label={mg ? L('Minggu berikutnya', 'Next week') : L('Bulan berikutnya', 'Next month')} disabled={Hs.off >= 0}><IkonKanan /></button></div>
    <DuaKolom>
      <div>
        <Metrik id="metrik-periode" className="mt-3"><Sel besar label={L('Jarak total', 'Total distance')} nilai={fmtKm(R.km * 1000)} catatan={delta} />
          <Sel label={L('Sesi', 'Sessions')} nilai={R.n} /><Sel label={L('Durasi (jam)', 'Time (h:mm)')} nilai={fmtJam(R.mnt)} /><Sel label={L('Hari aktif', 'Active days')} nilai={`${R.hari.size}/${p.n}`} /></Metrik>
        <div id="progres" className="mt-3.5">
          <div className="flex items-baseline justify-between gap-2 text-sm"><span>{mg ? L('Target mingguan', 'Weekly goal') : L('Target bulanan', 'Monthly goal')} <b>{fmtN(tgt, 0)} km</b></span><b className="font-angka text-lg font-bold">{Math.round(pr * 100)}%</b></div>
          <div className="mt-1 h-2.5 overflow-hidden rounded-full bg-panel" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow={Math.min(100, Math.round(pr * 100))} aria-label={mg ? L('Target mingguan', 'Weekly goal') : L('Target bulanan', 'Monthly goal')}>
            <i className="block h-full rounded-full bg-rute transition-[width]" style={{ width: `${Math.min(100, pr * 100).toFixed(1)}%` }} /></div>
          <Redup className="mt-1">{capai}</Redup></div>
        {R.n > 0 && <><Judul>{L('Udara selama olahraga', 'Air during exercise')}</Judul>
          <Metrik><Sel label={L('Dosis PM2.5', 'PM2.5 dose')} nilai={`${fmtN(R.dosis, 0)} µg`} /><Sel label={L('PM2.5 rata-rata', 'Avg PM2.5')} nilai={fmtN(R.pm, 1)} /><Sel label={L('Di atas ambang', 'Above threshold')} nilai={`${fmtN(R.atas, 0)} ${mnt()}`} /></Metrik>
          <Kartu>{R.hemat > 0.05 ? L(`Rute pilihan AtrackFit menghindarkan sekitar ${fmtN(R.hemat, 1)} µg PM2.5 dibanding rute terpendek${pct > 0.05 ? ` (${fmtN(pct, 1)}% lebih rendah)` : ''}.`, `AtrackFit's chosen routes avoided about ${fmtN(R.hemat, 1)} µg of PM2.5 compared with the shortest routes${pct > 0.05 ? ` (${fmtN(pct, 1)}% lower)` : ''}.`) : L('Di periode ini rute yang dipakai sama bersihnya dengan rute terpendek.', 'In this period the routes used were as clean as the shortest routes.')} {L(`Rata-rata PM2.5 setara ISPU ${isp} (${catName(catIdx(isp)).toLowerCase()}).`, `Average PM2.5 equals ISPU ${isp} (${catName(catIdx(isp)).toLowerCase()}).`)}</Kartu></>}
      </div>
      <div className="mt-6 sempit:md:mt-3">
        {mg ? <><Judul>{L('Jarak per hari', 'Distance per day')}</Judul><GrafikMinggu p={p} list={list} t={s.t} /><Judul>{L('Tren 8 minggu', '8-week trend')}</Judul><GrafikTren off={Hs.off} /></>
          : <><Judul>{L('Kalender aktivitas', 'Activity calendar')}</Judul><Kalender p={p} list={list} t={s.t} /></>}
        {Hs.sport === 'semua' && sports.length > 1 && <><Judul>{L('Per jenis olahraga', 'By sport')}</Judul>
          <div id="per-olahraga" className="grid gap-2">{sports.map(k => <div key={k} className="grid grid-cols-[18px_minmax(72px,auto)_1fr] items-center gap-x-2.5 gap-y-0.5 text-sm">
            <span className="text-teal"><IkonSport k={k} /></span><span className="font-semibold">{sportName(k)}</span>
            <span className="h-2 overflow-hidden rounded-full bg-panel"><span className="block h-full rounded-full bg-teal" style={{ width: `${(R.per[k].km / mxk * 100).toFixed(1)}%` }} /></span>
            <strong className="col-start-2 col-end-4 text-[13px] font-medium text-redup">{fmtKm(R.per[k].km * 1000)}, {nSesi(R.per[k].n)}</strong></div>)}</div></>}
      </div>
    </DuaKolom>
    <Judul>{L('Aktivitas', 'Activities')} ({R.n})</Judul>
    {!list.length && <><Redup>{Hs.sport === 'semua' ? (mg ? L('Belum ada aktivitas di minggu ini.', 'No activities this week yet.') : L('Belum ada aktivitas di bulan ini.', 'No activities this month yet.')) : L(`Tidak ada sesi ${sportName(Hs.sport).toLowerCase()} di periode ini.`, `No ${sportName(Hs.sport).toLowerCase()} sessions in this period.`)}</Redup>
      {Hs.off === 0 && <Tombol className="max-w-sm" onClick={() => s.setTab('rute')}>{L('Rencanakan rute', 'Plan a route')}</Tombol>}</>}
    <div id="daftar-sesi" className="-mx-2 grid gap-x-4 sempit:md:grid-cols-2">{[...hari].map(([k, xs]) => <Fragment key={k}>
      <div className="col-span-full mx-2 mb-0.5 mt-3 border-b border-garis pb-1 text-[13px] font-semibold text-redup first:mt-0">{fmtTgl(k, { weekday: 'long', day: 'numeric', month: 'long' })}</div>{xs.map(h => <ItemSesi key={h.id} h={h} />)}</Fragment>)}</div>
    {G.H.some(h => h.demo) && <TautanTeks className="mt-2" onClick={s.hapusDemo}>{L('Hapus sesi demo dari riwayat', 'Remove demo sessions from history')}</TautanTeks>}
    <Catatan>{G.HM.pengguna ? L(`Riwayat contoh: ${G.H.filter(h => !h.demo).length} sesi pengguna ${G.HM.pengguna} dari dataset simulasi${G.HM.geser_hari ? `, digeser ${G.HM.geser_hari} hari agar sesuai jam simulasi` : ''}. Sesi yang Anda selesaikan di tab Aktivitas ikut tercatat${s.api ? ' dan tersimpan di server' : ''}.`, `Sample history: ${G.H.filter(h => !h.demo).length} sessions of user ${G.HM.pengguna} from the simulated dataset${G.HM.geser_hari ? `, shifted ${G.HM.geser_hari} days to match the simulation clock` : ''}. Sessions you finish in the Activity tab are added too${s.api ? ' and saved on the server' : ''}.`)
      : L('Sesi yang Anda selesaikan di tab Aktivitas tercatat di sini.', 'Sessions you finish in the Activity tab are listed here.')}</Catatan>
  </>);
}
