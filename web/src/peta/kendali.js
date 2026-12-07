// Jembatan antara store dan peta MapLibre: aksi store memanggil fungsi ini; MapView mengisinya saat peta siap.
export const kendali = {
  siap: false,
  peta: null,
  fitNodes: () => {},
  fokusNode: () => {},
  pusatkan: () => {},
  terbangKe: () => {},
  zoom: () => 13,
};
