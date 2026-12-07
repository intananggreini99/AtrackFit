// Pelacakan olahraga dan pengalihan rute real-time (A5): posisi, detak jantung, dosis, cek 500 m di depan tiap 30 detik.
import { G, buildPoly, evAt, medan, segAir } from './data';
import { apd, hrTarget, intName, sportName, thr, ve, vNow } from './fisiologi';
import { fmtKm, fmtN } from './format';
import { L } from './i18n';
import { catIdx, catName } from './ispu';
import { costFn, describe, dijkstra, namaRute, panjang } from './rute';
import { tanpaNama } from './jalan';

export function posXY(T) {
  const p = T.poly; let i = T.pi;
  while (i < p.cum.length - 2 && p.cum[i + 1] < T.pos) i++;
  T.pi = i;
  const f = (T.pos - p.cum[i]) / ((p.cum[i + 1] - p.cum[i]) || 1);
  T.si = p.si[Math.min(i + 1, p.si.length - 1)];
  return [p.xs[i] + (p.xs[i + 1] - p.xs[i]) * f, p.ys[i] + (p.ys[i + 1] - p.ys[i]) * f];
}

export function buatSesi(S, r) {
  const T = { r, poly: buildPoly(r), pos: 0, pi: 0, si: 0, t0: S.t, dose: 0, hr: 70, warn: 0, lastCheck: S.t, cool: 0, log: [], reroute: 0, above: 0, maxI: 0,
    done: false, paused: false, dPlan: r.dose, saved: 0, hrS: 0, pmS: 0, tS: 0, hrMax: 0, kat: new Map(), spl: [], sk: { km: 0, t: S.t, hr: 0, pm: 0, w: 0 }, sport: S.plan.sport, intens: S.plan.intens };
  const sp = S.plan.sport, it = S.plan.intens, nm = r.type, len = r.len;
  T.log.unshift({ t: S.t, txt: () => L(`Mulai ${sportName(sp).toLowerCase()} (${intName(it).toLowerCase()}) lewat "${namaRute(nm)}", ${fmtKm(len)}.`, `Started ${sportName(sp).toLowerCase()} (${intName(it).toLowerCase()}) on "${namaRute(nm)}", ${fmtKm(len)}.`) });
  return T;
}

const sisaDosis = (S, T, segs) => { const v = vNow(S.plan), vl = ve(S.prof, T.hr); return segs.reduce((a, s) => a + G.FP[s] * vl / 1000 * (panjang(s) / v / 60), 0); };

// satu langkah simulasi (dtSim detik). Mengembalikan {selesai, alert} perubahan untuk store.
export function langkah(S, dtSim) {
  const T = S.T, v = vNow(S.plan), h0 = T.hr, out = {};
  const t = S.t + dtSim / 60;
  out.t = t;
  out.medan = medan(t);
  T.pos = Math.min(T.poly.cum[T.poly.cum.length - 1], T.pos + v * dtSim);
  posXY(T);
  const s = T.r.segs[T.si] ?? T.r.segs[0], pm = G.FP[s];
  T.hr = h0 + (hrTarget(S.prof, S.plan.intens) + 0.04 * Math.max(0, pm - 35) - h0) * (1 - Math.exp(-dtSim / 60));
  T.dose += pm * ve(S.prof, T.hr) / 1000 * dtSim / 60;
  if (G.FI[s] >= thr(S.prof).warn) T.above += dtSim / 60;
  T.hrS += T.hr * dtSim; T.pmS += pm * dtSim; T.tS += dtSim; T.hrMax = Math.max(T.hrMax, T.hr); T.kat.set(s, Math.max(T.kat.get(s) ?? 0, G.FI[s]));
  const sk = T.sk; sk.hr += T.hr * dtSim; sk.pm += pm * dtSim; sk.w += dtSim;
  if (Math.floor(T.pos / 1000) > sk.km) { T.spl.push([+(t - sk.t).toFixed(2), Math.round(sk.hr / sk.w), +(sk.pm / sk.w).toFixed(1), 1000]); T.sk = { km: sk.km + 1, t, hr: 0, pm: 0, w: 0 }; }
  if (t - T.lastCheck >= 0.5) { T.lastCheck = t; Object.assign(out, cekDepan({ ...S, t })); }
  if (T.pos >= T.poly.cum[T.poly.cum.length - 1] - 0.5) { T.done = true; T.log.unshift({ t, txt: () => L('Selesai.', 'Finished.') }); out.alert = null; out.selesai = true; }
  return out;
}

// cek ruas 500 m di depan; bila dua kali berturut-turut di atas ambang, cari jalan lain (dosis turun >= 15%, jarak tambah <= 20%)
function cekDepan(S) {
  const T = S.T, p = T.poly, lim = T.pos + 500, seen = new Set(), th = thr(S.prof); let mx = 0, where = null; const out = {};
  for (let i = T.pi; i < p.cum.length && p.cum[i] <= lim; i++) { const s = T.r.segs[p.si[i]]; if (seen.has(s)) continue; seen.add(s); if (G.FI[s] > mx) { mx = G.FI[s]; where = s; } }
  T.maxI = Math.max(T.maxI, mx);
  if (mx >= th.warn) T.warn++; else { T.warn = 0; if (S.alert && S.alert.kind === 'warn') out.alert = null; }
  if (!(T.warn >= 2 && S.t >= T.cool)) return out;
  T.cool = S.t + 3;
  const segs = T.r.segs, nodes = T.r.nodes, idx = T.si, next = nodes[idx + 1], D = G.graf, nm0 = D.namaJalan[D.seg.nama[where]], nm = () => nm0 || tanpaNama();
  let hot = segs.indexOf(where, idx); if (hot < 0) hot = idx;
  let j = hot, acc = 0; while (j < segs.length - 1 && acc < 300) { j++; if (G.FI[segs[j]] >= th.warn) acc = 0; else acc += panjang(segs[j]); }
  const rejoin = nodes[j + 1], oldSub = segs.slice(idx + 1, j + 1), remLen = segs.slice(idx + 1).reduce((q, x) => q + panjang(x), 0);
  const msg = () => L(`${catName(catIdx(mx))} di ${nm()} (ISPU ${mx}), kurang dari 500 m di depan.`, `${catName(catIdx(mx))} on ${nm()} (ISPU ${mx}), less than 500 m ahead.`);
  const alt = next === rejoin || !oldSub.length ? null : dijkstra(next, rejoin, costFn(S, 0.3, th.warn));
  if (alt) {
    const dOld = sisaDosis(S, T, oldSub), dNew = sisaDosis(S, T, alt.segs), lOld = oldSub.reduce((q, x) => q + panjang(x), 0), lNew = alt.segs.reduce((q, x) => q + panjang(x), 0);
    if (dNew <= 0.85 * dOld && lNew - lOld <= 0.2 * remLen + 30) {
      const t0 = S.t;
      const apply = () => {
        const N = nodes.slice(0, idx + 2).concat(alt.nodes.slice(1), nodes.slice(j + 2)), Gs = segs.slice(0, idx + 1).concat(alt.segs, segs.slice(j + 1));
        T.r = describe(S, { nodes: N, segs: Gs }, T.r.type); T.poly = buildPoly(T.r); T.pi = 0; T.reroute++; T.saved += Math.max(0, dOld - dNew);
        const dl = Math.round(lNew - lOld), pc = () => fmtN(100 * (1 - dNew / dOld)), sg = `${dl >= 0 ? '+' : '−'}${Math.abs(dl)} m`;
        T.log.unshift({ t: t0, txt: () => L(`Rute diubah: hindari ${nm()}, dosis bagian terdampak −${pc()}%, jarak ${sg}.`, `Route changed: avoiding ${nm()}, dose on the affected stretch −${pc()}%, distance ${sg}.`) });
        return { kind: 'ok', title: () => L('Rute diubah', 'Route changed'), txt: () => L(`Menghindari ${nm()} (ISPU ${mx}). Dosis di bagian ini turun ${pc()}%, jarak ${sg}.`, `Avoiding ${nm()} (ISPU ${mx}). Dose on this stretch drops ${pc()}%, distance ${sg}.`) };
      };
      T.log.unshift({ t: S.t, txt: () => L('Peringatan: ', 'Alert: ') + msg() });
      if (S.prof.auto) out.alert = apply();
      else out.alert = { kind: 'ask', title: () => L('Udara buruk di depan', 'Poor air ahead'), txt: () => msg() + L(' Ganti rute?', ' Change route?'), apply };
      return out;
    }
  }
  const ad = apd(segAir(where, S.t), S.plan.intens, evAt(G.mid[2 * where], G.mid[2 * where + 1], S.t, true)[0], S.prof);
  out.alert = { kind: 'warn', title: () => L('Udara buruk di depan', 'Poor air ahead'), txt: () => `${msg()} ${L('Tidak ada jalan lain yang cukup lebih bersih.', 'No other road is clean enough.')} ${ad.txt}` };
  T.log.unshift({ t: S.t, txt: () => L('Peringatan: ', 'Alert: ') + msg() + L(' Rute tetap. ', ' Route kept. ') + ad.txt });
  return out;
}

function bisaMemutar(T, i) {
  const p = T.poly, px = p.xs[i], py = p.ys[i], segs = T.r.segs, nodes = T.r.nodes, hot = p.si[i], next = nodes[T.si + 1];
  let j = hot, acc = 0; while (j < segs.length - 1 && acc < 700) { j++; acc += panjang(segs[j]); }
  const rejoin = nodes[j + 1]; if (rejoin === next || hot <= T.si + 1) return false;
  const near = s => (G.mid[2 * s] - px) ** 2 + (G.mid[2 * s + 1] - py) ** 2 < 375 * 375, alt = dijkstra(next, rejoin, s => panjang(s) * (near(s) ? 60 : 1));
  if (!alt || alt.segs.some(near)) return false;
  const lOld = segs.slice(T.si + 1, j + 1).reduce((q, x) => q + panjang(x), 0), lNew = alt.segs.reduce((q, x) => q + panjang(x), 0), rem = segs.slice(T.si + 1).reduce((q, x) => q + panjang(x), 0);
  return lNew - lOld <= Math.min(500, 0.2 * rem);
}

// demo: lonjakan pembakaran sampah 600-3000 m di depan, di tempat yang masih bisa dihindari
export function suntikLonjakan(S) {
  const T = S.T; if (!T) return false; const p = T.poly; let best = -1, lastTry = -1e9;
  for (let i = T.pi; i < p.cum.length; i++) { const dd = p.cum[i] - T.pos; if (dd < 600) continue; if (dd > 3000) break; if (p.cum[i] - lastTry < 80) continue; lastTry = p.cum[i]; if (bisaMemutar(T, i)) { best = i; break; } }
  if (best < 0) { for (let i = T.pi; i < p.cum.length; i++) if (p.cum[i] - T.pos >= 700) { best = i; break; } }
  if (best < 0) { T.log.unshift({ t: S.t, txt: () => L('Demo: sisa rute terlalu pendek untuk memunculkan lonjakan.', 'Demo: the rest of the route is too short to place a spike.') }); return false; }
  const dist = Math.round(p.cum[best] - T.pos);
  G.userEv.push({ id: 'demo' + G.userEv.length, jenis: 'pembakaran_sampah', t0: S.t - 10, dur: 55, x: p.xs[best], y: p.ys[best], r: 150, pm: 190, no2: 10, co: 1400, drift: false });
  medan(S.t, true);
  T.log.unshift({ t: S.t, txt: () => L(`Demo: lonjakan polusi (pembakaran sampah) dimunculkan sekitar ${dist} m di depan.`, `Demo: a pollution spike (waste burning) placed about ${dist} m ahead.`) });
  return true;
}
