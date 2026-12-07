"""Urai nama jalan menjadi jalan induk, nomor jalan, dan gang.

Nama jalan di RBI Kota Kediri dan OSM Kabupaten Kediri ditulis bebas, misalnya
"Jl. Semeru XII", "Jl. Bujel GG 2 Timur", "Jl. Sumber Rejeki Gang VI", "GG. Mursalim",
"Jl. KH. Wahid Hasyim 2B". Modul ini memecahnya menjadi:

- jalan_induk : nama jalan tanpa nomor dan gang ("Jl. Semeru", "Jl. Bujel")
- nomor_jalan : penomoran cabang jalan di akhir nama ("XII", "2B", "1")
- gang        : nama atau nomor gang, ditulis seragam "Gg. ..." ("Gg. 2 Timur")

Untuk nama yang hanya berisi gang ("GG. Mursalim"), jalan induk disimpulkan dari jalan
bernama yang tersambung langsung ke rangkaian ruas gang tersebut (dipilih yang terpanjang).

Pemakaian:
    python nama_jalan.py            # tambahkan kolom ke data/02_ruas_jalan.csv dan .geojson
"""
import json
import re
from collections import defaultdict

ROMAWI = r'(?:X{0,3}(?:IX|IV|V?I{0,3}))'
ARAH = r'(?:Timur|Barat|Utara|Selatan|Tengah|Atas|Bawah|Dalam|Luar)'
KOLOM_BARU = ['jalan_induk', 'nomor_jalan', 'gang']


def rapikan(nama):
    n = re.sub(r'\s+', ' ', str(nama or '')).strip()
    if not n:
        return ''
    n = re.sub(r'^(?:Jalan|JALAN|JL\.?|Jl\.?|jl\.?)\s*', 'Jl. ', n)
    n = re.sub(r'\b(?:GG\.?|Gg\.?|gg\.?|GANG|Gang|gang)\s*(?=\S)', 'Gg. ', n)
    n = re.sub(r'\b(?:GG\.?|Gg\.?|GANG|Gang)$', 'Gg.', n)
    return n.strip()


def urai(nama):
    """Kembalikan (jalan_induk, nomor_jalan, gang) dari satu nama jalan."""
    n = rapikan(nama)
    if not n:
        return '', '', ''
    gang = ''
    m = re.search(r'(?:^|\s)Gg\.\s*(.*)$', n)
    if m:
        isi = m.group(1).strip(' .-')
        gang = f'Gg. {isi}' if isi else ''
        n = n[:m.start()].strip(' ,-')
    nomor = ''
    m = re.match(rf'^(.*\S)\s+((?:(?=[IVX]){ROMAWI}\b|\d+)(?:\s?-?\s?[A-Z](?![A-Za-z]))?(?:\s+{ARAH})?)$', n)
    if m and m.group(1) != 'Jl.':
        n, nomor = m.group(1).strip(), m.group(2).strip()
    return n, nomor, gang


def tambah_kolom(df):
    """df: kolom segment_id, u, v, nama_jalan, panjang_m. Kembalikan DataFrame tiga kolom baru (urutan sama)."""
    import pandas as pd
    parts = [urai(x) for x in df['nama_jalan'].fillna('')]
    jalan = [p[0] for p in parts]
    nama = df['nama_jalan'].fillna('').tolist()
    u, v, L = df['u'].tolist(), df['v'].tolist(), df['panjang_m'].tolist()
    di_simpul = defaultdict(list)
    for i in range(len(df)):
        di_simpul[u[i]].append(i)
        di_simpul[v[i]].append(i)
    induk = list(jalan)
    sudah = set()
    for i in range(len(df)):
        if jalan[i] or not parts[i][2] or i in sudah:
            continue
        # rangkaian ruas gang bernama sama yang saling tersambung
        komp, tumpuk = {i}, [i]
        while tumpuk:
            k = tumpuk.pop()
            for nd in (u[k], v[k]):
                for j in di_simpul[nd]:
                    if j not in komp and nama[j] == nama[i]:
                        komp.add(j)
                        tumpuk.append(j)
        sudah |= komp
        skor = defaultdict(float)
        for k in komp:
            for nd in (u[k], v[k]):
                for j in di_simpul[nd]:
                    if j not in komp and jalan[j]:
                        skor[jalan[j]] += L[j]
        pilih = sorted(skor.items(), key=lambda t: (-t[1], t[0]))[0][0] if skor else ''
        for k in komp:
            induk[k] = pilih
    return pd.DataFrame({'jalan_induk': induk, 'nomor_jalan': [p[1] for p in parts], 'gang': [p[2] for p in parts]},
                        index=df.index)


def main(data_dir='data'):
    import pandas as pd
    p = f'{data_dir}/02_ruas_jalan.csv'
    df = pd.read_csv(p, keep_default_na=False, dtype={'nama_jalan': str})
    df = df.drop(columns=[c for c in KOLOM_BARU if c in df.columns])
    baru = tambah_kolom(df)
    pos = df.columns.get_loc('nama_jalan') + 1
    for k, c in enumerate(KOLOM_BARU):
        df.insert(pos + k, c, baru[c])
    df.to_csv(p, index=False)
    gp = f'{data_dir}/02_ruas_jalan.geojson'
    gj = json.load(open(gp))
    per = df.set_index('segment_id')[KOLOM_BARU].to_dict('index')
    for f in gj['features']:
        pr = f['properties']
        isi = {}
        for k, val in pr.items():
            if k in KOLOM_BARU:
                continue
            isi[k] = val
            if k == 'nama_jalan':
                isi.update(per[pr['segment_id']])
        f['properties'] = isi
    json.dump(gj, open(gp, 'w'))
    bernama = (df['nama_jalan'] != '').sum()
    print(f'{p}: {len(df)} ruas, {bernama} bernama | nomor_jalan {int((df["nomor_jalan"] != "").sum())}, '
          f'gang {int((df["gang"] != "").sum())}, jalan induk disimpulkan untuk '
          f'{int(((df["jalan_induk"] != "") & (df["gang"] != "") & df["nama_jalan"].str.match(r"^(GG|Gg|Gang|GANG)")).sum())} ruas gang')


if __name__ == '__main__':
    main()
