// Jendela "Tentang AtrackFit": fitur aplikasi dan sumber data (dibuka dari tombol info di kepala atau rail).
import { G } from '../lib/data';
import { fmtTgl } from '../lib/format';
import { L } from '../lib/i18n';
import { useEffect, useRef } from 'react';
import { useApp } from '../store';
import { IkonTutup } from './Ikon';

const FITUR = [
  [['Monitoring kualitas udara real-time', 'Real-time air quality monitoring'], ['ISPU indikatif tiap ruas dari estimasi pipeline Airflow, sensor terdekat, kecamatan terburuk saat ini, prediksi 30 menit, dan ISPU resmi SPKU Ngronggo (tab Udara).', 'Indicative ISPU for every road from the Airflow pipeline estimate, nearest sensors, the worst districts right now, a 30-minute forecast, and the official ISPU from the Ngronggo station (Air tab).']],
  [['Peringatan udara buruk real-time', 'Real-time poor air alerts'], ['Ruas 500 m di depan dicek tiap 30 detik terhadap ambang profil Anda (tab Aktivitas).', 'The next 500 m of road is checked every 30 seconds against your profile threshold (Activity tab).']],
  [['Rekomendasi APD', 'Protective gear advice'], ['Masker N95 dan kacamata pelindung (goggles) sesuai ISPU, polutan dominan, asap, dan intensitas.', 'N95 masks and goggles based on ISPU, dominant pollutant, smoke, and intensity.']],
  [['Rute alternatif dan rute bebas polusi', 'Alternative and pollution-free routes'], ['Terpendek, seimbang, paparan terendah, hindari kawasan polusi tinggi, dan lewat jalan lain, lengkap dengan dosis PM2.5.', 'Shortest, balanced, lowest exposure, avoiding polluted areas, or via other roads, each with its PM2.5 dose.']],
  [['Pengalihan rute otomatis', 'Automatic rerouting'], ['Rute berubah sendiri saat ruas di depan melewati ambang, bila dosis turun minimal 15% dan jarak tambah paling banyak 20%.', 'Your route changes by itself when the road ahead exceeds your threshold, if the dose drops at least 15% and the distance grows by no more than 20%.']],
  [['5–7 rekomendasi rute', '5–7 route suggestions'], ['Dari target jarak dan intensitas (santai, sedang, berat), diurutkan menurut paparan, jalan tenang, dan ketepatan jarak.', 'From a target distance and intensity (easy, moderate, hard), ranked by exposure, quiet streets, and distance match.']],
  [['Rute buatan sendiri di peta', 'Draw your own route on the map'], ['Ketuk peta untuk start, checkpoint, dan finish; jarak tiap bagian dan jarak total muncul otomatis. Rekomendasi juga bisa diubah dengan menggeser titiknya.', 'Tap the map for start, checkpoints, and finish; each leg and the total distance appear automatically. Suggestions can be adjusted by dragging their points.']],
  [['Peta Kediri yang lengkap', 'A complete map of Kediri'], ['Semua jalan dan gang Kabupaten dari OpenStreetMap (ekstrak PBF) masuk graf rute; peta menampilkan bangunan, sawah, kebun, hutan, sungai, nama dusun, nama jalan, nomor jalan, dan ikon tempat yang bisa diketuk sebagai start atau checkpoint.', 'Every Regency road and alley from OpenStreetMap (PBF extract) is in the route graph; the map shows buildings, fields, orchards, forests, rivers, hamlet names, street names and numbers, and place icons you can tap as a start or checkpoint.']],
  [['Detail wilayah', 'Area details'], ['Ketuk peta di tab Udara untuk melihat desa dan kecamatannya: kode Kemendagri, luas, jalan, tempat, dan rekap sekolah Dapodik.', 'Tap the map in the Air tab to see the village and district there: official code, area, roads, places, and the school recap from Dapodik.']],
  [['Buka di Google Maps', 'Open in Google Maps'], ['Start, lokasi, tempat, dan rute bisa dibuka di Google Maps untuk navigasi atau nama tempat yang lebih lengkap.', 'The start, your location, places, and routes open in Google Maps for navigation or fuller place names.']],
  [['Detail jalan tiap rute', 'Street-by-street directions'], ['Urutan nama jalan, nomor jalan, dan gang yang dilewati dengan arah belok dan jaraknya; saat olahraga tampil jalan sekarang dan belokan berikutnya.', 'The streets, numbers, and alleys along each route with turns and distances; during exercise you see the current street and the next turn.']],
  [['Start dari lokasi Anda', 'Start from where you are'], ['Aplikasi memakai jalan terdekat dari posisi GPS Anda sebagai titik start awal; koordinat juga bisa ditempel.', 'The app uses the road nearest your GPS position as the initial start; coordinates can also be pasted.']],
  [['Riwayat dan progres', 'History and progress'], ['Semua sesi dengan jarak, pace, detak jantung, dosis PM2.5, split per km, dan rutenya; progres mingguan dan bulanan dengan target, kalender, dan tren 8 minggu.', 'Every session with distance, pace, heart rate, PM2.5 dose, per-km splits, and its route; weekly and monthly progress with goals, a calendar, and an 8-week trend.']],
  [['Bahasa Indonesia dan Inggris', 'Indonesian and English'], ['Ganti bahasa kapan saja lewat tombol ID/EN atau di tab Profil.', 'Switch language any time with the ID/EN button or in the Profile tab.']],
];

export default function Tentang({ tutup }) {
  useApp(s => s.lang); useApp(s => s.histVer);
  const siap = useApp(s => s.siap), api = useApp(s => s.api), D = G.D, ref = useRef(null);
  useEffect(() => {
    const k = e => { if (e.key === 'Escape') tutup(); };
    document.addEventListener('keydown', k); ref.current?.focus();
    return () => document.removeEventListener('keydown', k);
  }, [tutup]);
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/45 sm:items-center sm:p-6" onClick={e => e.target === e.currentTarget && tutup()}>
      <div ref={ref} tabIndex={-1} role="dialog" aria-modal="true" aria-labelledby="judul-tentang"
        className="scroll-tipis max-h-[88dvh] w-full max-w-2xl overflow-y-auto rounded-t-3xl bg-teal px-5 pb-[max(1.5rem,env(safe-area-inset-bottom))] pt-5 text-white shadow-2xl outline-none sm:rounded-3xl sm:px-8 sm:pt-7 dark:bg-[#0c2f33]">
        <div className="flex items-start gap-3">
          <h1 id="judul-tentang" className="mr-auto font-angka text-[28px] font-bold leading-[1.05] tracking-tight text-balance sm:text-4xl">{L('Olahraga di udara yang lebih bersih, di seluruh Kediri', 'Exercise in cleaner air, all across Kediri')}</h1>
          <button onClick={tutup} className="grid size-10 shrink-0 place-items-center rounded-full bg-white/10 hover:bg-white/20" aria-label={L('Tutup', 'Close')}><IkonTutup /></button>
        </div>
        <p className="mt-3 text-[15px] text-white/75">{L('AtrackFit memantau ISPU tiap ruas jalan di Kota dan Kabupaten Kediri dari 43 sensor, memandu lari, bersepeda, atau jalan kaki secara langsung, lalu mencatat riwayat dan progres Anda.', 'AtrackFit tracks ISPU on every road in Kediri City and Regency from 43 sensors, guides your run, ride, or walk live, and keeps your history and progress.')}</p>
        <ul className="mt-5 grid gap-2.5 sm:grid-cols-2">{FITUR.map(([b, s], i) => <li key={i} className="rounded-xl bg-white/[.07] px-3 py-2.5"><b className="block font-semibold">{L(...b)}</b><span className="text-sm text-white/70">{L(...s)}</span></li>)}</ul>
        <p className="mt-5 text-[13px] leading-relaxed text-white/65">{siap ? L(`Data ${D.meta.mode === 'asli' ? 'sensor dan API asli' : 'simulasi berformat sensor'} untuk ${D.meta.hari}, ${fmtTgl(D.meta.tanggal)}: ${D.sensor.length} perangkat IoT, ISPU SPKU Ngronggo, serta PM2.5 latar dan cuaca dari API IQAir untuk ${D.cuaca.grid.length} kota, dikumpulkan, dibersihkan, dan dianalisis oleh Apache Airflow.${G.HM?.pengguna ? ` Riwayat: ${G.H.filter(h => !h.demo).length} sesi pengguna ${G.HM.pengguna}.` : ''} Aplikasi: React, TailwindCSS, MapLibre GL JS${api ? ', terhubung ke API' : ''}.`,
          `${D.meta.mode === 'asli' ? 'Real sensor and API data' : 'Simulated sensor-format data'} for ${fmtTgl(D.meta.tanggal)}: ${D.sensor.length} IoT devices, ISPU from the Ngronggo SPKU station, and background PM2.5 and weather from the IQAir API for ${D.cuaca.grid.length} cities, collected, cleaned, and analysed by Apache Airflow.${G.HM?.pengguna ? ` History: ${G.H.filter(h => !h.demo).length} sessions of user ${G.HM.pengguna}.` : ''} App: React, TailwindCSS, MapLibre GL JS${api ? ', connected to the API' : ''}.`)
          : L('Aplikasi: React, TailwindCSS, MapLibre GL JS.', 'App: React, TailwindCSS, MapLibre GL JS.')}</p>
      </div>
    </div>
  );
}
