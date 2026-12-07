"""AtrackFit, tiap jam (menit ke-5): kumpul -> praproses -> analisis -> ekspor.

    kumpul_iqair  ─┐
    kumpul_ispu   ─┼─> praproses_sensor ─> estimasi_ruas ─> ekspor_udara
    kumpul_kejadian┘

Jam yang diproses adalah jam penuh terakhir (DAG pukul 10:05 memproses 09:00-10:00). Telemetri sensor masuk
terus-menerus lewat MQTT (layanan ingest), jadi tidak ada tugas pengumpulan sensor di sini.
Mode (Variable atrackfit_mode): 'simulasi' memutar ulang dataset, 'asli' memakai API IQAir, CSV ISPU KLHK, dan sensor MQTT.
"""
from datetime import timedelta

import pendulum
from airflow.sdk import dag, get_current_context, task

from atrackfit_pipa import ekspor, estimasi, kumpul, praproses
from atrackfit_pipa.waktu import jam_dari_konteks

BAWAAN = {'owner': 'atrackfit', 'retries': 2, 'retry_delay': timedelta(minutes=3)}


def _jam():
    return jam_dari_konteks(get_current_context())


@dag(dag_id='atrackfit_per_jam', schedule='5 * * * *', start_date=pendulum.datetime(2026, 12, 1, tz='Asia/Jakarta'), catchup=False,
     max_active_runs=1, default_args=BAWAAN, tags=['atrackfit', 'kumpul', 'praproses', 'analisis'],
     doc_md=__doc__, dagrun_timeout=timedelta(minutes=50))
def atrackfit_per_jam():

    @task(execution_timeout=timedelta(minutes=10))
    def kumpul_iqair():
        """API IQAir /v2/city, 11 kota di dalam dan sekitar Kediri: PM2.5 latar dan cuaca."""
        return kumpul.kumpul_iqair(_jam())

    @task
    def kumpul_ispu():
        """ISPU KLHK stasiun SPKU Kota Kediri Ngronggo: acuan kalibrasi dan latar gas."""
        return kumpul.kumpul_ispu(_jam())

    @task
    def kumpul_kejadian():
        """Laporan kejadian polusi lokal (mode simulasi; mode asli dideteksi dari sensor saat praproses)."""
        return kumpul.kumpul_kejadian(_jam())

    @task
    def praproses_sensor():
        """QC bacaan (rentang, macet, lonjakan), kalibrasi A1, median 10 menit, rekap QC per perangkat."""
        jam = _jam()
        return praproses.praproses(jam, jam + timedelta(hours=1))

    @task(execution_timeout=timedelta(minutes=15))
    def estimasi_ruas():
        """A2: PM2.5 dan NO2 di 63 ribu ruas jalan + ISPU indikatif; evaluasi terhadap nilai benar (mode simulasi)."""
        return estimasi.estimasi(_jam())

    @task
    def ekspor_udara():
        """udara.json untuk aplikasi: 24 jam hari ini (estimasi + perkiraan), sensor, SPKU, cuaca, kejadian."""
        return ekspor.ekspor_udara(_jam() + timedelta(minutes=30))

    [kumpul_iqair(), kumpul_ispu(), kumpul_kejadian()] >> praproses_sensor() >> estimasi_ruas() >> ekspor_udara()


atrackfit_per_jam()
