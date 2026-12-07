"""AtrackFit, tiap hari pukul 00:20 WIB: kalibrasi ulang sensor (A1) dan riwayat aplikasi.

    kalibrasi_a1 ─> ekspor_udara_hari_baru
    ekspor_riwayat

Kalibrasi memakai 14 hari terakhir bacaan node kolokasi ATF-KDR-00 dan SPKU Ngronggo (70% latih, 30% uji, urut waktu).
Koefisien baru langsung dipakai praproses jam berikutnya.
"""
from datetime import timedelta

import pendulum
from airflow.sdk import dag, task

from atrackfit_pipa import ekspor, kalibrasi
from atrackfit_pipa.waktu import sekarang

BAWAAN = {'owner': 'atrackfit', 'retries': 1, 'retry_delay': timedelta(minutes=5)}


@dag(dag_id='atrackfit_harian', schedule='20 0 * * *', start_date=pendulum.datetime(2026, 12, 1, tz='Asia/Jakarta'), catchup=False,
     max_active_runs=1, default_args=BAWAAN, tags=['atrackfit', 'kalibrasi'], doc_md=__doc__)
def atrackfit_harian():

    @task
    def kalibrasi_a1():
        """Regresi PM2.5 mentah + RH (dan NO2) terhadap SPKU, 14 hari; simpan koefisien dan RMSE uji."""
        return kalibrasi.kalibrasi(sekarang(), hari=14)

    @task
    def ekspor_udara_hari_baru():
        """Berkas udara.json untuk tanggal baru (jam yang belum diestimasi diisi pola harian)."""
        return ekspor.ekspor_udara(sekarang())

    @task
    def ekspor_riwayat():
        """riwayat.json: sesi pengguna contoh dari dataset (mode simulasi), digeser ke jam simulasi."""
        return ekspor.ekspor_riwayat()

    kalibrasi_a1() >> ekspor_udara_hari_baru()
    ekspor_riwayat()


atrackfit_harian()
