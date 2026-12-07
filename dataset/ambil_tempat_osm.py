"""Ambil tempat dan nomor rumah dari OpenStreetMap (Overpass API) untuk Kota dan Kabupaten Kediri.

Jalankan di komputer yang terhubung ke internet (lingkungan pembuatan prototipe tidak bisa
mengakses Overpass). Hasilnya dibaca siapkan_tempat.py dan otomatis tampil di peta prototipe.

Keluaran:
    sumber/tempat_osm.geojson        sekolah, kantor, taman, ibadah, kesehatan, pasar, semua toko bernama (minimarket,
                                     warung, toko kelontong, bengkel, dll.), halte, dll. (bertitik tengah)
    sumber/nomor_rumah_osm.geojson   titik dengan addr:housenumber (nomor rumah/bangunan)

Pemakaian:
    python ambil_tempat_osm.py
    python siapkan_tempat.py
Data © kontributor OpenStreetMap, lisensi ODbL.
"""
import json
import time
import urllib.parse
import urllib.request

OVERPASS = 'https://overpass-api.de/api/interpreter'
BBOX = (-8.05, 111.75, -7.55, 112.40)   # selatan, barat, utara, timur

Q_TEMPAT = """[out:json][timeout:300];
(
  nwr["amenity"~"^(school|kindergarten|college|university|townhall|courthouse|police|fire_station|post_office|hospital|clinic|doctors|dentist|pharmacy|place_of_worship|marketplace|bus_station|fuel|bank|library|community_centre|restaurant|cafe|fast_food|grave_yard)$"]({b});
  nwr["office"~"^(government|administrative)$"]({b});
  nwr["leisure"~"^(park|garden|playground|pitch|stadium|sports_centre|swimming_pool|fitness_centre|track)$"]["name"]({b});
  nwr["tourism"~"^(museum|attraction|viewpoint|theme_park|zoo|hotel|guest_house|motel)$"]({b});
  nwr["shop"]["name"]({b});
  nwr["historic"]["name"]({b});
  nwr["landuse"="cemetery"]["name"]({b});
  nwr["waterway"="waterfall"]["name"]({b});
  node["highway"="bus_stop"]["name"]({b});
);
out center tags;"""

Q_NOMOR = """[out:json][timeout:300];
nwr["addr:housenumber"]({b});
out center tags;"""


def kategori(t):
    a, l, tr, sh = t.get('amenity'), t.get('leisure'), t.get('tourism'), t.get('shop')
    if a in ('school', 'kindergarten', 'college', 'university'):
        return 'sekolah'
    if a in ('townhall', 'courthouse', 'police', 'fire_station') or t.get('office') in ('government', 'administrative'):
        return 'kantor'
    if a == 'hospital':
        return 'rumah_sakit'
    if a in ('clinic', 'doctors', 'dentist', 'pharmacy'):
        return 'kesehatan'
    if a == 'place_of_worship':
        r = t.get('religion')
        return 'masjid' if r == 'muslim' else 'gereja' if r == 'christian' else 'ibadah_lain'
    if a == 'marketplace' or sh:
        return 'belanja'
    if a == 'bus_station' or t.get('highway') == 'bus_stop':
        return 'halte'
    if a in ('fuel', 'bank', 'post_office', 'library', 'community_centre'):
        return 'layanan'
    if a in ('restaurant', 'cafe', 'fast_food'):
        return 'kuliner'
    if a == 'grave_yard' or t.get('landuse') == 'cemetery':
        return 'makam'
    if l in ('park', 'garden', 'playground'):
        return 'taman'
    if l:
        return 'olahraga'
    if tr == 'museum' or t.get('historic'):
        return 'museum'
    if tr in ('hotel', 'guest_house', 'motel'):
        return 'penginapan'
    if t.get('waterway') == 'waterfall' or tr == 'viewpoint':
        return 'alam'
    if tr:
        return 'wisata'
    return 'lainnya'


def tanya(q):
    data = urllib.parse.urlencode({'data': q.replace('{b}', ','.join(map(str, BBOX)))}).encode()
    req = urllib.request.Request(OVERPASS, data=data, headers={'User-Agent': 'AtrackFit-penelitian/1.0'})
    with urllib.request.urlopen(req, timeout=400) as r:
        return json.load(r)['elements']


def koordinat(e):
    if e['type'] == 'node':
        return e['lon'], e['lat']
    c = e.get('center')
    return (c['lon'], c['lat']) if c else None


def alamat(t):
    jl, no = t.get('addr:street', ''), t.get('addr:housenumber', '')
    bagian = [f'{jl} No. {no}' if jl and no else jl or (f'No. {no}' if no else ''), t.get('addr:subdistrict') or t.get('addr:village', ''),
              t.get('addr:district', ''), t.get('addr:city', '')]
    return ', '.join(b for b in bagian if b)


def main():
    tempat = []
    for e in tanya(Q_TEMPAT):
        t, c = e.get('tags', {}), koordinat(e)
        nama = t.get('name') or t.get('name:id')
        if not c or not nama:
            continue
        tempat.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [round(c[0], 6), round(c[1], 6)]},
                       'properties': {'nama': nama, 'kategori': kategori(t), 'alamat': alamat(t),
                                      'sumber': 'OpenStreetMap', 'sumber_url': f'https://www.openstreetmap.org/{e["type"]}/{e["id"]}',
                                      'osm': f'{e["type"]}/{e["id"]}'}})
    json.dump({'type': 'FeatureCollection', 'features': tempat}, open('sumber/tempat_osm.geojson', 'w'), ensure_ascii=False)
    print('tempat OSM:', len(tempat))
    time.sleep(5)
    nomor = []
    for e in tanya(Q_NOMOR):
        t, c = e.get('tags', {}), koordinat(e)
        if c:
            nomor.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [round(c[0], 6), round(c[1], 6)]},
                          'properties': {'nomor': t['addr:housenumber'], 'jalan': t.get('addr:street', '')}})
    json.dump({'type': 'FeatureCollection', 'features': nomor}, open('sumber/nomor_rumah_osm.geojson', 'w'), ensure_ascii=False)
    print('nomor rumah OSM:', len(nomor))


if __name__ == '__main__':
    main()
