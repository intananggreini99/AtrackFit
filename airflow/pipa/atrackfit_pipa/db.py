"""Akses PostgreSQL (psycopg 3): koneksi, COPY cepat, upsert, dan catatan status pipeline."""
import io
import json
from contextlib import contextmanager

import numpy as np
import pandas as pd
import psycopg

from . import konfig


@contextmanager
def konek():
    with psycopg.connect(konfig.DB_URL) as conn:
        yield conn


def baca(sql, params=None, conn=None):
    """Hasil kueri sebagai DataFrame."""
    def _baca(c):
        with c.cursor() as cur:
            cur.execute(sql, params)
            kolom = [d.name for d in cur.description]
            return pd.DataFrame(cur.fetchall(), columns=kolom)
    if conn is not None:
        return _baca(conn)
    with konek() as c:
        return _baca(c)


def jalankan(sql, params=None, conn=None):
    if conn is not None:
        with conn.cursor() as cur:
            cur.execute(sql, params)
        return
    with konek() as c:
        with c.cursor() as cur:
            cur.execute(sql, params)


def _teks(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    return v


def salin(conn, tabel, df, kunci, perbarui=True):
    """Upsert DataFrame ke tabel lewat tabel sementara + COPY (cepat untuk puluhan ribu baris).

    kunci: kolom PRIMARY KEY; perbarui=False -> baris yang sudah ada dibiarkan (ON CONFLICT DO NOTHING)."""
    if df is None or not len(df):
        return 0
    kolom = list(df.columns)
    sementara = f'_s_{tabel}'
    with conn.cursor() as cur:       # kolom bilangan bulat: 75.0 -> 75 (COPY menolak "75.0" untuk integer)
        cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name = %s AND data_type IN ('integer', 'smallint', 'bigint')", (tabel,))
        bulat = {r[0] for r in cur.fetchall()} & set(kolom)
    if bulat:
        df = df.copy()
        for k in bulat:
            if df[k].dtype.kind == 'f' or df[k].dtype == object:
                df[k] = pd.to_numeric(df[k], errors='coerce').round().astype('Int64')
    buf = io.StringIO()
    df.to_csv(buf, index=False, header=False, na_rep='\\N')
    buf.seek(0)
    with conn.cursor() as cur:
        cur.execute(f'CREATE TEMP TABLE IF NOT EXISTS {sementara} (LIKE {tabel} INCLUDING DEFAULTS) ON COMMIT DROP')
        cur.execute(f'TRUNCATE {sementara}')
        with cur.copy(f"COPY {sementara} ({', '.join(kolom)}) FROM STDIN WITH (FORMAT csv, NULL '\\N')") as cp:
            while True:
                blok = buf.read(1 << 20)
                if not blok:
                    break
                cp.write(blok)
        sisa = [k for k in kolom if k not in kunci]
        aksi = (f"DO UPDATE SET {', '.join(f'{k} = EXCLUDED.{k}' for k in sisa)}" if (perbarui and sisa) else 'DO NOTHING')
        cur.execute(f"INSERT INTO {tabel} ({', '.join(kolom)}) SELECT {', '.join(kolom)} FROM {sementara} "
                    f"ON CONFLICT ({', '.join(kunci)}) {aksi}")
        return cur.rowcount


def catat_status(nama, info, conn=None):
    sql = ("INSERT INTO status_pipa (nama, waktu, info) VALUES (%s, now(), %s) "
           "ON CONFLICT (nama) DO UPDATE SET waktu = now(), info = EXCLUDED.info")
    jalankan(sql, (nama, json.dumps(info, default=str)), conn=conn)


def ada_ekstensi(conn, nama):
    with conn.cursor() as cur:
        cur.execute('SELECT 1 FROM pg_extension WHERE extname = %s', (nama,))
        return cur.fetchone() is not None
