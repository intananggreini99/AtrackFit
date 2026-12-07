// Keadaan aplikasi (zustand) dan semua aksi pengguna. Data besar ada di lib/data.js (objek G).
import { create } from 'zustand';
import { kirimSesi, hapusSesiDemo } from './lib/api';
import { G, medan, nearestNode, toLL, toXY } from './lib/data';
import { catIdx } from './lib/ispu';
import { hhmm, tglObj } from './lib/format';
import { L, aturBahasa, bahasa } from './lib/i18n';
import { bacaKoordinat } from './lib/google';
import { buatSesi, langkah, posXY, suntikLonjakan } from './lib/lacak';
import { histList, histRoute, minOff, offOf, simpanDemo } from './lib/riwayat';
import { adaptRoute, customRoute, recommend } from './lib/rute';
import { steps, subRoute } from './lib/jalan';
import { kendali } from './peta/kendali';

const PROFIL = { nama: 'Intan', usia: 42, jk: 'P', rentan: false, kondisi: { asma: false, jantung: false, lansia: false, hamil: false }, auto: true, n95: true, goggles: false, strava: false, hc: true, target: 20 };

export const useApp = create((set, get) => {
  const S = get;
  const naik = k => ({ [k]: S()[k] + 1 });
  const hitungCustom = (cust = S().cust) => ({ cust: { ...cust, route: customRoute(S(), cust), key: G.fieldKey } });
  const rencanaUlang = () => {
    const s = S(), out = {};
    if (s.rmode === 'rek' && s.planned) { out.cands = recommend(s); out.sel = 0; }
    if (s.cust.pts.length >= 2) Object.assign(out, hitungCustom());
    return out;
  };
  const fitRiwayat = () => {
    const s = S(); if (s.tab !== 'riwayat' || !G.HM) return;
    const sel = s.hist.sel && G.H.find(h => h.id === s.hist.sel), list = sel ? [sel] : histList(s);
    if (list.length) kendali.fitNodes(list.map(histRoute));
  };
  const catatSesi = () => {
    const s = S(), T = s.T; if (!T || T.hid || T.pos < 50) return;
    const sk = T.sk, sisa = T.pos - sk.km * 1000; if (sisa >= 50 && sk.w > 0) T.spl.push([+(s.t - sk.t).toFixed(2), Math.round(sk.hr / sk.w), +(sk.pm / sk.w).toFixed(1), Math.round(sisa)]);
    const segs = T.r.segs.slice(0, T.si + 1), d = tglObj(G.D.meta.tanggal); d.setMinutes(Math.round(T.t0));
    const h = { id: 'demo-' + Date.now().toString(36), demo: true, mulai: `${G.D.meta.tanggal}T${hhmm(T.t0)}`, d, jenis: T.sport, jarak: Math.round(T.pos), durasi: +(s.t - T.t0).toFixed(1),
      hr: Math.round(T.hrS / (T.tS || 1)), hr_maks: Math.round(T.hrMax), pm25: +(T.pmS / (T.tS || 1)).toFixed(1), dosis: +T.dose.toFixed(1), dosis_pilih: +T.dPlan.toFixed(1), dosis_terpendek: null,
      alih: +T.saved.toFixed(1), reroute: T.reroute, atas: +T.above.toFixed(1), rating: null, kec: G.KEC[G.segKec[segs[0]]], n0: T.r.nodes[0], n1: T.r.nodes[Math.min(T.si + 1, T.r.nodes.length - 1)],
      ruas: segs, kat: segs.map(x => catIdx(T.kat.get(x) ?? G.FI[x])), split: T.spl };
    G.H.push(h); G.H.sort((a, b) => a.d - b.d); simpanDemo(); T.hid = h.id;
    if (s.api) kirimSesi(h);
    set(naik('histVer'));
  };
  const keStart = (n, sumber) => {
    const s = S();
    set({ plan: { ...s.plan, start: n }, startSrc: sumber, picking: null, cands: s.planned ? recommend({ ...s, plan: { ...s.plan, start: n } }) : [], sel: 0 });
  };

  return {
    siap: false, galat: '', lang: bahasa(), tab: 'udara', t: 990, loc: 0, picking: null,
    plan: { sport: 'lari', start: 0, dist: 5, intens: 'sedang' }, rmode: 'rek', cust: { pts: [], clean: false, route: null }, cands: [], sel: 0, planned: false,
    prof: PROFIL, T: null, tick: 0, follow: true, alert: null, speed: 30, namaTitik: new Map(), kartu: null,
    hist: { mode: 'minggu', off: 0, sport: 'semua', sel: null }, gps: null, gpsStatus: 'idle', startSrc: 'bawaan', koorErr: '', info: null, baseOpen: false, ispuJalan: true,
    sorot: null, jlOpen: false, wilLL: null, wilKec: -1, wilSorot: null, dataVer: 0, fieldVer: 0, histVer: 0, api: null, tManual: false,

    // ---------- data
    dataSiap: t => {
      const D = G.D, pick = nm => D.titik.find(x => x.nama.startsWith(nm))?.node;
      medan(t, true);
      set({ siap: true, t, loc: pick('Jl. Dhoho') ?? D.titik[0].node, plan: { ...S().plan, start: pick('Mojoroto, Kec. Mojoroto') ?? D.titik[0].node }, ...naik('dataVer'), fieldVer: S().fieldVer + 1 });
    },
    udaraBaru: () => { const s = S(); medan(s.t, true); set({ ...naik('dataVer'), fieldVer: s.fieldVer + 1, ...rencanaUlang() }); },
    tempatSiap: () => set(naik('dataVer')),
    riwayatSiap: () => { set(naik('histVer')); fitRiwayat(); },
    aturApi: api => set({ api }),
    galatData: pesan => set({ galat: pesan }),

    // ---------- umum
    setLang: l => { if (l === bahasa()) return; aturBahasa(l); set({ lang: l }); },
    setTab: tab => { set({ tab, picking: null, kartu: null, ...(tab !== 'udara' ? { wilSorot: null } : {}) }); if (tab === 'riwayat') setTimeout(fitRiwayat, 0); },
    ubahJam: t => { medan(t, true); set({ t, tManual: true, ...naik('fieldVer'), ...rencanaUlang() }); },
    jamOtomatis: t => { const s = S(); if (s.T || s.tManual) return; if (medan(t)) set({ t, ...naik('fieldVer') }); else set({ t }); },
    tutupAlert: () => set({ alert: null }),
    terimaAlert: () => { const a = S().alert; if (a?.apply) set({ alert: a.apply(), ...naik('tick') }); },
    tutupKartu: () => set({ kartu: null }),
    aturInfo: info => set({ info }),
    aturBaseOpen: v => set({ baseOpen: v }),
    aturIspuJalan: v => set({ ispuJalan: v }),
    aturJlOpen: v => set({ jlOpen: v }),
    aturIkuti: v => set({ follow: v }),

    // ---------- peta
    ketuk: n => {
      const s = S(); if (s.T) return;
      if (s.tab === 'rute' && s.rmode === 'sendiri') {
        const c = s.cust, k = c.pts.length, loop = k >= 2 && c.pts[k - 1] === c.pts[0]; if (k >= 12) return;
        if ((loop ? c.pts[k - 2] : c.pts[k - 1]) === n) return;
        const pts = c.pts.slice(); if (loop) pts.splice(k - 1, 0, n); else pts.push(n);
        set(hitungCustom({ ...c, pts }));
      } else if (s.tab === 'rute') keStart(n, 'manual');
      else if (s.tab === 'udara') set({ loc: n });
    },
    klikPeta: (lon, lat) => {
      const s = S();
      if (s.tab === 'udara' && !s.T) set({ wilLL: [lon, lat], wilKec: -1, wilSorot: null });
      const [x, y] = toXY(lon, lat); S().ketuk(nearestNode(x, y));
    },
    pilihTempat: i => {
      const s = S(), p = G.TP.list[i], [x, y] = [p.x, p.y], n = nearestNode(x, y);
      const nt = new Map(s.namaTitik); nt.delete(n); nt.set(n, i); if (nt.size > 60) nt.delete(nt.keys().next().value);
      let aksi = '';
      if (!s.T) {
        if (s.tab === 'rute' && s.rmode === 'sendiri') {
          const k = s.cust.pts.length, loop = k >= 2 && s.cust.pts[k - 1] === s.cust.pts[0];
          aksi = k && (loop ? s.cust.pts[k - 2] : s.cust.pts[k - 1]) === n ? L('Tempat ini sudah menjadi titik terakhir', 'This place is already the last point')
            : k >= 12 ? L('Titik sudah 12, hapus satu dulu', 'Already 12 points; remove one first') : k === 0 ? L('Dipakai sebagai start', 'Set as start')
              : loop ? L(`Ditambahkan sebagai checkpoint ${k - 1}`, `Added as checkpoint ${k - 1}`) : L('Ditambahkan sebagai finish', 'Added as finish') + (k >= 2 ? L(`; titik sebelumnya menjadi checkpoint ${k - 1}`, `; the previous point becomes checkpoint ${k - 1}`) : '');
        } else if (s.tab === 'rute') aksi = L('Dipakai sebagai start', 'Set as start');
        else if (s.tab === 'udara') aksi = L('Kualitas udara di sekitar tempat ini ditampilkan di bawah', 'Air quality around this place is shown below');
      }
      const kartu = { i, aksi, id: Date.now() };
      set({ kartu, namaTitik: nt });
      setTimeout(() => { if (S().kartu === kartu) set({ kartu: null }); }, 12000);
      if (!s.T) S().ketuk(n);
    },
    geser: (key, n) => {
      const s = S();
      if (key === 'rs') keStart(n, 'manual');
      else if (key[0] === 'c') {
        const c = s.cust, i = +key.slice(1), k = c.pts.length, loop = k >= 2 && c.pts[k - 1] === c.pts[0], pts = c.pts.slice();
        pts[i] = n; if (i === 0 && loop) pts[k - 1] = n;
        set(hitungCustom({ ...c, pts }));
      }
    },
    sorotDesa: (j, buka) => {
      const f = G.D.desaPoly.features[j]; if (!f) return;
      const ki = G.D.kecamatan.features.findIndex(g => g.properties.nama === f.properties.kec && g.properties.kab === f.properties.kab);
      set({ wilSorot: { d: j, k: ki }, ...(buka ? { wilLL: [f.properties.lx, f.properties.ly] } : {}) }); kendali.terbangKe(f.properties.bbox);
    },
    sorotKec: (i, buka) => {
      const f = G.D.kecamatan.features[i]; if (!f) return;
      set({ wilSorot: { d: -1, k: i }, ...(buka ? { wilKec: S().wilKec === i ? -1 : i } : {}) }); kendali.terbangKe(f.properties.bbox);
    },

    // ---------- rencana rute
    aturPlan: (k, v) => { set({ plan: { ...S().plan, [k]: v } }); set(rencanaUlang()); },
    aturRmode: v => {
      const s = S(); const out = { rmode: v, picking: null };
      if (v === 'sendiri' && !s.cust.pts.length && s.gps && s.gpsStatus === 'ok' && s.startSrc === 'gps') Object.assign(out, hitungCustom({ ...s.cust, pts: [s.gps.n] }));
      set(out);
    },
    aturJarak: v => set({ plan: { ...S().plan, dist: v } }),
    jarakSelesai: () => { const s = S(); if (s.planned) { const cands = recommend(s); set({ cands, sel: 0 }); kendali.fitNodes(cands); } },
    rencanakan: () => { const s = S(); medan(s.t); const cands = recommend(s); set({ cands, sel: 0, planned: true }); kendali.fitNodes(cands); },
    pilihKandidat: i => set({ sel: i }),
    sorotLangkah: k => {
      const s = S(), r = s.T || s.tab !== 'rute' ? null : (s.rmode === 'rek' ? s.cands[s.sel] : s.cust.route); if (!r) return;
      const sorot = s.sorot && s.sorot.r === r && s.sorot.k === k ? null : { r, k };
      set({ sorot }); if (sorot) kendali.fitNodes([subRoute(r, steps(r)[k])]);
    },
    sesuaikan: () => { const s = S(), r = s.cands[s.sel]; if (!r) return; set({ rmode: 'sendiri', ...hitungCustom(adaptRoute(r, r.type)) }); },
    custLoop: () => { const c = S().cust; set(hitungCustom({ ...c, pts: [...c.pts, c.pts[0]] })); },
    custUndo: () => { const c = S().cust; set(hitungCustom({ ...c, pts: c.pts.slice(0, -1) })); },
    custHapus: () => set({ cust: { pts: [], clean: S().cust.clean, route: null } }),
    custBersih: v => set(hitungCustom({ ...S().cust, clean: v, fixed: null })),
    custSegarkan: () => set(hitungCustom()),
    cariStart: v => {
      const s = S(), hit = G.D.titik.find(x => x.nama === v), tp = !hit && G.TP ? G.TP.list.find(p => `${p.nama}, ${p.desa}` === v) : null;
      if (!hit && !tp) return;
      const n = hit ? hit.node : nearestNode(tp.x, tp.y), nt = new Map(s.namaTitik); if (tp) nt.set(n, tp.i);
      set({ plan: { ...s.plan, start: n }, startSrc: 'manual', cands: [], planned: false, namaTitik: nt }); kendali.fokusNode(n);
    },

    // ---------- olahraga
    mulaiRute: r => {
      if (!r) return;
      const T = buatSesi(S(), r);
      set({ T, alert: null, follow: true, tab: 'aktivitas', picking: null, kartu: null, ...naik('tick') });
      const [x, y] = posXY(T); kendali.pusatkan(toLL(x, y), 14.5);
    },
    lanjut: dtNyata => {
      const s = S(), T = s.T; if (!T || T.done || T.paused) return;
      const o = langkah(s, dtNyata * s.speed);
      const upd = { t: o.t, ...naik('tick') };
      if (o.medan) upd.fieldVer = s.fieldVer + 1;
      if ('alert' in o) upd.alert = o.alert;
      set(upd);
      if (o.selesai) catatSesi();
    },
    jeda: () => { const T = S().T; if (T) { T.paused = !T.paused; set(naik('tick')); } },
    selesai: () => { const s = S(), T = s.T; if (!T) return; T.done = true; T.log.unshift({ t: s.t, txt: () => L('Selesai.', 'Finished.') }); set({ alert: null, ...naik('tick') }); catatSesi(); },
    lonjakan: () => { const s = S(); suntikLonjakan(s); set({ ...naik('tick'), ...naik('fieldVer') }); },
    aturKecepatan: v => set({ speed: v }),
    olahragaLagi: () => { G.userEv = []; const s = S(); medan(s.t, true); set({ T: null, alert: null, ...naik('fieldVer') }); S().setTab('rute'); },

    // ---------- lokasi pengguna (Geolocation API) sebagai titik start awal
    deteksiLokasi: paksa => {
      if (S().T) return;
      if (!('geolocation' in navigator)) return set({ gpsStatus: 'tidak_ada' });
      if (!window.isSecureContext) return set({ gpsStatus: 'tidak_aman' });
      const pp = document.permissionsPolicy || document.featurePolicy;
      try { if (pp && pp.allowsFeature && !pp.allowsFeature('geolocation')) return set({ gpsStatus: 'blokir' }); } catch (e) { /* abaikan */ }
      set({ gpsStatus: 'mencari' });
      navigator.geolocation.getCurrentPosition(
        p => S().terimaLokasi(p.coords.longitude, p.coords.latitude, p.coords.accuracy, 'gps', paksa),
        e => {
          let bingkai = false; try { bingkai = window.self !== window.top; } catch (x) { bingkai = true; }
          set({ gpsStatus: e.code === 1 ? (/polic/i.test(e.message || '') || bingkai ? 'blokir' : 'tolak') : e.code === 3 ? 'habis' : 'gagal' });
        },
        { enableHighAccuracy: true, timeout: 15000, maximumAge: 60000 });
    },
    terimaLokasi: (lon, lat, acc, src, paksa) => {
      const [x, y] = toXY(lon, lat), n = nearestNode(x, y), d = Math.hypot(G.NX[n] - x, G.NY[n] - y);
      const gps = { lon, lat, x, y, acc, src, n, d };
      if (d > 3000) return set({ gps, koorErr: '', gpsStatus: 'luar' });
      const s = S(), out = { gps, koorErr: '', gpsStatus: 'ok' };
      if (!s.T && (paksa || s.startSrc === 'bawaan')) {
        const nt = new Map(s.namaTitik); nt.delete(n);
        Object.assign(out, { plan: { ...s.plan, start: n }, loc: n, startSrc: 'gps', namaTitik: nt, sel: 0 });
        set(out);
        set({ cands: S().planned ? recommend(S()) : [] });
        if (S().rmode === 'sendiri' && !S().cust.pts.length) set(hitungCustom({ ...S().cust, pts: [n] }));
        kendali.pusatkan([lon, lat], 15);
        return;
      }
      set(out);
    },
    pakaiKoordinat: teks => {
      const q = bacaKoordinat(teks);
      if (!q) return set({ koorErr: L('Format tidak dikenali. Contoh: -7.8166, 112.0118', 'Format not recognised. Example: -7.8166, 112.0118') });
      S().terimaLokasi(q.lon, q.lat, null, 'koordinat', true);
    },
    gpsCustom: () => { const s = S(); if (s.gps && s.gpsStatus === 'ok') { set(hitungCustom({ ...s.cust, pts: [s.gps.n] })); kendali.pusatkan([s.gps.lon, s.gps.lat], 15); } },

    // ---------- riwayat
    histAtur: (perubahan, fit = true) => { set({ hist: { ...S().hist, ...perubahan } }); if (fit) setTimeout(fitRiwayat, 0); },
    histPrev: () => { const h = S().hist; S().histAtur({ off: Math.max(minOff(h.mode, S().t), h.off - 1) }); },
    histNext: () => { const h = S().hist; S().histAtur({ off: Math.min(0, h.off + 1) }); },
    bukaSesi: id => {
      const s = S(), h = G.H.find(x => x.id === id); if (!h) return;
      const hist = { ...s.hist, sel: id, off: offOf(h.d, s.hist.mode, s.t), sport: s.hist.sport !== 'semua' && s.hist.sport !== h.jenis ? 'semua' : s.hist.sport };
      set({ hist }); if (s.tab !== 'riwayat') S().setTab('riwayat'); else setTimeout(fitRiwayat, 0);
    },
    ulangSesi: () => {
      const s = S(), h = G.H.find(x => x.id === s.hist.sel); if (!h) return;
      const r = histRoute(h), f = { k: 'ulang', sp: h.jenis, tgl: h.mulai };
      set({ plan: { ...s.plan, sport: h.jenis, dist: Math.max(1, Math.min(21, Math.round(h.jarak / 500) / 2)) }, T: s.T && !s.T.done ? s.T : null, hist: { ...s.hist, sel: null }, rmode: 'sendiri' });
      medan(S().t);
      set(hitungCustom(adaptRoute(r, f)));
      S().setTab('rute');
      if (S().cust.route) kendali.fitNodes([S().cust.route]);
    },
    hapusDemo: () => { G.H = G.H.filter(h => !h.demo); simpanDemo(); if (S().api) hapusSesiDemo(); set({ hist: { ...S().hist, sel: null }, ...naik('histVer') }); },

    // ---------- profil
    aturProf: (k, v) => { set({ prof: { ...S().prof, [k]: v } }); set(rencanaUlang()); },
    aturKondisi: (k, v) => {
      const p = S().prof, kondisi = { ...p.kondisi, [k]: v };
      set({ prof: { ...p, kondisi, rentan: Object.values(kondisi).some(Boolean) } }); set(rencanaUlang());
    },
  };
});

export const S = () => useApp.getState();
