"""AtrackFit, manual: perbarui peta dan graf jalan dari ekstrak OpenStreetMap (PBF).

Taruh berkas .osm.pbf baru (mis. unduhan extract.bbbike.org, kotak 111.75,-8.05,112.45,-7.55) di masukan/osm/, lalu
jalankan DAG ini (Trigger). Bila folder kosong, PBF di dataset dipakai ulang.

    salin_pbf ─> siapkan_osm_pbf ─> bangun_graf ─> wilayah_resmi ─> siapkan_tempat ─> ekspor_statis ─> muat_statis ─> isi_ulang

bangun_graf: mode simulasi membangun ulang seluruh dataset simulasi di atas graf baru (generate_dataset.py, beberapa
menit dan beberapa GB RAM); mode asli hanya graf jalan (--hanya-graf). Estimasi lama dihapus karena indeks ruas berubah.
"""
import glob
import os
import shutil
from datetime import timedelta

import pendulum
from airflow.sdk import dag, task

from atrackfit_pipa import ekspor, konfig, muat

BAWAAN = {'owner': 'atrackfit', 'retries': 0}
PBF = 'sumber/_unduhan/kediri_bbbike.osm.pbf'


@dag(dag_id='atrackfit_peta_osm', schedule=None, start_date=pendulum.datetime(2026, 1, 1, tz='Asia/Jakarta'), catchup=False,
     default_args=BAWAAN, tags=['atrackfit', 'osm', 'manual'], doc_md=__doc__, dagrun_timeout=timedelta(hours=2))
def atrackfit_peta_osm():

    @task
    def salin_pbf():
        baru = sorted(glob.glob(os.path.join(konfig.MASUKAN, 'osm', '*.pbf')), key=os.path.getmtime)
        if baru:
            shutil.copy2(baru[-1], konfig.jalur(PBF))
            return {'pbf': baru[-1]}
        if not os.path.exists(konfig.jalur(PBF)):
            raise FileNotFoundError(f'Tidak ada PBF di {konfig.MASUKAN}/osm/ maupun {konfig.jalur(PBF)}')
        return {'pbf': konfig.jalur(PBF), 'catatan': 'PBF dataset dipakai ulang'}

    @task.bash(cwd=konfig.DATASET, execution_timeout=timedelta(minutes=30))
    def siapkan_osm_pbf():
        """Jalan, tempat, dusun, bangunan, guna lahan dari PBF -> sumber/ dan peta_aplikasi/peta/."""
        return f'python siapkan_osm_pbf.py {PBF} --tanggal-ekstrak "$(date +%Y-%m-%d)"'

    @task.bash(cwd=konfig.DATASET, execution_timeout=timedelta(minutes=60))
    def bangun_graf():
        if konfig.mode() == 'simulasi':
            return 'python generate_dataset.py'
        return 'python generate_dataset.py --hanya-graf'

    @task.bash(cwd=konfig.DATASET)
    def wilayah_resmi():
        """Batas resmi 390 desa/kelurahan dan 29 kecamatan dengan kode Kemendagri."""
        return 'python siapkan_wilayah_resmi.py --folder sumber/_unduhan/batas_resmi'

    @task.bash(cwd=konfig.DATASET)
    def siapkan_tempat():
        return 'python siapkan_tempat.py'

    @task(execution_timeout=timedelta(minutes=20))
    def ekspor_statis():
        return ekspor.ekspor_statis()

    @task
    def muat_statis():
        return muat.muat_statis()

    @task(execution_timeout=timedelta(minutes=40))
    def isi_ulang():
        info = muat.isi_awal(hari=7)
        ekspor.ekspor_udara()
        ekspor.ekspor_riwayat()
        return {k: v for k, v in info.items() if k != 'praproses'}

    salin_pbf() >> siapkan_osm_pbf() >> bangun_graf() >> wilayah_resmi() >> siapkan_tempat() >> ekspor_statis() >> muat_statis() >> isi_ulang()


atrackfit_peta_osm()
