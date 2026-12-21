/* fx.js: small, deterministic motion helpers for sets, characters and props.
 *
 * All motion is written onto the paused GSAP timeline (Fx.init(tl)), positions come from seeded RNGs: no Math.random,
 * no CSS animations, so every frame renders the same way every time.
 * Fx layers are full-frame divs (class "layer fx", data-k = parallax factor) so the camera moves them too, as long as
 * they're created before the camera is set (episode.js does that). Each has an inner div (.fx-in) for its own drift.
 *
 *   Fx.layer(shot, k, svg, {blend, opacity, static, before})   raw layer helper, returns the layer (layer.inner = .fx-in)
 *   Fx.float(targets, {t0, t1, y, x, rot, period, seed})        gentle looping bob (yoyo), for anything
 *   Fx.drift(layer, {t0, t1, x, y})                             slow linear slide of a whole layer
 *   Fx.particles(shot, {n, k, color, r, rise, t0, t1, seed, op, box})   rising motes / bokeh dots
 *   Fx.shapes(shot, {n, k, colors, kind, size, t0, t1, seed, op})       floating geometric shapes (circle|square|ring|plus|tri)
 *   Fx.sweep(shot, {t0, t1, color, op, angle, every})            a soft light band sweeping across the frame
 *   Fx.glowSVG({x, y, r, color, op})                            markup: soft radial glow
 *   Fx.pulse(targets, t, {scale, dur})                          one quick scale pulse (on a word)
 *   Fx.grain(sel, t0, t1, {fps, seed})                          stepped film grain (only if style.json look.grain > 0)
 */
(function(){
const NS = 'http://www.w3.org/2000/svg';
let tl = null, uid = 0;
const Fx = {};
const f1 = v => (+v).toFixed(1);
function rng(seed){ let a = seed >>> 0; return function(){ a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
Fx.rng = rng;
Fx.id = p => `fx-${p}-${++uid}`;
Fx.init = function(timeline){ tl = timeline; };

Fx.layer = function(shot, k, svg, o){ o = o || {}; const d = document.createElement('div');
  d.className = 'layer fx' + (o.cls ? ' ' + o.cls : ''); d.dataset.k = k; if (o.static) d.dataset.static = 1;
  if (o.blend) d.style.mixBlendMode = o.blend; if (o.opacity != null) d.style.opacity = o.opacity;
  const inner = document.createElement('div'); inner.className = 'fx-in';
  if (svg != null) inner.innerHTML = `<svg xmlns="${NS}" width="1080" height="1920" viewBox="0 0 1080 1920" overflow="visible">${svg}</svg>`;
  d.appendChild(inner); d.inner = inner;
  if (o.before) shot.insertBefore(d, o.before); else shot.appendChild(d); return d; };

Fx.float = function(targets, o){ o = Object.assign({ y: 10, x: 0, rot: 0, period: 3.2, seed: 1 }, o); const r = rng(o.seed);
  const els = typeof targets === 'string' ? document.querySelectorAll(targets) : (targets.length != null ? targets : [targets]);
  Array.from(els).forEach((el, i) => { const per = o.period * (.8 + .4 * r()), ph = r() * per, n = Math.ceil((o.t1 - o.t0 + ph) / per) + 1;
    tl.fromTo(el, { y: -o.y, x: -o.x, rotation: -o.rot, transformOrigin: '50% 50%' }, { y: o.y, x: o.x, rotation: o.rot, duration: per / 2, ease: 'sine.inOut', yoyo: true, repeat: n * 2 }, o.t0 - ph); }); };

Fx.drift = function(layer, o){ o = Object.assign({ x: -40, y: 0 }, o);
  tl.fromTo(layer.inner || layer, { x: 0, y: 0 }, { x: o.x, y: o.y, duration: o.t1 - o.t0, ease: 'none' }, o.t0); };

Fx.particles = function(shot, o){ o = Object.assign({ n: 40, k: .9, color: '#ffffff', r: [2, 6], rise: 160, op: [.15, .55], seed: 7, box: [-100, 0, 1180, 1920] }, o);
  const r = rng(o.seed); let s = '';
  for (let i = 0; i < o.n; i++) { const x = o.box[0] + r() * (o.box[2] - o.box[0]), y = o.box[1] + r() * (o.box[3] - o.box[1]);
    s += `<circle class="pt" cx="${f1(x)}" cy="${f1(y)}" r="${f1(o.r[0] + r() * (o.r[1] - o.r[0]))}" fill="${o.color}" opacity="${(o.op[0] + r() * (o.op[1] - o.op[0])).toFixed(2)}"/>`; }
  const L = Fx.layer(shot, o.k, s); const d = o.t1 - o.t0;
  tl.fromTo(L.inner, { y: 0 }, { y: -o.rise * d / 6, duration: d, ease: 'none' }, o.t0);
  Fx.float(L.querySelectorAll('.pt'), { t0: o.t0, t1: o.t1, y: 6, x: 8, period: 2.6, seed: o.seed + 1 });
  return L; };

const SHAPE = {
  circle: (x, y, s, c) => `<circle cx="${f1(x)}" cy="${f1(y)}" r="${f1(s / 2)}" fill="${c}"/>`,
  ring: (x, y, s, c) => `<circle cx="${f1(x)}" cy="${f1(y)}" r="${f1(s / 2)}" fill="none" stroke="${c}" stroke-width="${f1(s * .14)}"/>`,
  square: (x, y, s, c) => `<rect x="${f1(x - s / 2)}" y="${f1(y - s / 2)}" width="${f1(s)}" height="${f1(s)}" rx="${f1(s * .18)}" fill="${c}"/>`,
  plus: (x, y, s, c) => `<path d="M${f1(x - s / 2)},${f1(y)} L${f1(x + s / 2)},${f1(y)} M${f1(x)},${f1(y - s / 2)} L${f1(x)},${f1(y + s / 2)}" stroke="${c}" stroke-width="${f1(s * .2)}" stroke-linecap="round"/>`,
  tri: (x, y, s, c) => `<path d="M${f1(x)},${f1(y - s / 2)} L${f1(x + s / 2)},${f1(y + s / 2.4)} L${f1(x - s / 2)},${f1(y + s / 2.4)} Z" fill="${c}"/>`,
};
Fx.shapes = function(shot, o){ o = Object.assign({ n: 8, k: .6, colors: ['#ffffff'], kind: 'mix', size: [40, 120], op: .5, seed: 11, box: [-60, 120, 1140, 1500] }, o);
  const r = rng(o.seed); const kinds = Object.keys(SHAPE); let s = `<g opacity="${o.op}">`;
  for (let i = 0; i < o.n; i++) { const kd = o.kind === 'mix' ? kinds[Math.floor(r() * kinds.length)] : o.kind;
    const x = o.box[0] + r() * (o.box[2] - o.box[0]), y = o.box[1] + r() * (o.box[3] - o.box[1]), sz = o.size[0] + r() * (o.size[1] - o.size[0]);
    s += `<g class="shp">${SHAPE[kd](x, y, sz, o.colors[i % o.colors.length])}</g>`; }
  const L = Fx.layer(shot, o.k, s + '</g>');
  Fx.float(L.querySelectorAll('.shp'), { t0: o.t0, t1: o.t1, y: 14, rot: 8, period: 4, seed: o.seed + 3 });
  return L; };

Fx.sweep = function(shot, o){ o = Object.assign({ color: '#ffffff', op: .12, angle: 18, every: 3.5 }, o); const g = Fx.id('sw');
  const L = Fx.layer(shot, .3, `<defs><linearGradient id="${g}" x1="0" x2="1"><stop offset="0" stop-color="${o.color}" stop-opacity="0"/><stop offset=".5" stop-color="${o.color}" stop-opacity="${o.op}"/><stop offset="1" stop-color="${o.color}" stop-opacity="0"/></linearGradient></defs>
    <rect class="band" x="-700" y="-600" width="420" height="3200" fill="url(#${g})" transform="rotate(${o.angle} 540 960)"/>`, { blend: 'screen' });
  const band = L.querySelector('.band');
  for (let t = o.t0; t < o.t1; t += o.every) tl.fromTo(band, { x: 0 }, { x: 2300, duration: Math.min(o.every, 2.4), ease: 'power1.inOut', immediateRender: false }, t);
  return L; };

Fx.glowSVG = function(o){ o = Object.assign({ r: 300, color: '#ffffff', op: .5 }, o); const g = Fx.id('gl');
  return `<defs><radialGradient id="${g}"><stop offset="0" stop-color="${o.color}" stop-opacity="${o.op}"/><stop offset=".4" stop-color="${o.color}" stop-opacity="${o.op * .35}"/><stop offset="1" stop-color="${o.color}" stop-opacity="0"/></radialGradient></defs>
    <circle class="${o.cls || ''}" cx="${o.x}" cy="${o.y}" r="${o.r}" fill="url(#${g})"/>`; };

Fx.pulse = function(targets, t, o){ o = Object.assign({ scale: 1.12, dur: .35 }, o);
  tl.fromTo(targets, { scale: 1 }, { scale: o.scale, duration: o.dur * .35, ease: 'power2.out', immediateRender: false, transformOrigin: '50% 50%' }, t);
  tl.to(targets, { scale: 1, duration: o.dur * .65, ease: 'power2.inOut' }, t + o.dur * .35); };

Fx.grain = function(sel, t0, t1, o){ o = Object.assign({ fps: 12, seed: 3 }, o); const el = document.querySelector(sel); if (!el) return;
  const amt = +((window.STYLE || {}).look || {}).grain || 0; if (amt <= 0) { el.style.display = 'none'; return; }
  const svg = `<svg xmlns='http://www.w3.org/2000/svg' width='300' height='300'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/></filter><rect width='300' height='300' filter='url(#n)'/></svg>`;
  el.style.backgroundImage = `url("data:image/svg+xml;utf8,${encodeURIComponent(svg)}")`; el.style.opacity = Math.min(.3, amt);
  const r = rng(o.seed); for (let t = t0; t < t1; t += 1 / o.fps) tl.set(el, { backgroundPosition: `${Math.floor(r() * 300)}px ${Math.floor(r() * 300)}px` }, t); };

window.Fx = Fx;
})();
