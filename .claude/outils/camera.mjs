#!/usr/bin/env node
// Caméra headless des Caves fantastiques : vue à la première personne d'une zone exportée par le scénario
// « vue » du simulateur (blocs réellement générés par Luanti), comme une capture F12.
//
// Usage : node .claude/outils/camera.mjs data/vue-<nom> --oeil x,y,z --regard x,y,z --sortie photo.png
//         [--fov 72] [--taille 1280x720] [--portee 190] [--ssaa 1] [--hud]
//         [--brume #rrggbb] [--brume-debut 0.4] [--saturation 1]
// Préparer d'abord l'atlas : python3 .claude/outils/vue.py atlas data/vue-<nom>
//
// Reproduit Luanti 5.18 : champ de vision vertical 72°, portée 190, courbe de lumière du moteur (lighting_alpha 0,
// beta 1.5, boost 0.2), lumière douce (moyenne des 4 nœuds autour de chaque sommet) avec occlusion ambiante,
// ombrage des faces (dessus 1, dessous 0.447, x 0.671, z 0.837), brume linéaire, plantes en croix, liquides
// translucides, nodebox, plaques murales (signlike), créatures (modèles B3D/OBJ), HUD en option.
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";

// ---------------------------------------------------------------------------- arguments
const argv = process.argv.slice(2);
const opt = { fov: 72, taille: "1280x720", portee: 190, ssaa: 1 };
let dir = null;
for (let a = 0; a < argv.length; a++) {
  const s = argv[a];
  if (s.startsWith("--")) {
    const k = s.slice(2);
    if (k === "hud") opt.hud = true;
    else opt[k] = argv[++a];
  } else dir = s;
}
if (!dir || !opt.oeil || !opt.regard || !opt.sortie) {
  console.error("Usage : node camera.mjs data/vue-<nom> --oeil x,y,z --regard x,y,z --sortie photo.png [options]");
  process.exit(2);
}
const num3 = (s) => s.split(",").map(Number);
const hex = (s) => { const h = s.replace("#", ""); return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16)); };

const vue = JSON.parse(fs.readFileSync(path.join(dir, "vue.json"), "utf8"));
const atlas = JSON.parse(fs.readFileSync(path.join(dir, "atlas.json"), "utf8"));
const amb = atlas.ambiance || {};
const FOG = hex(opt.brume || amb.brume || "#545454");
const FOG_START = Number(opt["brume-debut"] ?? amb.brume_debut ?? 0.4);
const SAT = Number(opt.saturation ?? amb.saturation ?? 1);
const RANGE = Number(opt.portee);
const SS = Math.max(1, Number(opt.ssaa) | 0);
const [OW, OH] = opt.taille.split("x").map(Number);
const WS = OW * SS, HS = OH * SS;

// ---------------------------------------------------------------------------- monde exporté
function inflate(name) {
  const buf = fs.readFileSync(path.join(dir, name));
  try { return zlib.inflateSync(buf); } catch { return zlib.inflateRawSync(buf); }
}
const [W, H, D] = vue.taille;
const P1 = vue.p1;
const raw = inflate("noeuds.bin.z");
const nodes = new Uint16Array(raw.length >> 1);
for (let i = 0; i < nodes.length; i++) nodes[i] = raw[2 * i] | (raw[2 * i + 1] << 8);
const light = new Uint8Array(inflate("lumiere.bin.z"));
const param2 = new Uint8Array(inflate("param2.bin.z"));
if (nodes.length !== W * H * D) throw new Error(`taille incohérente : ${nodes.length} nœuds pour ${W}×${H}×${D}`);

const AIR = 0, CUBE = 1, LIQ = 2, PLANT = 3, BOXES = 4, PLATE = 5;
const TYPES = { air: AIR, cube: CUBE, liquide: LIQ, plante: PLANT, boites: BOXES, plaque: PLATE };
const N = atlas.noeuds.length;
const type = new Uint8Array(N), transp = new Uint8Array(N), opaque = new Uint8Array(N), lum = new Uint8Array(N);
const opacity = new Float32Array(N);
const faces = new Array(N), boxes = new Array(N), avg = new Array(N);
const decode = (f) => f && { w: f.w, h: f.h, d: new Uint8Array(Buffer.from(f.rgba, "base64")) };
atlas.noeuds.forEach((e, id) => {
  type[id] = TYPES[e.type] ?? AIR;
  transp[id] = e.transparent ? 1 : 0;
  opaque[id] = type[id] === CUBE && !e.transparent ? 1 : 0;
  opacity[id] = e.opacite ?? 1;
  lum[id] = e.lumineux ? 1 : 0;
  faces[id] = (e.faces || []).map(decode);
  boxes[id] = (e.boites || []).map((b) => b.map((v, i) => v + 0.5));
  const f = faces[id][0];
  if (f) {
    let r = 0, g = 0, b = 0, n = 0;
    for (let i = 0; i < f.d.length; i += 4) if (f.d[i + 3] > 0) { r += f.d[i]; g += f.d[i + 1]; b += f.d[i + 2]; n++; }
    avg[id] = n ? [r / n, g / n, b / n] : [128, 128, 128];
  }
});

// courbe de lumière de Luanti (light.cpp, réglages par défaut)
const LUT = new Float32Array(16);
for (let i = 0; i < 15; i++) {
  const x = i / 15, a = 0 + 1.5 - 2, b = 3 - 0 - 1.5;
  const br = a * x * x * x + b * x * x + 0.2 * Math.exp(-((x - 0.5) ** 2) / (2 * 0.2 * 0.2));
  LUT[i] = Math.min(1, Math.max(0, br));
}
LUT[15] = 1;
const AO = [1, 0.82, 0.68, 0.56];

// ---------------------------------------------------------------------------- caméra
const eyeW = num3(opt.oeil), tgtW = num3(opt.regard);
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const norm = (v) => { const l = Math.hypot(...v) || 1; return [v[0] / l, v[1] / l, v[2] / l]; };
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const fwd = norm(sub(tgtW, eyeW));
const right = norm(cross([0, 1, 0], fwd));
const up = cross(fwd, right);
const focal = (HS / 2) / Math.tan((Number(opt.fov) * Math.PI / 180) / 2);
// coordonnées de grille : le nœud (x, y, z) occupe [x - 0.5, x + 0.5]
const G0 = [P1.x - 0.5, P1.y - 0.5, P1.z - 0.5];
const eye = sub(eyeW, G0);

const inside = (i, j, k) => i >= 0 && j >= 0 && k >= 0 && i < W && j < H && k < D;
const at = (i, j, k) => (k * H + j) * W + i;

function sample(f, u, v) { // -> [r, g, b, a] dans S
  const x = Math.min(f.w - 1, Math.max(0, (u * f.w) | 0)), y = Math.min(f.h - 1, Math.max(0, (v * f.h) | 0));
  const o = (y * f.w + x) * 4;
  S[0] = f.d[o]; S[1] = f.d[o + 1]; S[2] = f.d[o + 2]; S[3] = f.d[o + 3];
}
const S = [0, 0, 0, 0];

// lumière douce d'un sommet : nœuds non pleins autour du sommet, dans la couche devant la face
function vertexLight(fi, fj, fk, ax, ca, cb, fallback) {
  let sum = 0, n = 0, solid = 0;
  for (let oa = ca - 1; oa <= ca; oa++) for (let ob = cb - 1; ob <= cb; ob++) {
    let i = fi, j = fj, k = fk;
    if (ax === 0) { j += oa; k += ob; } else if (ax === 1) { i += oa; k += ob; } else { i += oa; j += ob; }
    if (!inside(i, j, k)) { sum += fallback; n++; continue; }
    const idx = at(i, j, k);
    if (opaque[nodes[idx]]) solid++; else { sum += light[idx]; n++; }
  }
  const l = n ? Math.round(sum / n) : fallback;
  return LUT[l] * AO[Math.min(3, solid)];
}

function faceLight(i, j, k, ax, step, fa, fb) {
  let fi = i, fj = j, fk = k;
  if (ax === 0) fi -= step; else if (ax === 1) fj -= step; else fk -= step;
  const fl = inside(fi, fj, fk) ? light[at(fi, fj, fk)] : 14;
  const l00 = vertexLight(fi, fj, fk, ax, 0, 0, fl), l10 = vertexLight(fi, fj, fk, ax, 1, 0, fl);
  const l01 = vertexLight(fi, fj, fk, ax, 0, 1, fl), l11 = vertexLight(fi, fj, fk, ax, 1, 1, fl);
  return (l00 * (1 - fa) + l10 * fa) * (1 - fb) + (l01 * (1 - fa) + l11 * fa) * fb;
}

const SHADE_TOP = 1, SHADE_BOTTOM = 0.447, SHADE_X = 0.671, SHADE_Z = 0.837;
// face touchée et coordonnées de texture d'un point (fx, fy, fz) de la face d'axe ax traversée dans le sens step
function faceUV(ax, step, fx, fy, fz) { // -> F = [indice de face, u, v, ombrage]
  if (ax === 1) { if (step < 0) { F[0] = 0; F[1] = fx; F[2] = 1 - fz; F[3] = SHADE_TOP; } else { F[0] = 1; F[1] = fx; F[2] = fz; F[3] = SHADE_BOTTOM; } }
  else if (ax === 0) { if (step < 0) { F[0] = 2; F[1] = fz; } else { F[0] = 3; F[1] = 1 - fz; } F[2] = 1 - fy; F[3] = SHADE_X; }
  else { if (step < 0) { F[0] = 4; F[1] = 1 - fx; } else { F[0] = 5; F[1] = fx; } F[2] = 1 - fy; F[3] = SHADE_Z; }
}
const F = [0, 0, 0, 0];
const clamp01 = (v) => (v < 0 ? 0 : v > 1 ? 1 : v);

// ---------------------------------------------------------------------------- lancer de rayons
const img = new Float32Array(WS * HS * 3);
const zbuf = new Float32Array(WS * HS).fill(Infinity);
const R = [0, 0, 0];
let centerInfo = null;

function trace(dx, dy, dz, record) {
  const ox = eye[0], oy = eye[1], oz = eye[2];
  let i = Math.floor(ox), j = Math.floor(oy), k = Math.floor(oz);
  const sx = dx > 0 ? 1 : -1, sy = dy > 0 ? 1 : -1, sz = dz > 0 ? 1 : -1;
  const tdx = dx ? Math.abs(1 / dx) : Infinity, tdy = dy ? Math.abs(1 / dy) : Infinity, tdz = dz ? Math.abs(1 / dz) : Infinity;
  let tmx = dx > 0 ? (i + 1 - ox) / dx : dx < 0 ? (ox - i) / -dx : Infinity;
  let tmy = dy > 0 ? (j + 1 - oy) / dy : dy < 0 ? (oy - j) / -dy : Infinity;
  let tmz = dz > 0 ? (k + 1 - oz) / dz : dz < 0 ? (oz - k) / -dz : Infinity;
  let t = 0, ax = -1;
  let ar = 0, ag = 0, ab = 0, T = 1, inLiq = -1, hitT = Infinity;
  let cr = 0, cg = 0, cb = 0, done = false;
  while (t < RANGE && inside(i, j, k)) {
    const idx = at(i, j, k), id = nodes[idx], ty = type[id];
    const tExit = Math.min(tmx, tmy, tmz);
    if (ty === LIQ) {
      if (inLiq !== id && ax >= 0) {
        const hx = ox + dx * t - i, hy = oy + dy * t - j, hz = oz + dz * t - k;
        const step = ax === 0 ? sx : ax === 1 ? sy : sz;
        faceUV(ax, step, clamp01(hx), clamp01(hy), clamp01(hz));
        const f = faces[id][F[0]];
        if (f) sample(f, F[1], F[2]); else { S[0] = 64; S[1] = 64; S[2] = 160; }
        if (lum[id]) { cr = S[0]; cg = S[1]; cb = S[2]; hitT = t; done = true; break; }
        const fa = ax === 0 ? hy : hx, fb = ax === 2 ? hy : hz;
        const br = faceLight(i, j, k, ax, step, clamp01(fa), clamp01(fb)) * F[3];
        const a = opacity[id];
        ar += T * a * S[0] * br; ag += T * a * S[1] * br; ab += T * a * S[2] * br;
        T *= 1 - a;
      } else if (inLiq === id) {
        const c = avg[id], br = LUT[light[idx]] * 0.6, k2 = 0.06;
        ar += T * k2 * c[0] * br; ag += T * k2 * c[1] * br; ab += T * k2 * c[2] * br;
        T *= 1 - k2;
      }
      inLiq = id;
      if (T < 0.02) { hitT = t; done = true; break; }
    } else {
      inLiq = -1;
      if (ty === CUBE && ax >= 0) {
        const hx = ox + dx * t - i, hy = oy + dy * t - j, hz = oz + dz * t - k;
        const step = ax === 0 ? sx : ax === 1 ? sy : sz;
        faceUV(ax, step, clamp01(hx), clamp01(hy), clamp01(hz));
        const f = faces[id][F[0]];
        if (f) {
          sample(f, F[1], F[2]);
          if (!(transp[id] && S[3] < 128)) {
            const fa = ax === 0 ? hy : hx, fb = ax === 2 ? hy : hz;
            const br = faceLight(i, j, k, ax, step, clamp01(fa), clamp01(fb)) * F[3];
            cr = S[0] * br; cg = S[1] * br; cb = S[2] * br; hitT = t; done = true;
            if (record) centerInfo = { noeud: atlas.noeuds[id].name, distance: t, pos: [i + P1.x, j + P1.y, k + P1.z] };
            break;
          }
        }
      } else if (ty === PLANT) {
        const lx = ox - i, lz = oz - k;
        let best = Infinity, bu = 0, bv = 0;
        const tryPlane = (tt, u) => {
          if (tt >= t - 1e-6 && tt <= tExit + 1e-6 && tt < best) {
            const py = oy + dy * tt - j;
            if (py >= 0 && py <= 1 && u >= 0 && u <= 1) {
              sample(faces[id][0], u, 1 - py);
              if (S[3] >= 128) { best = tt; bu = u; bv = 1 - py; }
            }
          }
        };
        if (dx !== dz) { const tt = -(lx - lz) / (dx - dz); tryPlane(tt, lx + dx * tt); }
        if (dx !== -dz) { const tt = (1 - lx - lz) / (dx + dz); tryPlane(tt, lx + dx * tt); }
        if (best < Infinity) {
          sample(faces[id][0], bu, bv);
          const br = LUT[light[idx]] * 0.85;
          cr = S[0] * br; cg = S[1] * br; cb = S[2] * br; hitT = best; done = true;
          if (record) centerInfo = { noeud: atlas.noeuds[id].name, distance: best, pos: [i + P1.x, j + P1.y, k + P1.z] };
          break;
        }
      } else if (ty === BOXES || ty === PLATE) {
        const lx = ox - i, ly = oy - j, lz = oz - k;
        let list = boxes[id];
        if (ty === PLATE) {
          const w = param2[idx] % 8, e = 0.05;
          list = [[[0, 1 - e, 0, 1, 1, 1], [0, 0, 0, 1, e, 1], [1 - e, 0, 0, 1, 1, 1], [0, 0, 0, e, 1, 1],
            [0, 0, 1 - e, 1, 1, 1], [0, 0, 0, 1, 1, e]][w] || [0, 0, 0, 1, e, 1]];
        }
        let best = Infinity, bax = 0, bstep = 1;
        for (const b of list) {
          let t0 = -Infinity, t1 = Infinity, a0 = 0, s0 = 1;
          const o = [lx, ly, lz], d = [dx, dy, dz];
          let ok = true;
          for (let c = 0; c < 3; c++) {
            if (Math.abs(d[c]) < 1e-12) { if (o[c] < b[c] || o[c] > b[c + 3]) { ok = false; break; } continue; }
            let ta = (b[c] - o[c]) / d[c], tb = (b[c + 3] - o[c]) / d[c];
            if (ta > tb) { const tmp = ta; ta = tb; tb = tmp; }
            if (ta > t0) { t0 = ta; a0 = c; s0 = d[c] > 0 ? 1 : -1; }
            if (tb < t1) t1 = tb;
          }
          if (!ok || t0 > t1 || t1 < t - 1e-6 || t0 > tExit + 1e-6) continue;
          const th = Math.max(t0, t);
          if (th < best) {
            const hx = clamp01(ox + dx * th - i), hy = clamp01(oy + dy * th - j), hz = clamp01(oz + dz * th - k);
            faceUV(a0, s0, hx, hy, hz);
            const f = ty === PLATE ? faces[id][0] : faces[id][F[0]];
            if (!f) continue;
            if (ty === PLATE) {
              const w = param2[idx] % 8;
              sample(f, w <= 1 ? hx : w <= 3 ? hz : hx, w <= 1 ? hz : 1 - hy);
            } else sample(f, F[1], F[2]);
            if (S[3] >= 128) { best = th; bax = a0; bstep = s0; R[0] = S[0]; R[1] = S[1]; R[2] = S[2]; }
          }
        }
        if (best < Infinity) {
          faceUV(bax, bstep, 0, 0, 0);
          const br = LUT[light[idx]] * (ty === PLATE ? 0.95 : F[3]);
          cr = R[0] * br; cg = R[1] * br; cb = R[2] * br; hitT = best; done = true;
          if (record) centerInfo = { noeud: atlas.noeuds[id].name, distance: best, pos: [i + P1.x, j + P1.y, k + P1.z] };
          break;
        }
      }
    }
    if (tmx < tmy) { if (tmx < tmz) { t = tmx; tmx += tdx; i += sx; ax = 0; } else { t = tmz; tmz += tdz; k += sz; ax = 2; } }
    else { if (tmy < tmz) { t = tmy; tmy += tdy; j += sy; ax = 1; } else { t = tmz; tmz += tdz; k += sz; ax = 2; } }
  }
  if (!done) { cr = FOG[0]; cg = FOG[1]; cb = FOG[2]; hitT = Infinity; }
  let r = ar + T * cr, g = ag + T * cg, b = ab + T * cb;
  if (hitT < Infinity) {
    const fs = FOG_START * RANGE, f = clamp01((hitT - fs) / (RANGE - fs));
    r += (FOG[0] - r) * f; g += (FOG[1] - g) * f; b += (FOG[2] - b) * f;
  }
  R[0] = r; R[1] = g; R[2] = b;
  return hitT;
}

const t0 = Date.now();
const eyeIdx = inside(...eye.map(Math.floor)) ? nodes[at(...eye.map(Math.floor))] : -1;
if (eyeIdx >= 0 && opaque[eyeIdx]) console.warn(`attention : l'œil est dans un bloc plein (${atlas.noeuds[eyeIdx].name})`);
let sky = 0;
for (let py = 0; py < HS; py++) {
  for (let px = 0; px < WS; px++) {
    const sx = (px + 0.5 - WS / 2) / focal, sy = (HS / 2 - (py + 0.5)) / focal;
    let dx = fwd[0] + right[0] * sx + up[0] * sy, dy = fwd[1] + right[1] * sx + up[1] * sy, dz = fwd[2] + right[2] * sx + up[2] * sy;
    const l = Math.hypot(dx, dy, dz); dx /= l; dy /= l; dz /= l;
    const center = px === (WS >> 1) && py === (HS >> 1);
    const th = trace(dx, dy, dz, center);
    const o = (py * WS + px) * 3;
    img[o] = R[0]; img[o + 1] = R[1]; img[o + 2] = R[2];
    if (th < Infinity) zbuf[py * WS + px] = th * (dx * fwd[0] + dy * fwd[1] + dz * fwd[2]); else sky++;
  }
}

// ---------------------------------------------------------------------------- créatures
let drawn = 0;
for (const c of atlas.creatures || []) {
  const m = c.modele && atlas.modeles[c.modele];
  if (!m) continue;
  const tex = decode(m.texture), V = m.sommets, T3 = m.triangles;
  const vsx = (c.visual_size?.x ?? 1) / 10, vsy = (c.visual_size?.y ?? c.visual_size?.x ?? 1) / 10;
  const cy = Math.cos(c.yaw || 0), sn = Math.sin(c.yaw || 0);
  const gi = Math.floor(c.pos.x - G0[0]), gj = Math.floor(c.pos.y - G0[1]), gk = Math.floor(c.pos.z - G0[2]);
  const lv = inside(gi, gj, gk) ? light[at(gi, gj, gk)] : 13;
  // posée sur le sol comme le moteur la fait tomber : bas de la boîte de collision sur le dessus du sol
  // (les nageurs et les volants restent où ils sont)
  const cb = c.collisionbox || [-0.5, -0.5, -0.5, 0.5, 0.5, 0.5];
  let originY = c.pos.y;
  if (inside(gi, gj, gk) && type[nodes[at(gi, gj, gk)]] !== LIQ) {
    for (let s = 0; s <= 4; s++) {
      if (inside(gi, gj - s, gk) && opaque[nodes[at(gi, gj - s, gk)]]) { originY = G0[1] + gj - s + 1 - cb[1]; break; }
    }
  }
  const br = LUT[Math.max(lv, 3)];
  const nv = V.length / 5, P = new Float32Array(nv * 3), UV = new Float32Array(nv * 2);
  let visible = false;
  for (let v = 0; v < nv; v++) {
    const x = V[5 * v] * vsx, y = V[5 * v + 1] * vsy, z = V[5 * v + 2] * vsx;
    const wx = c.pos.x + x * cy - z * sn, wy = originY + y, wz = c.pos.z + x * sn + z * cy;
    const rx = wx - eyeW[0], ry = wy - eyeW[1], rz = wz - eyeW[2];
    const vz = rx * fwd[0] + ry * fwd[1] + rz * fwd[2];
    P[3 * v] = WS / 2 + (rx * right[0] + ry * right[1] + rz * right[2]) * focal / vz;
    P[3 * v + 1] = HS / 2 - (rx * up[0] + ry * up[1] + rz * up[2]) * focal / vz;
    P[3 * v + 2] = vz;
    UV[2 * v] = V[5 * v + 3]; UV[2 * v + 1] = V[5 * v + 4];
    if (vz > 0.1 && vz < RANGE) visible = true;
  }
  if (!visible) continue;
  drawn++;
  for (let t = 0; t < T3.length; t += 3) {
    const a = T3[t], b = T3[t + 1], d = T3[t + 2];
    const za = P[3 * a + 2], zb = P[3 * b + 2], zd = P[3 * d + 2];
    if (za < 0.1 || zb < 0.1 || zd < 0.1) continue;
    const ax = P[3 * a], ay = P[3 * a + 1], bx = P[3 * b], by = P[3 * b + 1], dx2 = P[3 * d], dy2 = P[3 * d + 1];
    const area = (bx - ax) * (dy2 - ay) - (by - ay) * (dx2 - ax);
    if (Math.abs(area) < 1e-9) continue;
    // ombrage simple : orientation du triangle à l'écran (proxy de la normale)
    const shade = 0.78 + 0.22 * Math.min(1, Math.abs(area) / (Math.abs(area) + 50));
    const x0 = Math.max(0, Math.floor(Math.min(ax, bx, dx2))), x1 = Math.min(WS - 1, Math.ceil(Math.max(ax, bx, dx2)));
    const y0 = Math.max(0, Math.floor(Math.min(ay, by, dy2))), y1 = Math.min(HS - 1, Math.ceil(Math.max(ay, by, dy2)));
    for (let py = y0; py <= y1; py++) for (let px = x0; px <= x1; px++) {
      const qx = px + 0.5, qy = py + 0.5;
      let w0 = ((bx - qx) * (dy2 - qy) - (by - qy) * (dx2 - qx)) / area;
      let w1 = ((dx2 - qx) * (ay - qy) - (dy2 - qy) * (ax - qx)) / area;
      let w2 = 1 - w0 - w1;
      if (w0 < 0 || w1 < 0 || w2 < 0) continue;
      const iz = w0 / za + w1 / zb + w2 / zd, z = 1 / iz;
      const p = py * WS + px;
      if (z >= zbuf[p]) continue;
      const u = (w0 * UV[2 * a] / za + w1 * UV[2 * b] / zb + w2 * UV[2 * d] / zd) * z;
      const v = (w0 * UV[2 * a + 1] / za + w1 * UV[2 * b + 1] / zb + w2 * UV[2 * d + 1] / zd) * z;
      sample(tex, u - Math.floor(u), v - Math.floor(v));
      if (S[3] < 128) continue;
      zbuf[p] = z;
      const fs = FOG_START * RANGE, f = clamp01((z - fs) / (RANGE - fs)), k = br * shade;
      const o = p * 3;
      img[o] = S[0] * k + (FOG[0] - S[0] * k) * f; img[o + 1] = S[1] * k + (FOG[1] - S[1] * k) * f; img[o + 2] = S[2] * k + (FOG[2] - S[2] * k) * f;
    }
  }
}

// ---------------------------------------------------------------------------- image finale
const out = new Uint8Array(OW * OH * 3);
for (let y = 0; y < OH; y++) for (let x = 0; x < OW; x++) {
  let r = 0, g = 0, b = 0;
  for (let j = 0; j < SS; j++) for (let i = 0; i < SS; i++) {
    const o = ((y * SS + j) * WS + x * SS + i) * 3; r += img[o]; g += img[o + 1]; b += img[o + 2];
  }
  const n = SS * SS; r /= n; g /= n; b /= n;
  if (SAT !== 1) { const l = 0.299 * r + 0.587 * g + 0.114 * b; r = l + (r - l) * SAT; g = l + (g - l) * SAT; b = l + (b - l) * SAT; }
  const o = (y * OW + x) * 3;
  out[o] = Math.max(0, Math.min(255, Math.round(r))); out[o + 1] = Math.max(0, Math.min(255, Math.round(g))); out[o + 2] = Math.max(0, Math.min(255, Math.round(b)));
}

// HUD de Luanti : barre de 8 cases (48 px + marges de 4), cœurs (24 px), réticule
function blit(f, x0, y0, w, h) {
  if (!f) return;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const X = Math.round(x0 + x), Y = Math.round(y0 + y);
    if (X < 0 || Y < 0 || X >= OW || Y >= OH) continue;
    const tx = Math.min(f.w - 1, (x * f.w / w) | 0), ty = Math.min(f.h - 1, (y * f.h / h) | 0), s = (ty * f.w + tx) * 4;
    const a = f.d[s + 3] / 255; if (!a) continue;
    const o = (Y * OW + X) * 3;
    for (let c = 0; c < 3; c++) out[o + c] = Math.round(out[o + c] * (1 - a) + f.d[s + c] * a);
  }
}
if (opt.hud && atlas.hud) {
  const u = OH / 720, slot = 56 * u, pad = 4 * u, bw = slot * 8, bx = (OW - bw) / 2, by = OH - slot - 4 * u;
  blit(decode(atlas.hud.barre), bx, by, bw, slot);
  blit(decode(atlas.hud.barre_choisie), bx, by, slot, slot);  // cadre de la case choisie, sous l'objet
  (atlas.hud.objets || []).slice(0, 8).forEach((f, n) => blit(decode(f), bx + n * slot + pad, by + pad, slot - 2 * pad, slot - 2 * pad));
  const heart = decode(atlas.hud.coeur);
  for (let n = 0; n < 10; n++) blit(heart, OW / 2 - 265 * u + n * 24 * u, OH - 88 * u, 24 * u, 24 * u);
  const cx = OW >> 1, cy = OH >> 1, len = Math.round(10 * u), th = Math.max(1, Math.round(u));
  for (let d = -len; d <= len; d++) for (let e = -th; e < th; e++) {
    for (const [X, Y] of [[cx + d, cy + e], [cx + e, cy + d]]) {
      const o = (Y * OW + X) * 3; out[o] = 255 - out[o] * 0.1; out[o + 1] = 255 - out[o + 1] * 0.1; out[o + 2] = 255 - out[o + 2] * 0.1;
    }
  }
}

// PNG (RGB 8 bits)
function crc32(buf) {
  if (zlib.crc32) return zlib.crc32(buf) >>> 0;
  let c, crc = 0xffffffff;
  for (let n = 0; n < buf.length; n++) { c = (crc ^ buf[n]) & 0xff; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; crc = (crc >>> 8) ^ c; }
  return (crc ^ 0xffffffff) >>> 0;
}
function chunk(tag, data) {
  const len = Buffer.alloc(4); len.writeUInt32BE(data.length);
  const td = Buffer.concat([Buffer.from(tag), data]);
  const crc = Buffer.alloc(4); crc.writeUInt32BE(crc32(td));
  return Buffer.concat([len, td, crc]);
}
const rows = Buffer.alloc(OH * (OW * 3 + 1));
for (let y = 0; y < OH; y++) { rows[y * (OW * 3 + 1)] = 0; Buffer.from(out.buffer, y * OW * 3, OW * 3).copy(rows, y * (OW * 3 + 1) + 1); }
const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(OW, 0); ihdr.writeUInt32BE(OH, 4); ihdr[8] = 8; ihdr[9] = 2;
fs.mkdirSync(path.dirname(path.resolve(opt.sortie)), { recursive: true });
fs.writeFileSync(opt.sortie, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", ihdr),
  chunk("IDAT", zlib.deflateSync(rows, { level: 9 })), chunk("IEND", Buffer.alloc(0))]));
if (centerInfo && centerInfo.distance < 1.5) console.warn(`attention : l'objectif touche ${centerInfo.noeud} à ${centerInfo.distance.toFixed(1)} nœud (œil dans un feuillage ou collé à un mur ?)`);
const info = centerInfo ? `au centre : ${centerInfo.noeud} à ${centerInfo.distance.toFixed(1)} nœuds (${centerInfo.pos.join(", ")})` : "au centre : rien (brume)";
console.log(`${opt.sortie} : ${OW}×${OH}, ${((Date.now() - t0) / 1000).toFixed(1)} s, ciel/brume ${(100 * sky / (WS * HS)).toFixed(0)} %, ` +
  `${drawn} créatures visibles, ${info}`);
