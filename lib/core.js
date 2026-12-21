/* core.js: the episode engine (one paused GSAP timeline, fully deterministic so the renderer can seek any frame).
 *
 *   Kit.init(plan)                      plan = PLAN from make_episode.py (END, W words, GROUPS captions, shots...)
 *   Kit.layer(shot, k, svg, cls)        full-frame SVG layer with parallax factor k (0 = far away, 1 = character plane)
 *   Kit.cam(shot, t0, dur, a, b, ease, ox, oy)       parallax camera ({s, x, y} for the k=1 plane)
 *   Kit.camera(shot, spec, t0, t1)      named moves: push, pull, push_fast, pan_left, pan_right, parallax, tilt_up,
 *                                       tilt_down, drift, shake, punch, rack (all keep moving: no dead-static frames)
 *   Kit.transition(type, prevId, nextId, t, opts)    crossfade | cut | black | flash | wipe | slide | zoom
 *   Kit.captions()                      karaoke caption groups; colours, font, size and highlight mode from style.json
 *   Kit.wt(word, n) / Kit.wend(word, n) word start / end time (n-th occurrence)
 *   Kit.at(shot, v, dflt)               a cue inside a shot: seconds from the shot start, 'word', 'word#2' or 'end-0.5'
 * Sets, characters and props plug into Kit.tl (see registry.js and episode.js).
 */
(function(){
const NS = 'http://www.w3.org/2000/svg';
const Kit = { NS, qa: { shots: [], sfx: [] } };
function rng(seed){ let a = seed>>>0; return function(){ a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
Kit.rng = rng;
Kit.f1 = v => (+v).toFixed(1);
Kit.smooth = x => x <= 0 ? 0 : x >= 1 ? 1 : x * x * (3 - 2 * x);
Kit.style = () => window.STYLE || {};
Kit.palette = () => (Kit.style().look || {}).palette || {};

Kit.init = function(plan){ Kit.plan = plan; Kit.W = plan.W; Kit.END = plan.END;
  const tl = Kit.tl = gsap.timeline({ paused: true, defaults: { lazy: false } });
  // never insert at a negative time: GSAP would shift the whole timeline (and its playhead) to make room
  ['to', 'from', 'fromTo', 'set', 'add', 'call'].forEach(m => { const f = tl[m].bind(tl);
    tl[m] = function(...a){ const i = m === 'fromTo' ? 3 : m === 'call' ? 2 : m === 'add' ? 1 : 2; if (typeof a[i] === 'number' && a[i] < 0) a[i] = 0; return f(...a); }; });
  Fx.init(tl); return tl; };

const norm = s => s.replace(/[^a-z0-9']/gi, '').replace(/'/g, '').toLowerCase();
Kit.wordIdx = function(word, n, from){ let c = 0; const w0 = norm(word);
  for (let i = from || 0; i < Kit.W.length; i++) if (norm(Kit.W[i].text) === w0) { c++; if (c === (n || 1)) return i; }
  return -1; };
Kit.wt = (word, n, from) => { const i = Kit.wordIdx(word, n, from); if (i < 0) throw new Error('word not found: ' + word); return Kit.W[i].start; };
Kit.wend = (word, n, from) => { const i = Kit.wordIdx(word, n, from); if (i < 0) throw new Error('word not found: ' + word); return Kit.W[i].end; };
Kit.at = function(shot, v, dflt){ if (v == null) return dflt; if (typeof v === 'number') return shot.t0 + v;
  const m = /^end([+-][\d.]+)?$/.exec(v); if (m) return shot.t1 + (m[1] ? +m[1] : 0);
  const [w, n] = String(v).split('#'); const i = Kit.wordIdx(w, +(n || 1), shot.w0); return i >= 0 && i <= shot.w1 + 2 ? Kit.W[i].start : dflt; };

// ---- layers + the parallax camera -------------------------------------------------------------------------------------
Kit.layer = function(shot, k, svg, cls){ const d = document.createElement('div'); d.className = 'layer' + (cls ? ' ' + cls : ''); d.dataset.k = k;
  d.innerHTML = `<svg xmlns="${NS}" width="1080" height="1920" viewBox="0 0 1080 1920">${svg}</svg>`; shot.appendChild(d); return d; };
Kit.cam = function(shot, t0, dur, a, b, ease, ox, oy){
  shot.querySelectorAll(':scope > .layer').forEach(L => { const k = parseFloat(L.dataset.k); if (L.dataset.static) return;
    L.style.transformOrigin = `${ox || 540}px ${oy || 1100}px`;
    const f = v => ({ scale: 1 + (v.s - 1) * k, x: (v.x || 0) * k, y: (v.y || 0) * k });
    Kit.tl.fromTo(L, f(a), Object.assign(f(b), { duration: dur, ease: ease || 'none' }), t0); }); };

// named camera moves. spec: 'push' or {move:'push', amount, at:'word', focus:[x,y]}
Kit.camera = function(shot, spec, t0, t1, sh){ spec = typeof spec === 'string' ? { move: spec } : (spec || { move: 'push' });
  const mv = spec.move || 'push', A = spec.amount == null ? 1 : spec.amount, d = t1 - t0;
  const [ox, oy] = spec.focus || [shot.focus ? shot.focus[0] : 540, shot.focus ? shot.focus[1] : 1150];
  let a = { s: 1, x: 0, y: 0 }, b = { s: 1 + .07 * A, x: 0, y: 0 }, ease = 'sine.inOut';
  if (mv === 'pull') { a = { s: 1 + .09 * A, x: 0, y: 0 }; b = { s: 1, x: 0, y: 0 }; }
  else if (mv === 'pan_left') { a = { s: 1.06, x: -70 * A, y: 0 }; b = { s: 1.08, x: 70 * A, y: 0 }; }
  else if (mv === 'pan_right') { a = { s: 1.06, x: 70 * A, y: 0 }; b = { s: 1.08, x: -70 * A, y: 0 }; }
  else if (mv === 'parallax') { a = { s: 1.05, x: 110 * A, y: 0 }; b = { s: 1.07, x: -110 * A, y: 0 }; ease = 'none'; }
  else if (mv === 'tilt_up') { a = { s: 1.07, x: 0, y: -90 * A }; b = { s: 1.09, x: 0, y: 90 * A }; }
  else if (mv === 'tilt_down') { a = { s: 1.07, x: 0, y: 90 * A }; b = { s: 1.09, x: 0, y: -90 * A }; }
  else if (mv === 'drift') { a = { s: 1.01, x: 25, y: 0 }; b = { s: 1.04, x: -25, y: 0 }; }
  else if (mv === 'push_fast') { a = { s: 1, x: 0, y: 0 }; b = { s: 1 + .16 * A, x: 0, y: 0 }; ease = 'power2.in'; }
  if (spec.from) a = Object.assign({}, a, spec.from); if (spec.to) b = Object.assign({}, b, spec.to);
  Kit.cam(sh, t0, d, a, b, spec.ease || ease, ox, oy);
  shot.camState = { a, b, ox, oy, t0, d, ease: spec.ease || ease };
  if (mv === 'shake' || spec.shake) Kit.shake(sh, Kit.at(shot, spec.at, t0 + d * .35), spec.dur || .9, spec.strength || 14 * A);
  if (mv === 'punch' || spec.punch) Kit.punch(sh, Kit.at(shot, spec.at, t0 + d * .4), spec.strength || .1);
  if (mv === 'rack' || spec.rack) Kit.rack(sh, t0, t1, Kit.at(shot, spec.at, t0 + d * .45));
  return shot.camState; };
// shake: seeded jitter on the whole shot (scaled up a little so the edges never show)
Kit.shake = function(sh, t, dur, px){ const r = rng(Math.round(t * 1000)); const tl = Kit.tl;
  tl.set(sh, { scale: 1.04, transformOrigin: '540px 960px' }, t);
  for (let u = 0; u < dur; u += 1 / 24) { const f = 1 - u / dur; tl.set(sh, { x: (r() - .5) * 2 * px * f, y: (r() - .5) * 2 * px * f, rotation: (r() - .5) * .8 * f }, t + u); }
  tl.set(sh, { x: 0, y: 0, rotation: 0, scale: 1 }, t + dur); };
// punch-in: a quick zoom on a word, eased back a little
Kit.punch = function(sh, t, amt){ const tl = Kit.tl;
  tl.fromTo(sh, { scale: 1, transformOrigin: '540px 1000px' }, { scale: 1 + amt, duration: .18, ease: 'power3.out', immediateRender: false }, t);
  tl.to(sh, { scale: 1 + amt * .6, duration: .8, ease: 'sine.inOut' }, t + .18); };
// rack focus: far layers start sharp and near ones soft, then focus pulls to the near (character) plane at t
Kit.rack = function(sh, t0, t1, t){ const tl = Kit.tl;
  sh.querySelectorAll(':scope > .layer').forEach(L => { const k = +L.dataset.k; if (L.classList.contains('fx')) return;
    const far = k < .5, near = k >= .7; if (!far && !near) return;
    const b0 = near ? 7 : 0, b1 = near ? 0 : 5;
    tl.set(L, { filter: `blur(${b0}px)` }, t0); tl.to(L, { filter: `blur(${b1}px)`, duration: .7, ease: 'sine.inOut' }, t); }); };

// ---- transitions between shots --------------------------------------------------------------------------------------
// every shot div is opacity 0 by default; transition(type, prev, next, t) brings `next` in around time t.
Kit.transition = function(type, prev, next, t, o){ o = o || {}; const tl = Kit.tl; const P = prev ? '#' + prev : null, N = '#' + next;
  type = type || 'crossfade';
  if (!P) { tl.set(N, { opacity: 1 }, 0); tl.fromTo('#fadeblk', { opacity: 1 }, { opacity: 0, duration: .5 }, 0); return { t0: 0, t1: .5 }; }
  if (type === 'cut') { tl.set(N, { opacity: 1 }, t); tl.set(P, { opacity: 0 }, t + .01); return { t0: t, t1: t }; }
  if (type === 'black') { const d = o.dur || .32; tl.to('#fadeblk', { opacity: 1, duration: d, ease: 'power1.in' }, t - d);
    tl.set(N, { opacity: 1 }, t); tl.set(P, { opacity: 0 }, t + .01); tl.to('#fadeblk', { opacity: 0, duration: d + .1, ease: 'power1.out' }, t + .02); return { t0: t - d, t1: t + d + .1, black: true }; }
  if (type === 'flash') { tl.fromTo('#flash', { opacity: 0 }, { opacity: .9, duration: .07, ease: 'none', immediateRender: false }, t - .07);
    tl.set(N, { opacity: 1 }, t); tl.set(P, { opacity: 0 }, t + .01); tl.to('#flash', { opacity: 0, duration: .45, ease: 'power2.out' }, t); return { t0: t - .07, t1: t + .45 }; }
  if (type === 'wipe') { const d = o.dur || .45;   // the new shot is revealed by a soft-edged diagonal wipe
    tl.set(N, { opacity: 1, clipPath: 'polygon(0% 0%, 0% 0%, -20% 100%, -20% 100%)' }, t - d / 2);
    tl.to(N, { clipPath: 'polygon(0% 0%, 120% 0%, 100% 100%, -20% 100%)', duration: d, ease: 'power2.inOut' }, t - d / 2);
    tl.set(N, { clipPath: 'none' }, t + d / 2 + .01); tl.set(P, { opacity: 0 }, t + d / 2 + .02); return { t0: t - d / 2, t1: t + d / 2 }; }
  if (type === 'slide') { const d = o.dur || .45;  // the new shot pushes the old one out to the left
    tl.set(N, { opacity: 1 }, t - d / 2); tl.fromTo(N, { xPercent: 100 }, { xPercent: 0, duration: d, ease: 'power3.inOut', immediateRender: false }, t - d / 2);
    tl.to(P, { xPercent: -35, duration: d, ease: 'power3.inOut' }, t - d / 2); tl.set(P, { opacity: 0, xPercent: 0 }, t + d / 2 + .01); return { t0: t - d / 2, t1: t + d / 2 }; }
  if (type === 'zoom') { const d = o.dur || .4;    // punch through: old shot scales up and fades, new one settles in
    tl.to(P, { scale: 1.25, opacity: 0, duration: d, ease: 'power2.in', transformOrigin: '540px 960px' }, t - d / 2);
    tl.fromTo(N, { opacity: 0, scale: .9, transformOrigin: '540px 960px' }, { opacity: 1, scale: 1, duration: d, ease: 'power2.out', immediateRender: false }, t - d / 2);
    tl.set(P, { scale: 1 }, t + d / 2 + .02); return { t0: t - d / 2, t1: t + d / 2 }; }
  const d = o.dur || .4; // crossfade
  tl.fromTo(N, { opacity: 0 }, { opacity: 1, duration: d, ease: 'none', immediateRender: false }, t - d / 2); tl.set(P, { opacity: 0 }, t + d / 2 + .01);
  return { t0: t - d / 2, t1: t + d / 2 }; };

// ---- karaoke captions -------------------------------------------------------------------------------------------------
// style.json captions: upcoming / current / spoken / emphasis colours; highlight 'color' (current word changes colour)
// or 'box' (current word sits on a coloured box); uppercase; outline_px; shadow; size; rows_y[0] = default row.
Kit.captions = function(){ const tl = Kit.tl, caps = document.getElementById('caps'); const P = Kit.plan; const C = Kit.style().captions || {};
  const emph = new Set((P.emphasis || []).map(i => +i));
  const up = C.upcoming || '#c3c8d0', cur = C.current || '#ffd23f', done = C.spoken || '#ffffff', em = C.emphasis || cur, box = C.highlight === 'box';
  P.GROUPS.forEach((g, gi) => { const d = document.createElement('div'); d.className = 'cap'; d.id = 'cap' + gi;
    if (g.y) d.style.top = g.y + 'px';
    d.innerHTML = g.words.map((w, i) => `<span id="cw${gi}_${i}">${w.text}</span>`).join(''); caps.appendChild(d);
    tl.fromTo(d, { opacity: 0, y: 6 }, { opacity: 1, y: 0, duration: .08, immediateRender: false }, g.t0);
    tl.set(d, { opacity: 0 }, 0);
    g.words.forEach((w, i) => { const s = '#cw' + gi + '_' + i;
      if (box) { tl.set(s, { color: up, backgroundColor: 'rgba(0,0,0,0)' }, 0);
        tl.set(s, { color: C.box_text || '#14161a', backgroundColor: C.box_color || cur }, w.start);
        tl.set(s, { color: emph.has(w.i) ? em : done, backgroundColor: 'rgba(0,0,0,0)' }, w.off); }
      else { tl.set(s, { color: up }, 0); tl.set(s, { color: cur }, w.start); tl.set(s, { color: emph.has(w.i) ? em : done }, w.off); } });
    tl.fromTo(d, { opacity: 1 }, { opacity: 0, duration: .07, immediateRender: false }, Math.max(g.t0 + .1, g.t1 - .07)); }); };

// comment call-to-action end card (story `cta:`; voiced as the last line). A plain panel in your palette.
Kit.cta = function(c){ const tl = Kit.tl, END = Kit.END; const root = document.getElementById('root'); const P = Kit.palette();
  const d = document.createElement('div'); d.id = 'cta';
  const n = s => (s || '').toLowerCase().replace(/[^a-z0-9]/g, '');
  const title = (c.title || '').split(' ').map(w => c.accent && n(w) === n(c.accent) ? `<span class="ac">${w}</span>` : w).join(' ');
  d.innerHTML = `<div class="ct">${title}</div><div class="cs">${c.sub || ''}</div>` + (c.foot || c.handle ? `<div class="cf">${c.foot || ''}${c.handle ? ' ' + c.handle : ''}</div>` : '');
  root.insertBefore(d, document.getElementById('caps'));
  const t = c.t; tl.set(d, { opacity: 0 }, 0);
  tl.to('#fadeblk', { opacity: .35, duration: .5 }, t - .1);
  tl.fromTo(d, { opacity: 0, y: 60 }, { opacity: 1, y: 0, duration: .5, ease: 'power3.out', immediateRender: false }, t);
  tl.to(d, { scale: 1.03, duration: Math.max(.5, END - t - .5), ease: 'sine.inOut' }, t + .5);
  Kit.qa.sfx.push({ t: t + .05, name: 'swish' }); };

Kit.finish = function(){ const tl = Kit.tl, END = Kit.END;
  if (Kit.plan.cta) Kit.cta(Kit.plan.cta);
  tl.to('#fadeblk', { opacity: 1, duration: .6 }, END - .6);
  Fx.grain('#grain', 0, END, { fps: 12, seed: 3 });
  Kit.captions();
  tl.set({}, {}, END);
  window.__timelines = window.__timelines || {}; window.__timelines['main'] = tl;
  window.__kit = Kit; };

window.Kit = Kit;
})();
