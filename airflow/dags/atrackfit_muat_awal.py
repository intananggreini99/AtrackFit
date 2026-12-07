"""AtrackFit, sekali saat sistem pertama dinyalakan: skema, data statis, berkas aplikasi, dan isi awal.

    buat_skema ─> muat_statis ─> ekspor_statis ─> isi_awal ─> ekspor_udara
                                                          └──> ekspor_riwayat

Mode simulasi: isi_awal memutar ulang 7 hari terakhir dataset (IQAir, ISPU, kejadian, telemetri 43 sensor), kalibrasi,
QC, lalu estimasi per ruas sejak tengah malam agar aplikasi langsung punya data. Jalankan ulang kapan saja untuk
mengisi ulang (data yang sudah ada diperbarui, tidak digandakan).
"""
from datetime import timedelta

import pendulum
from airflow.sdk import dag, task

from atrackfit_pipa import ekspor, muat
from atrackfit_pipa.waktu import sekarang

BAWAAN = {'owner': 'atrackfit', 'retries': 1, 'retry_delay': timedelta(minutes=2)}


@dag(dag_id='atrackfit_muat_awal', schedule='@once', start_date=pendulum.datetime(2026, 1, 1, tz='Asia/Jakarta'), catchup=False,
     default_args=BAWAAN, tags=['atrackfit', 'awal'], doc_md=__doc__)
def atrackfit_muat_awal():

    @task
    def buat_skema():
        """Tabel PostGIS/TimescaleDB (idempoten)."""
        return muat.buat_skema()

    @task
    def muat_statis():
        """63 ribu ruas jalan (+ geometri PostGIS), 43 perangkat, 11 lokasi IQAir."""
        return muat.muat_statis()

    @task(execution_timeout=timedelta(minutes=20))
    def ekspor_statis():
        """graf.json, tempat.json, dan peta/*.json (detail OSM per kecamatan) untuk aplikasi."""
        return ekspor.ekspor_statis()

    @task(execution_timeout=timedelta(minutes=40))
    def isi_awal():
        """Mode simulasi: 7 hari data, kalibrasi, QC, estimasi sejak tengah malam."""
        return muat.isi_awal(hari=7)

    @task
    def ekspor_udara():
        return ekspor.ekspor_udara(sekarang())

    @task
    def ekspor_riwayat():
        return ekspor.ekspor_riwayat()

    awal = isi_awal()
    buat_skema() >> muat_statis() >> ekspor_statis() >> awal
    awal >> [ekspor_udara(), ekspor_riwayat()]


atrackfit_muat_awal()
