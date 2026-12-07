// Ikon garis (SVG). Ukuran default 18 px; ubah lewat className, mis. "size-6".
const Svg = ({ className = 'size-[18px]', children, vb = '0 0 24 24', ...p }) => (
  <svg viewBox={vb} aria-hidden="true" className={`shrink-0 fill-none stroke-current stroke-2 [stroke-linecap:round] [stroke-linejoin:round] ${className}`} {...p}>{children}</svg>
);

export const IkonSport = ({ k, className }) => ({
  lari: <Svg className={className}><circle cx="15" cy="4" r="2" /><path d="M6 20l4-5 3 2 1 4M8 11l3-3 4 1 2 4 3 1M11 8l-1 6" /></Svg>,
  bersepeda: <Svg className={className}><circle cx="5.5" cy="16.5" r="3.5" /><circle cx="18.5" cy="16.5" r="3.5" /><path d="M5.5 16.5L9 9h6l3.5 7.5M9 9l3 7.5L15 9M13 5h3" /></Svg>,
  jalan_kaki: <Svg className={className}><circle cx="13" cy="4" r="2" /><path d="M9 21l2-6 3 3v3M11 15l1-6-3 2-1 3M12 9l3 2 2 1" /></Svg>,
}[k]);
export const IkonGps = ({ className }) => <Svg className={className}><circle cx="12" cy="12" r="3.5" /><circle cx="12" cy="12" r="8" /><path d="M12 1.5v3M12 19.5v3M1.5 12h3M19.5 12h3" /></Svg>;
export const IkonGm = ({ className = 'size-[17px]' }) => <Svg className={className}><path d="M12 21s-6.5-6.2-6.5-11a6.5 6.5 0 0 1 13 0C18.5 14.8 12 21 12 21z" /><circle cx="12" cy="10" r="2.4" /></Svg>;
export const IkonAngin = ({ className = 'size-3.5' }) => <Svg className={className}><path d="M3 8h11a3 3 0 1 0-3-3M3 12h15a3 3 0 1 1-3 3M3 16h8" /></Svg>;
export const IkonJam = ({ className = 'size-3.5' }) => <Svg className={className}><circle cx="12" cy="12" r="8.5" /><path d="M12 7.5V12l3 2" /></Svg>;
export const IkonInfo = ({ className }) => <Svg className={className}><circle cx="12" cy="12" r="9" /><path d="M12 11v6M12 7.5v.5" /></Svg>;
export const IkonTutup = ({ className = 'size-5' }) => <Svg className={className}><path d="M6 6l12 12M18 6 6 18" /></Svg>;
export const IkonKiri = ({ className }) => <Svg className={className}><path d="M15 5l-7 7 7 7" /></Svg>;
export const IkonKanan = ({ className }) => <Svg className={className}><path d="M9 5l7 7-7 7" /></Svg>;
export const IkonPanah = ({ className = 'size-4' }) => <Svg className={className}><path d="M9 6l6 6-6 6" /></Svg>;
export const Panah = ({ a }) => (Math.abs(a) > 155
  ? <Svg vb="0 0 16 16" className="size-[22px] stroke-tinta"><path d="M5 14V6a3 3 0 0 1 6 0v6M8 9l3 3 3-3" /></Svg>
  : <Svg vb="0 0 16 16" className="size-[22px] stroke-tinta" style={{ transform: `rotate(${Math.round(-a)}deg)` }}><path d="M8 14V3M4 7l4-4 4 4" /></Svg>);
export const NAV = {
  udara: <Svg className="size-[22px]"><path d="M3 8h11a3 3 0 1 0-3-3M3 12h15a3 3 0 1 1-3 3M3 16h8" /></Svg>,
  rute: <Svg className="size-[22px]"><circle cx="6" cy="18" r="2.5" /><circle cx="18" cy="6" r="2.5" /><path d="M8.5 18H15a3 3 0 0 0 0-6H9a3 3 0 0 1 0-6h6.5" /></Svg>,
  aktivitas: <Svg className="size-[22px]"><path d="M3 12h4l3-7 4 14 3-7h4" /></Svg>,
  riwayat: <Svg className="size-[22px]"><path d="M4 20V10M10 20V4M16 20v-7M22 20H2" /></Svg>,
  profil: <Svg className="size-[22px]"><circle cx="12" cy="8" r="4" /><path d="M4 21c1-4 4-6 8-6s7 2 8 6" /></Svg>,
};
export const PETA_IKON = {
  zin: <Svg><path d="M12 5v14M5 12h14" /></Svg>,
  zout: <Svg><path d="M5 12h14" /></Svg>,
  basis: <Svg><path d="M12 3 2.5 8 12 13l9.5-5z" /><path d="m2.5 12 9.5 5 9.5-5" /><path d="m2.5 16 9.5 5 9.5-5" /></Svg>,
  fit: <Svg><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" /></Svg>,
  ikuti: <Svg><circle cx="12" cy="12" r="4" /><path d="M12 2v4M12 18v4M2 12h4M18 12h4" /></Svg>,
  info: <Svg><circle cx="12" cy="12" r="9" /><path d="M12 11v6M12 7.5v.5" /></Svg>,
};
