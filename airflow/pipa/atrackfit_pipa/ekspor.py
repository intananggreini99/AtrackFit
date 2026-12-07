"""Tahap 4: ekspor berkas JSON untuk aplikasi React (disajikan nginx di /data/).

graf.json    graf jalan, nama jalan, desa/kecamatan, sungai, titik start (berubah hanya bila peta OSM diperbarui)
udara.json   PM2.5/NO2 per ruas 24 jam hari ini (estimasi A2; jam yang belum lewat = perkiraan), sensor 10 menit,
             ISPU SPKU, cuaca IQAir, kejadian (diperbarui tiap jam)
riwayat.json riwayat sesi olahraga pengguna contoh (mode simulasi)
tempat.json, peta/*.json  tempat dan detail peta OSM per kecamatan (disalin dari dataset/peta_aplikasi)
"""
import base64
import gzip
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import timedelta

import numpy as np
import pandas as pd

from . import db, geo, konfig
from .konfig import log
from .waktu import geser, hari_bulat, ke_sim, sekarang, wib

QX0, QY0 = 111.70, -8.10
HARI = ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu', 'Minggu']
KELAS = ['arteri', 'kolektor_primer', 'kolektor_sekunder', 'lokal', 'lingkungan', 'setapak']


def b64z(arr, dtype, delta=False):
    a = np.ascontiguousarray(arr, dtype=dtype)
    if delta:
        a = a.reshape(-1, 2)
        a = np.vstack([a[:1], np.diff(a, axis=0)]).astype(dtype).ravel()
    return 'gz:' + base64.b64encode(gzip.compress(a.tobytes(), 9)).decode()


def b64(arr, dtype):
    return base64.b64encode(np.ascontiguousarray(arr, dtype=dtype).tobytes()).decode()


def tulis_json(nama, isi):
    """Tulis atomik: aplikasi tidak pernah membaca berkas setengah jadi."""
    p = konfig.keluaran(nama)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(p), suffix='.tmp')
    with os.fdopen(fd, 'w') as f:
        json.dump(isi, f, separators=(',', ':'), ensure_ascii=False, default=_json)
    os.chmod(tmp, 0o644)
    os.replace(tmp, p)
    return round(os.path.getsize(p) / 1024)


def _json(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if np.isnan(o) else float(o)
    if isinstance(o, (pd.Timestamp,)):
        return o.isoformat()
    return str(o)


# ------------------------------------------------------------------ data statis
def ekspor_statis():
    """graf.json + salinan tempat.json dan peta/ (detail OSM per kecamatan)."""
    sys.path.insert(0, konfig.DATASET)
    import nama_jalan as nj
    from shapely.geometry import mapping, shape
    D = konfig.jalur('data')
    ruas = pd.read_csv(f'{D}/02_ruas_jalan.csv')
    nodes = pd.read_csv(f'{D}/02_graf_node.csv')
    geom = {f['properties']['segment_id']: f['geometry']['coordinates'] for f in json.load(open(f'{D}/02_ruas_jalan.geojson'))['features']}
    nid = {n: i for i, n in enumerate(nodes['node_id'])}
    q = lambda lon, lat: (int(round((lon - QX0) * 1e5)), int(round((lat - QY0) * 1e5)))
    pts, off = [], [0]
    for sid in ruas['segment_id']:
        cs = np.array(geom[sid])
        x, y = geo.ke_xy(cs[:, 0], cs[:, 1])
        keep = [0]
        for i in range(1, len(x) - 1):
            if np.hypot(x[i] - x[keep[-1]], y[i] - y[keep[-1]]) >= 5:
                keep.append(i)
        keep.append(len(x) - 1)
        for i in keep:
            pts += list(q(cs[i, 0], cs[i, 1]))
        off.append(off[-1] + len(keep))
    nq = [q(lo, la) for lo, la in zip(nodes['lon'], nodes['lat'])]
    for c in ('jalan_induk', 'nomor_jalan', 'gang'):
        ruas[c] = ruas[c].fillna('').astype(str)
    nama = sorted(set(ruas['nama_jalan'].fillna('')))
    urai = {n: list(nj.urai(n)) for n in nama}
    induk_seg = [ji if (ji and not urai[n][0]) else '' for n, ji in zip(ruas['nama_jalan'].fillna(''), ruas['jalan_induk'])]
    induk_nama = sorted(set(x for x in induk_seg if x))
    desa_key = sorted(set(zip(ruas['desa_kelurahan'], ruas['kecamatan'])))
    nama_idx = {n: i for i, n in enumerate(nama)}
    desa_idx = {k: i for i, k in enumerate(desa_key)}

    # titik start: pusat jalan tiap desa/kelurahan + lokasi perangkat di tepi jalan
    reg = pd.read_csv(f'{D}/06_registri_perangkat.csv')
    titik = []
    for (ds, kc), g in ruas.groupby(['desa_kelurahan', 'kecamatan']):
        cx, cy = g['mid_lon'].mean(), g['mid_lat'].mean()
        r = g.iloc[((g['mid_lon'] - cx) ** 2 + (g['mid_lat'] - cy) ** 2).values.argmin()]
        titik.append({'nama': f'{ds}, Kec. {kc}', 'node': int(nid[r['u']]), 'kab': 0 if r['kabupaten_kota'] == 'Kota Kediri' else 1})
    for _, r in reg.iterrows():
        if isinstance(r['segment_id'], str) and r['segment_id']:
            rr = ruas[ruas['segment_id'] == r['segment_id']].iloc[0]
            if isinstance(rr['nama_jalan'], str) and rr['nama_jalan']:
                titik.append({'nama': f"{rr['nama_jalan']}, {rr['desa_kelurahan']}", 'node': int(nid[rr['u']]),
                              'kab': 0 if rr['kabupaten_kota'] == 'Kota Kediri' else 1})
    titik.sort(key=lambda t: (t['kab'], t['nama']))

    def bulat(gm, tol, nd):
        g = mapping(shape(gm).simplify(tol, preserve_topology=True))
        def r(c):
            return [r(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], nd), round(c[1], nd)]
        return {'type': g['type'], 'coordinates': r(g['coordinates'])}

    S = konfig.jalur('sumber')
    rekap_p = f'{S}/rekap_sekolah_kecamatan.json'
    nk = lambda kab, k: 'kota' if (kab == 'Kota Kediri' and k.lower().replace(' ', '') in ('kota', 'kotakediri')) else k.lower().replace(' ', '')
    rekap = {(v['kabupaten_kota'], nk(v['kabupaten_kota'], v['kecamatan'])): v for v in json.load(open(rekap_p)).values()} if os.path.exists(rekap_p) else {}
    kec_fc = {'type': 'FeatureCollection', 'features': []}
    for i, f in enumerate(json.load(open(f'{D}/01_batas_kecamatan.geojson'))['features']):
        g, pk = shape(f['geometry']), f['properties']
        lp = g.representative_point()
        rk = rekap.get((pk['kabupaten_kota'], nk(pk['kabupaten_kota'], pk['kecamatan'])))
        kec_fc['features'].append({'type': 'Feature', 'id': i, 'geometry': bulat(f['geometry'], 0.0006, 5), 'properties': {
            'nama': pk['kecamatan'], 'kab': pk['kabupaten_kota'], 'lx': round(lp.x, 4), 'ly': round(lp.y, 4), 'kode': pk.get('kode', ''),
            'luas': pk.get('luas_km2'), 'desa': pk.get('jumlah_desa'), 'kel': pk.get('jumlah_kelurahan'), 'ruas': pk.get('jumlah_ruas'),
            'km': pk.get('panjang_jalan_km'), 'bbox': [round(x, 4) for x in g.bounds],
            'sek': ({j: rk[j] for j in ('tk', 'kb', 'tpa', 'sps', 'pkbm', 'sd', 'smp', 'sma', 'smk', 'slb', 'sekolah')} | {'sem': rk.get('semester')}) if rk else None}})
    rekap_osm = json.load(open(f'{S}/rekap_osm_desa.json')) if os.path.exists(f'{S}/rekap_osm_desa.json') else {}
    desa_fc = {'type': 'FeatureCollection', 'features': []}
    for i, f in enumerate(json.load(open(f'{D}/01_wilayah_studi.geojson'))['features']):
        p_, g = f['properties'], shape(f['geometry'])
        lp = g.representative_point()
        desa_fc['features'].append({'type': 'Feature', 'id': i, 'geometry': bulat(f['geometry'], 0.0003, 5), 'properties': {
            'nama': p_['nama'], 'kec': p_['kecamatan'], 'uji': bool(p_['koridor_uji']), 'kode': p_.get('kode', ''), 'jenis': p_.get('jenis', 'desa'),
            'kab': p_.get('kabupaten_kota', ''), 'luas': p_.get('luas_km2'), 'ruas': p_.get('jumlah_ruas', 0), 'km': p_.get('panjang_jalan_km', 0),
            'lx': round(lp.x, 5), 'ly': round(lp.y, 5), 'bbox': [round(x, 4) for x in g.bounds],
            'bgn': rekap_osm.get(p_.get('kode', ''), {}).get('bangunan'), 'dusun': rekap_osm.get(p_.get('kode', ''), {}).get('dusun', [])}})
    sungai_fc = {'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'geometry': bulat(f['geometry'], 0.0002, 5), 'properties': {'nama': f['properties']['nama']}}
                                                         for f in json.load(open(f'{S}/sungai.geojson'))['features']]}
    out = {'meta': {'qx0': QX0, 'qy0': QY0, 'lat0': geo.LAT0, 'lon0': geo.LON0, 'kx': geo.KX, 'ky': geo.KY, 'dibuat': sekarang().isoformat(),
                    'ruas': int(len(ruas)), 'sumber': 'RBI Kota Kediri, © kontributor OpenStreetMap (ODbL), idn-area-boundary'},
           'node': {'q': b64z(np.array(nq).ravel(), '<i4')},
           'seg': {'u': b64([nid[u] for u in ruas['u']], '<i4'), 'v': b64([nid[v] for v in ruas['v']], '<i4'),
                   'len': b64(ruas['panjang_m'].round(0).astype(int).values, '<i4'), 'kelas': b64([KELAS.index(k) for k in ruas['kelas']], 'u1'),
                   'nama': b64([nama_idx[n] for n in ruas['nama_jalan'].fillna('')], '<i4'),
                   'desa': b64([desa_idx[k] for k in zip(ruas['desa_kelurahan'], ruas['kecamatan'])], '<u2'),
                   'kab': b64([0 if k == 'Kota Kediri' else 1 for k in ruas['kabupaten_kota']], 'u1'),
                   'induk': b64([induk_nama.index(x) if x else -1 for x in induk_seg], '<i2'),
                   'pts': b64z(pts, '<i4', delta=True), 'off': b64z(off, '<i4')},
           'namaJalan': nama, 'urai': [urai[n] for n in nama], 'indukNama': induk_nama, 'kelas': KELAS,
           'desa': [f'{d}, Kec. {k}' for d, k in desa_key], 'titik': titik, 'kecamatan': kec_fc, 'desaPoly': desa_fc, 'sungai': sungai_fc}
    kb = tulis_json('graf.json', out)
    sp = konfig.jalur('peta_aplikasi')
    if os.path.isdir(sp):
        shutil.copy2(os.path.join(sp, 'tempat.json'), konfig.keluaran('tempat.json'))
        tujuan = os.path.dirname(konfig.keluaran('peta', 'x'))
        for f in os.listdir(os.path.join(sp, 'peta')):
            shutil.copy2(os.path.join(sp, 'peta', f), os.path.join(tujuan, f))
    info = {'graf_kb': kb, 'ruas': int(len(ruas)), 'simpul': int(len(nodes)), 'titik': len(titik)}
    db.catat_status('ekspor_statis', info)
    log.info('ekspor statis: %s', info)
    return info


# ------------------------------------------------------------------ data udara per hari
def _isi_jam(df, kolom, jam24, median_jam):
    """Deret 24 jam: nilai jam itu; yang kosong diisi median jam yang sama selama 7 hari terakhir."""
    out = []
    for h, t in enumerate(jam24):
        v = df[kolom].get(t, np.nan) if len(df) else np.nan
        if v is None or pd.isna(v):
            v = median_jam.get(h, np.nan)
        out.append(None if pd.isna(v) else float(v))
    return out


def ekspor_udara(tanggal=None):
    now = sekarang()
    t0 = hari_bulat(tanggal or now)
    t1 = t0 + timedelta(days=1)
    jam24 = pd.date_range(t0, periods=24, freq='h')
    with db.konek() as c:
        NS = int(db.baca('SELECT count(*) AS n FROM ruas', conn=c).iloc[0]['n'])
        est = db.baca("""SELECT waktu, array_agg(ruas_idx ORDER BY ruas_idx) AS i, array_agg(pm25 ORDER BY ruas_idx) AS pm,
                                array_agg(no2 ORDER BY ruas_idx) AS no2
                         FROM estimasi_ruas_jam WHERE waktu >= %s AND waktu < %s GROUP BY waktu""", (t0 - timedelta(days=1), t1), conn=c)
        if not len(est):
            log.warning('ekspor_udara: belum ada estimasi untuk %s', t0.date())
            return {'status': 'kosong'}
        est['waktu'] = pd.to_datetime(est['waktu'], utc=True).dt.tz_convert('Asia/Jakarta')
        medan = {}
        for _, r in est.iterrows():
            pm, no = np.full(NS, np.nan, np.float32), np.full(NS, np.nan, np.float32)
            ii = np.asarray(r['i'], int)
            ok = ii < NS
            pm[ii[ok]], no[ii[ok]] = np.asarray(r['pm'], float)[ok], np.asarray(r['no2'], float)[ok]
            medan[r['waktu']] = (pm, no)
        hari_ini = sorted(t for t in medan if t >= t0)
        if not hari_ini:
            log.warning('ekspor_udara: belum ada estimasi hari ini')
            return {'status': 'kosong'}
        jam_terakhir = int(hari_ini[-1].hour)
        lalu = t0 - timedelta(days=7)
        iq7 = db.baca("""SELECT kota, waktu, p2_conc, tp, hu, ws, wd, ic, aqius FROM iqair_kota_jam WHERE waktu >= %s AND waktu < %s""", (lalu, t1), conn=c)
        sp7 = db.baca("""SELECT waktu, pm10, pm25, no2, co, ispu, kategori, parameter_kritis FROM ispu_spku_jam
                         WHERE id_stasiun = %s AND waktu >= %s AND waktu < %s""", (konfig.STASIUN_SPKU, lalu, t1), conn=c)
        for d in (iq7, sp7):
            if len(d):
                d['waktu'] = pd.to_datetime(d['waktu'], utc=True).dt.tz_convert('Asia/Jakarta')
                d['h'] = d['waktu'].dt.hour
        # perkiraan jam berikutnya: pola harian 7 hari (PM2.5 latar IQAir Kediri, NO2 SPKU) relatif terhadap jam terakhir
        kd = iq7[iq7['kota'] == 'Kediri'] if len(iq7) else iq7
        pola_pm = kd.groupby('h')['p2_conc'].median() if len(kd) else pd.Series(dtype=float)
        pola_no2 = sp7.groupby('h')['no2'].median() if len(sp7) else pd.Series(dtype=float)
        rasio = lambda pola, h: float(np.clip(pola.get(h, np.nan) / pola.get(jam_terakhir, np.nan), 0.3, 3)) if (h in pola and jam_terakhir in pola and pola[jam_terakhir] > 0) else 1.0
        P25, NO2 = np.zeros((24, NS), np.float32), np.zeros((24, NS), np.float32)
        for h, t in enumerate(jam24):
            if t in medan:
                pm, no = medan[t]
            elif h < hari_ini[0].hour:      # sebelum estimasi pertama hari ini: jam yang sama kemarin, atau estimasi pertama
                pm, no = medan.get(t - timedelta(days=1), medan[hari_ini[0]])
            elif h > jam_terakhir:
                pm0, no0 = medan[hari_ini[-1]]
                pm, no = pm0 * rasio(pola_pm, h), no0 * rasio(pola_no2, h)
            else:                           # jam yang terlewat di tengah hari: estimasi terdekat sebelumnya
                pm, no = medan[max(x for x in hari_ini if x < t)]
            P25[h], NO2[h] = np.nan_to_num(pm, nan=np.nanmedian(pm)), np.nan_to_num(no, nan=np.nanmedian(no))
        sp = sp7[sp7['waktu'] >= t0].set_index('waktu') if len(sp7) else pd.DataFrame()
        med_sp = sp7.groupby('h').median(numeric_only=True) if len(sp7) else pd.DataFrame()
        g = lambda k: med_sp[k].to_dict() if k in med_sp else {}
        pm10 = _isi_jam(sp, 'pm10', jam24, g('pm10'))
        pm25s = _isi_jam(sp, 'pm25', jam24, g('pm25'))
        rasio10 = [round(float(np.clip(a / max(b, 1), 1.1, 3.0)), 3) if a and b else 1.45 for a, b in zip(pm10, pm25s)]
        co_l = [round(v * 0.75) if v else 600 for v in _isi_jam(sp, 'co', jam24, g('co'))]
        no2_l = [round(v * 0.75, 1) if v else 12.0 for v in _isi_jam(sp, 'no2', jam24, g('no2'))]
        spku = {'nama': 'KOTA KEDIRI NGRONGGO', 'ispu': [], 'kategori': [], 'kritis': [], 'pm25': []}
        for t in jam24:
            r = sp.loc[t] if len(sp) and t in sp.index else None
            spku['ispu'].append(None if r is None or pd.isna(r['ispu']) else int(r['ispu']))
            spku['kategori'].append(None if r is None else r['kategori'])
            spku['kritis'].append(None if r is None else r['parameter_kritis'])
            spku['pm25'].append(None if r is None or pd.isna(r['pm25']) else round(float(r['pm25']), 1))
        # cuaca IQAir per kota (24 jam) dan angin acuan untuk pergerakan asap
        lok = db.baca('SELECT kota, lon, lat, elevasi FROM iqair_lokasi ORDER BY kota', conn=c)
        grid = []
        for _, L in lok.iterrows():
            d = iq7[iq7['kota'] == L['kota']] if len(iq7) else iq7
            hari_d = d[d['waktu'] >= t0].drop_duplicates('waktu').set_index('waktu') if len(d) else pd.DataFrame()
            med = d.groupby('h').median(numeric_only=True) if len(d) else pd.DataFrame()
            ser = lambda k: _isi_jam(hari_d, k, jam24, med[k].to_dict() if k in med else {})
            ic = [hari_d['ic'].get(t) if len(hari_d) and t in hari_d.index else None for t in jam24]
            tp, hu, ws, wd, p2, aq = ser('tp'), ser('hu'), ser('ws'), ser('wd'), ser('p2_conc'), ser('aqius')
            grid.append({'nama': L['kota'], 'lon': float(L['lon']), 'lat': float(L['lat']), 'elev': float(L['elevasi'] or 0),
                         'suhu': [round(v) if v is not None else None for v in tp], 'rh': [round(v) if v is not None else None for v in hu],
                         'hujan': [1 if (x or '')[:2] in ('09', '10', '11') else 0 for x in ic],
                         'angin': [round(v * 3.6, 1) if v is not None else None for v in ws], 'arah': [round(v) if v is not None else None for v in wd],
                         'pm25': [round(v, 1) if v is not None else None for v in p2], 'aqius': [round(v) if v is not None else None for v in aq],
                         'hilang': int(sum(1 for t in jam24[:jam_terakhir + 1] if not (len(hari_d) and t in hari_d.index)))})
        acuan = next((x for x in grid if x['nama'] == 'Kediri'), grid[0] if grid else None)
        # sensor: median 10 menit PM2.5 terkalibrasi
        reg = db.baca('SELECT * FROM perangkat ORDER BY device_id', conn=c)
        s10 = db.baca('SELECT device_id, waktu, pm25_kal FROM sensor_10menit WHERE waktu >= %s AND waktu < %s', (t0, t1), conn=c)
        akhir = db.baca("""SELECT DISTINCT ON (device_id) device_id, batt_v, rssi_dbm FROM telemetri WHERE ts >= %s AND ts < %s
                           ORDER BY device_id, ts DESC""", (t0, t1), conn=c).set_index('device_id')
        if len(s10):
            s10['waktu'] = pd.to_datetime(s10['waktu'], utc=True).dt.tz_convert('Asia/Jakarta')
            s10['slot'] = s10['waktu'].dt.hour * 6 + s10['waktu'].dt.minute // 10
        sensor = []
        for _, r in reg.iterrows():
            d = s10[s10['device_id'] == r['device_id']].set_index('slot')['pm25_kal'] if len(s10) else pd.Series(dtype=float)
            sensor.append({'id': r['device_id'], 'nama': r['nama_lokasi'], 'kec': r['kecamatan'], 'kab': r['kabupaten_kota'], 'tipe': r['tipe'],
                           'lon': float(r['lon']), 'lat': float(r['lat']), 'interval': int(r['interval_kirim_s']), 'kom': r['komunikasi'],
                           'pm25': [None if (k not in d.index or pd.isna(d[k])) else int(round(d[k])) for k in range(144)],
                           'batt': float(akhir.at[r['device_id'], 'batt_v']) if r['device_id'] in akhir.index else None,
                           'rssi': int(akhir.at[r['device_id'], 'rssi_dbm']) if r['device_id'] in akhir.index and pd.notna(akhir.at[r['device_id'], 'rssi_dbm']) else None})
        kej = db.baca('SELECT * FROM kejadian WHERE mulai < %s AND selesai > %s ORDER BY mulai', (t1, t0), conn=c)
        kejadian = []
        for _, e in kej.iterrows():
            m0 = wib(pd.Timestamp(e['mulai']).to_pydatetime())
            kejadian.append({'id': e['id'], 'jenis': e['jenis'], 't0': int((m0 - t0).total_seconds() // 60),
                             'dur': int((e['selesai'] - e['mulai']).total_seconds() // 60), 'lon': float(e['lon']), 'lat': float(e['lat']),
                             'r': int(e['radius_m']), 'pm': float(e['puncak_pm25'] or 0), 'no2': float(e['puncak_no2'] or 0),
                             'co': float(e['puncak_co'] or 0), 'drift': bool(e['terbawa_angin']), 'sumber': e['sumber']})
        kal = db.baca("SELECT koef, rmse_uji, r2_uji, dibuat FROM kalibrasi WHERE parameter = 'pm25' ORDER BY dibuat DESC LIMIT 1", conn=c)
        ev = db.baca("""SELECT metode, avg(rmse) AS rmse, avg(r2) AS r2, avg(rmse_no2) AS rmse_no2, count(*) AS jam FROM evaluasi_estimasi
                        WHERE waktu >= %s AND waktu < %s GROUP BY metode""", (t0, t1), conn=c)
        meta = {'tanggal': f'{t0:%Y-%m-%d}', 'hari': HARI[t0.weekday()], 'mode': konfig.mode(), 'dibuat': now.isoformat(timespec='seconds'),
                'jam_terakhir': jam_terakhir, 'perkiraan_mulai': jam_terakhir + 1, 'langsung': True,
                't_awal': (now.hour * 60 + now.minute) if now.date() == t0.date() else 16 * 60 + 30,
                'kalibrasi_pm25': [round(float(v), 4) for v in kal['koef'].iloc[0]] if len(kal) else None,
                'kalibrasi_rmse_uji': round(float(kal['rmse_uji'].iloc[0]), 2) if len(kal) and kal['rmse_uji'].iloc[0] is not None else None,
                'evaluasi': {r['metode']: {'rmse': round(float(r['rmse']), 2), 'r2': round(float(r['r2']), 3), 'jam': int(r['jam'])} for _, r in ev.iterrows()},
                'status': 'Data simulasi berformat sensor, diolah pipeline Airflow' if konfig.mode() == 'simulasi' else 'Data sensor dan API asli, diolah pipeline Airflow'}
        out = {'meta': meta,
               'jam': {'pm25': b64z(np.clip(np.round(P25), 0, 255), 'u1'), 'no2': b64z(np.clip(np.round(NO2), 0, 255), 'u1'),
                       'pm10_rasio': rasio10, 'co_latar': co_l, 'no2_latar': no2_l},
               'cuaca': {'grid': grid, 'acuan': {'angin': acuan['angin'] if acuan else [5] * 24, 'arah': acuan['arah'] if acuan else [90] * 24}},
               'kejadian': kejadian, 'sensor': sensor, 'spku': spku}
        kb = tulis_json('udara.json', out)
        info = {'tanggal': meta['tanggal'], 'jam_terakhir': jam_terakhir, 'kb': kb, 'sensor': len(sensor), 'kejadian': len(kejadian)}
        db.catat_status('ekspor_udara', info, conn=c)
    log.info('ekspor udara: %s', info)
    return info


# ------------------------------------------------------------------ riwayat
def ekspor_riwayat():
    now = sekarang()
    if konfig.mode() != 'simulasi':
        return {'sesi': tulis_json('riwayat.json', {'meta': {'pengguna': None, 'jumlah_sesi': 0, 'mode': 'asli'}, 'sesi': []})}
    g = geser(now)
    sebelum = ke_sim(now).strftime('%Y-%m-%dT%H:%M')
    fd, tmp = tempfile.mkstemp(suffix='.json')
    os.close(fd)
    subprocess.run([sys.executable, 'ekspor_riwayat.py', '--pengguna', konfig.PENGGUNA_RIWAYAT, '--sebelum', sebelum, '--keluar', tmp],
                   cwd=konfig.DATASET, check=True, capture_output=True, text=True)
    r = json.load(open(tmp))
    os.remove(tmp)
    for s in r['sesi']:
        s['mulai'] = (pd.Timestamp(s['mulai']) + g).strftime('%Y-%m-%dT%H:%M')
    r['meta'].update({'sebelum': now.strftime('%Y-%m-%dT%H:%M'), 'geser_hari': g.days, 'mode': 'simulasi',
                      'catatan': f'sesi dataset digeser {g.days} hari agar sesuai jam simulasi'})
    kb = tulis_json('riwayat.json', r)
    log.info('ekspor riwayat: %s sesi, %s KB', len(r['sesi']), kb)
    return {'sesi': len(r['sesi']), 'kb': kb}
