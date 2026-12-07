"""Pengaturan dari variabel lingkungan (docker-compose) atau Variable Airflow (AIRFLOW_VAR_*)."""
import logging
import os

log = logging.getLogger('atrackfit')

DATASET = os.environ.get('ATRACKFIT_DATASET', '/opt/atrackfit/dataset')      # dataset + skrip penyiapan (dapat ditulis)
KELUARAN = os.environ.get('ATRACKFIT_KELUARAN', '/opt/atrackfit/keluaran')   # berkas untuk aplikasi web (volume bersama nginx)
MASUKAN = os.environ.get('ATRACKFIT_MASUKAN', '/opt/atrackfit/masukan')      # berkas yang ditaruh pengguna: CSV ISPU, PBF OSM
SKEMA = os.environ.get('ATRACKFIT_SKEMA', '/opt/atrackfit/db/skema.sql')
DB_URL = os.environ.get('ATRACKFIT_DB_URL', 'postgresql://atrackfit:atrackfit@db:5432/atrackfit')

PERANGKAT_KOLOKASI = 'ATF-KDR-00'    # node sensor yang dipasang berdampingan dengan SPKU Ngronggo (acuan kalibrasi A1)
STASIUN_SPKU = 'KDR_NGRONGGO'
PENGGUNA_RIWAYAT = 'U47'             # pengguna dataset yang riwayatnya tampil di aplikasi (mode simulasi)


def pengaturan(nama, bawaan=None):
    """Variable Airflow lebih dulu (bisa diubah di UI Airflow), lalu variabel lingkungan."""
    try:
        from airflow.sdk import Variable
        v = Variable.get(nama, default=None)
        if v not in (None, ''):
            return v
    except Exception:
        pass
    return os.environ.get(nama.upper(), os.environ.get(nama, bawaan))


def mode():
    """'simulasi': data diputar ulang dari dataset; 'asli': API IQAir, berkas ISPU, dan sensor MQTT sungguhan."""
    m = (pengaturan('atrackfit_mode', 'simulasi') or 'simulasi').strip().lower()
    return 'asli' if m == 'asli' else 'simulasi'


def jalur(*bagian):
    return os.path.join(DATASET, *bagian)


def keluaran(*bagian):
    p = os.path.join(KELUARAN, 'data', *bagian)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p
