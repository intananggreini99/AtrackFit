"""Waktu WIB dan jam simulasi.

Mode simulasi memutar ulang dataset 8 minggu (1 Sep-26 Okt 2026). Waktu nyata t dipetakan ke waktu dataset
t - geser(t), dengan geser kelipatan 56 hari sehingga jam dan hari dalam minggu tetap sama. Setelah 56 hari
pemutaran kembali ke awal dataset.
"""
import math
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd

WIB = ZoneInfo('Asia/Jakarta')
SIM_MULAI = datetime(2026, 9, 1, tzinfo=WIB)
SIM_HARI = 56
PERIODE = timedelta(days=SIM_HARI)


def sekarang():
    """Jam sekarang (WIB). ATRACKFIT_SEKARANG=2026-12-07T16:30 menimpa jam untuk uji dan demo."""
    s = os.environ.get('ATRACKFIT_SEKARANG')
    if s:
        t = datetime.fromisoformat(s)
        return t if t.tzinfo else t.replace(tzinfo=WIB)
    return datetime.now(WIB)


def wib(t):
    """Datetime standar Python berzona WIB (pendulum dari konteks Airflow dan Timestamp pandas diubah dulu)."""
    if isinstance(t, str):
        t = datetime.fromisoformat(t)
    if isinstance(t, pd.Timestamp):
        t = t.to_pydatetime()
    if type(t) is not datetime:          # pendulum.DateTime: aritmetika dengan timedelta tidak selalu cocok
        t = datetime.fromisoformat(t.isoformat())
    return t.replace(tzinfo=WIB) if t.tzinfo is None else t.astimezone(WIB)


def jam_bulat(t):
    t = wib(t)
    return t.replace(minute=0, second=0, microsecond=0)


def hari_bulat(t):
    t = wib(t)
    return t.replace(hour=0, minute=0, second=0, microsecond=0)


def geser(t):
    """Selisih waktu nyata terhadap waktu dataset (kelipatan 56 hari)."""
    n = math.floor((wib(t) - SIM_MULAI) / PERIODE)
    return n * PERIODE


def ke_sim(t):
    t = wib(t)
    return t - geser(t)


def naif(t):
    """Waktu WIB tanpa zona (format kolom waktu di CSV dataset)."""
    return wib(t).replace(tzinfo=None)


def jam_dari_konteks(ctx):
    """Jam yang diproses DAG per jam: jam penuh terakhir yang sudah selesai sebelum DAG berjalan."""
    t = None
    if ctx:
        t = ctx.get('logical_date') or getattr(ctx.get('dag_run'), 'run_after', None)
    t = wib(t) if t is not None else sekarang()
    return jam_bulat(t) - timedelta(hours=1)
