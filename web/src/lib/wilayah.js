// Detail wilayah: desa/kelurahan dan kecamatan resmi (kode Kemendagri) di titik yang diketuk.
function diPoligon(g, x, y) {
  const ringIn = r => {
    let c = false;
    for (let i = 0, j = r.length - 1; i < r.length; j = i++) {
      const [xi, yi] = r[i], [xj, yj] = r[j];
      if (((yi > y) !== (yj > y)) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c;
    }
    return c;
  };
  const poly = p => ringIn(p[0]) && !p.slice(1).some(ringIn);
  return g.type === 'Polygon' ? poly(g.coordinates) : g.type === 'MultiPolygon' ? g.coordinates.some(poly) : false;
}
export function wilayahDi(lon, lat, fc) {
  const fs = fc.features;
  for (let i = 0; i < fs.length; i++) {
    const b = fs[i].properties.bbox;
    if (b && (lon < b[0] || lon > b[2] || lat < b[1] || lat > b[3])) continue;
    if (diPoligon(fs[i].geometry, lon, lat)) return i;
  }
  return -1;
}
