"""Peta ringkas dataset: seluruh Kota dan Kabupaten Kediri (kiri) dan Kota Kediri (kanan).

    python peta_preview.py data data/00_peta_wilayah.png
"""
import json
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.collections import LineCollection
from shapely.geometry import shape

D = sys.argv[1]; OUT = sys.argv[2]
K = sys.argv[3] if len(sys.argv) > 3 else f'{D}/../kebenaran_simulasi'
kec = json.load(open(f'{D}/01_batas_kecamatan.geojson'))['features']
desa = json.load(open(f'{D}/01_wilayah_studi.geojson'))['features']
ruas = json.load(open(f'{D}/02_ruas_jalan.geojson'))['features']
z = np.load(f'{K}/medan_polusi_ruas_jam.npz')
jam = pd.to_datetime(pd.Series(z['waktu'])).dt.hour.values
pagi = dict(zip(z['segment_id'], (z['pm25_x10'][jam == 7] / 10.0).mean(axis=0)))
reg = pd.read_csv(f'{D}/06_registri_perangkat.csv')
W = {'arteri': 1.8, 'kolektor_primer': 1.5, 'kolektor_sekunder': 1.3, 'lokal': 0.7, 'lingkungan': 0.45, 'setapak': 0.3}
segs = [f['geometry']['coordinates'] for f in ruas]
vals = np.array([pagi[f['properties']['segment_id']] for f in ruas])
lws = np.array([W[f['properties']['kelas']] for f in ruas])

fig, axs = plt.subplots(1, 2, figsize=(14, 7.2), dpi=130, gridspec_kw={'width_ratios': [1.35, 1]})
for ax, (x0, x1, y0, y1), skala in [(axs[0], (111.78, 112.43, -8.03, -7.58), 0.8), (axs[1], (111.96, 112.07, -7.875, -7.765), 1.6)]:
    for f in kec:
        g = shape(f['geometry'])
        kota = f['properties']['kabupaten_kota'] == 'Kota Kediri'
        for p in (g.geoms if g.geom_type == 'MultiPolygon' else [g]):
            xy = np.array(p.exterior.coords)
            ax.fill(xy[:, 0], xy[:, 1], color='#e3ebe7' if kota else '#f1f3f1', zorder=0)
            ax.plot(xy[:, 0], xy[:, 1], color='#8fa39c', lw=0.8, zorder=1)
    for f in desa:
        if f['properties']['koridor_uji']:
            g = shape(f['geometry'])
            for p in (g.geoms if g.geom_type == 'MultiPolygon' else [g]):
                xy = np.array(p.exterior.coords)
                ax.plot(xy[:, 0], xy[:, 1], color='#0e5a61', lw=1.1, ls='--', zorder=2)
    lc = LineCollection(segs, array=vals, cmap='YlOrRd', linewidths=lws * skala, zorder=3, clim=(25, 60))
    ax.add_collection(lc)
    ax.scatter(reg.lon, reg.lat, s=22 * skala, c='#1d4ed8', edgecolor='white', linewidth=0.8, zorder=6)
    if ax is axs[1]:
        for _, n in reg.iterrows():
            if x0 < n.lon < x1 and y0 < n.lat < y1:
                ax.annotate(n.device_id.replace('ATF-KDR-', ''), (n.lon, n.lat), xytext=(4, 3), textcoords='offset points', fontsize=7,
                            color='#1d4ed8', weight='bold', zorder=7, path_effects=[pe.withStroke(linewidth=2.2, foreground='white')])
    for f in kec:
        c = shape(f['geometry']).representative_point()
        if x0 < c.x < x1 and y0 < c.y < y1:
            ax.text(c.x, c.y, f['properties']['kecamatan'], fontsize=7.5 if ax is axs[0] else 9, ha='center', color='#33413d', zorder=8,
                    path_effects=[pe.withStroke(linewidth=2.5, foreground='white')])
    ax.set_xlim(x0, x1); ax.set_ylim(y0, y1)
    ax.set_aspect(1 / np.cos(np.radians(7.82)))
    ax.tick_params(labelsize=7); ax.grid(alpha=0.15); ax.ticklabel_format(useOffset=False, style='plain')
axs[0].set_title('Seluruh Kota dan Kabupaten Kediri: 29 kecamatan, ' + f'{len(ruas):,}'.replace(',', '.') + ' ruas, 43 perangkat', fontsize=10)
axs[1].set_title('Kota Kediri; garis putus = koridor uji lapangan', fontsize=10)
cb = fig.colorbar(lc, ax=axs, shrink=0.6, pad=0.01); cb.set_label('PM2.5 rata-rata pukul 07.00 (µg/m³), data simulasi')
fig.savefig(OUT, bbox_inches='tight')
