"""Pustaka pipeline data AtrackFit yang dijalankan DAG Apache Airflow.

Tahap: kumpul (IQAir, ISPU, kejadian, telemetri lewat MQTT) -> praproses (QC + kalibrasi A1 + agregasi 10 menit)
-> analisis (estimasi PM2.5/NO2 per ruas A2 + ISPU indikatif, evaluasi) -> ekspor (berkas JSON untuk aplikasi React).
Semua fungsi bisa dipanggil langsung dari Python tanpa Airflow (dipakai untuk uji).
"""
