// Tab Profil: usia, jenis kelamin, kondisi kesehatan (kelompok rentan), target mingguan, pengaturan, bahasa, tentang aplikasi.
import { fmtN } from '../lib/format';
import { hrMax, thr } from '../lib/fisiologi';
import { L, bahasa } from '../lib/i18n';
import { useApp } from '../store';
import { IkonInfo } from '../komponen/Ikon';
import { Catatan, DuaKolom, Judul, Kartu, Label, Redup, Sakelar, SegTombol, Segmen, TombolHantu, kelasMasukan } from '../komponen/Ui';

export default function Profil({ bukaTentang }) {
  const s = useApp(), p = s.prof, th = thr(p);
  const Tg = ({ k, lab, sub, kondisi }) => (
    <Sakelar label={lab} sub={sub} checked={kondisi ? p.kondisi[k] : p[k]} onChange={v => (kondisi ? s.aturKondisi(k, v) : s.aturProf(k, v))} />);
  return (<>
    <DuaKolom>
      <div>
        <Judul>{L('Profil', 'Profile')} {p.nama}</Judul>
        <div className="grid grid-cols-2 gap-2.5">
          <div><Label htmlFor="usia" className="mt-0">{L('Usia', 'Age')}</Label><input type="number" id="usia" className={kelasMasukan} min="10" max="90" defaultValue={p.usia} onBlur={e => s.aturProf('usia', Math.max(10, Math.min(90, +e.target.value || 22)))} /></div>
          <div><Label htmlFor="jk" className="mt-0">{L('Jenis kelamin', 'Sex')}</Label><select id="jk" className={kelasMasukan} value={p.jk} onChange={e => s.aturProf('jk', e.target.value)}><option value="P">{L('Perempuan', 'Female')}</option><option value="L">{L('Laki-laki', 'Male')}</option></select></div>
        </div>
        <Judul>{L('Bahasa', 'Language')}</Judul>
        <Segmen label={L('Bahasa', 'Language')}><SegTombol lang="id" onClick={() => s.setLang('id')} aktif={bahasa() === 'id'}>Bahasa Indonesia</SegTombol><SegTombol lang="en" onClick={() => s.setLang('en')} aktif={bahasa() === 'en'}>English</SegTombol></Segmen>
        <Judul>{L('Kondisi kesehatan', 'Health conditions')}</Judul>
        <Tg kondisi k="asma" lab={L('Asma', 'Asthma')} /><Tg kondisi k="jantung" lab={L('Penyakit jantung', 'Heart disease')} /><Tg kondisi k="lansia" lab={L('Usia 60 tahun ke atas', 'Aged 60 or over')} /><Tg kondisi k="hamil" lab={L('Hamil', 'Pregnant')} />
        <Kartu id="kelompok">{L('Kelompok ', '')}<b>{p.rentan ? L('rentan', 'Sensitive') : L('umum', 'General')}</b>{L(`: peringatan dan pengalihan mulai ISPU ${th.warn}, saran berhenti mulai ISPU ${th.stop}. Detak jantung maksimum ${Math.round(hrMax(p))} bpm.`, ` group: alerts and rerouting from ISPU ${th.warn}, advice to stop from ISPU ${th.stop}. Maximum heart rate ${Math.round(hrMax(p))} bpm.`)}</Kartu>
      </div>
      <div className="mt-6 sempit:md:mt-0">
        <Judul>{L('Target', 'Goal')}</Judul>
        <Label htmlFor="target" className="mt-0">{L('Target jarak mingguan (km)', 'Weekly distance goal (km)')}</Label>
        <input type="number" id="target" className={kelasMasukan} min="1" max="200" step="1" defaultValue={p.target} onBlur={e => s.aturProf('target', Math.max(1, Math.min(200, Math.round(+e.target.value) || 20)))} />
        <Redup className="mt-1">{L(`Target bulanan mengikuti: sekitar ${fmtN(p.target * 30 / 7, 0)} km untuk bulan 30 hari. Progres ada di tab Riwayat.`, `The monthly goal follows: about ${fmtN(p.target * 30 / 7, 0)} km for a 30-day month. Progress is in the History tab.`)}</Redup>
        <Judul>{L('Pengaturan', 'Settings')}</Judul>
        <Tg k="auto" lab={L('Ubah rute otomatis', 'Reroute automatically')} sub={L('Mati: aplikasi bertanya dulu sebelum mengganti rute', 'Off: the app asks before changing your route')} />
        <Tg k="n95" lab={L('Saya punya masker N95', 'I have an N95 mask')} /><Tg k="goggles" lab={L('Saya punya kacamata pelindung', 'I have goggles')} />
        <Judul>{L('Integrasi', 'Connections')}</Judul>
        <Tg k="strava" lab="Strava" sub={L('Unggah aktivitas sebagai FIT/GPX', 'Upload activities as FIT/GPX')} /><Tg k="hc" lab="Health Connect" sub={L('Baca detak jantung dari jam pintar', 'Read heart rate from a smartwatch')} />
        {bukaTentang && <TombolHantu lebar className="mt-5" onClick={bukaTentang}><IkonInfo />{L('Tentang AtrackFit dan sumber data', 'About AtrackFit and data sources')}</TombolHantu>}
      </div>
    </DuaKolom>
    <Catatan>{L('Prototipe: data profil hanya ada di halaman ini dan hilang saat dimuat ulang. Pilihan bahasa dan sesi demo diingat di peramban ini.', 'Prototype: profile data lives only on this page and is lost on reload. Your language choice and demo sessions are remembered in this browser.')}</Catatan>
  </>);
}
