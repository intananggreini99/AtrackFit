"""Pembaca berkas dataset (disimpan di memori proses agar tugas per jam tidak membaca ulang CSV besar)."""
from functools import lru_cache

import numpy as np
import pandas as pd

from . import konfig
from .waktu import WIB


@lru_cache(maxsize=1)
def iqair_sim():
    df = pd.read_csv(konfig.jalur('data', '04_iqair_kota_jam.csv'))
    df['waktu'] = pd.to_datetime(df['ts'], utc=True).dt.tz_convert(WIB).dt.floor('h')
    return df


@lru_cache(maxsize=1)
def spku_sim():
    df = pd.read_csv(konfig.jalur('data', '05_spku_ngronggo_ispu_jam.csv'))
    df['waktu'] = pd.to_datetime(df['waktu']).dt.tz_localize(WIB)
    return df


@lru_cache(maxsize=1)
def kejadian_sim():
    df = pd.read_csv(konfig.jalur('kebenaran_simulasi', 'kejadian_polusi.csv'))
    for k in ('mulai', 'selesai'):
        df[k] = pd.to_datetime(df[k]).dt.tz_localize(WIB)
    return df


@lru_cache(maxsize=1)
def telemetri_sim():
    """Bacaan mentah 43 perangkat 8 minggu; kolom 'detik' = detik sejak awal dataset (untuk simulator dan isi awal)."""
    df = pd.read_csv(konfig.jalur('data', '06_telemetri_perangkat.csv.gz'))
    df['ts'] = pd.to_datetime(df['ts'], format='ISO8601')
    return df


@lru_cache(maxsize=1)
def kebenaran():
    """Medan PM2.5 dan NO2 benar per ruas per jam (hanya mode simulasi, untuk evaluasi)."""
    z = np.load(konfig.jalur('kebenaran_simulasi', 'medan_polusi_ruas_jam.npz'))
    waktu = pd.DatetimeIndex(pd.to_datetime(z['waktu'])).tz_localize(WIB)
    return waktu, z['pm25_x10'], z['no2_x10']


@lru_cache(maxsize=1)
def lokasi_iqair():
    return pd.read_csv(konfig.jalur('data', '03_iqair_lokasi.csv'))
