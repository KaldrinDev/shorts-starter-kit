/* episode.js: turns PLAN (made by make_episode.py from story.yaml) into shots on the one GSAP timeline.
 * Per shot: set (+ light preset) -> props -> characters -> set foreground -> camera -> transition.
 * Records what it built in Kit.qa (moving layers per shot, faces for the caption check, SFX cues and ambience for the mix).
 * Optional per-episode hooks: window.EXTRA[name](ctx, env, handles) for a line with `custom: name` in story.yaml.
 *
 * Built-in character actions (story `action:` / `actions:`, each with an optional `at:` word cue):
 *   enter (slides in, `from: left|right`), exit, jump, bounce, nod, shake, spin, pop (scales in), shrink, grow,
 *   wave (.arm-r), point (.arm-r), walk (`to: x`), tilt, hide (fade out), show (fade in)
 * Built-in prop options: pop: 'word' (scales in on the word), float: true, spin: true, glow: '#hex', s, x, y, spot, plane
 */
(function(){
const Episode = {};

Episode.build = function(P){ const tl = Kit.init(P); const root = document.getElementById('root');
  P.shots.forEach((S, i) => { const sh = document.createElement('div'); sh.className = 'shot'; sh.id = 'sh' + i; root.insertBefore(sh, document.getElementById('grain')); });
  P.shots.forEach((S, i) => buildShot(S, i));
  P.shots.forEach((S, i) => { const r = Kit.transition(i ? (S.transition || 'crossfade') : null, i ? 'sh' + (i - 1) : null, 'sh' + i, S.t0);
    Kit.qa.shots[i].tin = r; if (i && S.transition && !['crossfade', 'cut'].includes(S.transition)) Kit.qa.sfx.push({ t: S.t0, name: 'tr_' + S.transition }); });
  // only shots on screen stay in the render tree (hidden shots would still hold GPU layers and slow the render)
  P.shots.forEach((S, i) => { const el = document.getElementById('sh' + i); const tin = Kit.qa.shots[i].tin; const nxt = Kit.qa.shots[i + 1];
    const on = Math.max(0, tin.t0 - .05), off = nxt ? nxt.tin.t1 + .06 : P.END + 1;
    tl.set(el, { display: 'none' }, 0); tl.set(el, { display: 'block' }, on); if (nxt) tl.set(el, { display: 'none' }, off); });
  Kit.finish(); };

function buildShot(S, i){ const def = Sets.get(S.set);
  const sh = document.getElementById('sh' + i);
  const light = S.light || (def.lights || ['day'])[0];
  const base = Object.assign({}, Kit.palette(), (def.palettes || {})[light] || {});
  const ctx = { S, sh, t0: S.t0 - .7, t1: S.t1 + .7, light, o: S.setOpts || {}, r: Kit.rng(1000 + i * 17), P: base, layers: [], planes: {} };
  ctx.layer = (k, svg, cls) => Kit.layer(sh, k, svg, cls);
  ctx.plane = (name, k) => { const L = Kit.layer(sh, k, ''); L.classList.add('plane'); ctx.planes[name] = L.querySelector('svg'); return L; };
  ctx.add = name => ctx.layers.push(name);
  const env = def.build(ctx) || {};
  env.spots = Object.assign({}, def.spots || {}, env.spots || {});
  const H = { chars: {}, props: [] };
  const qa = { i, set: S.set, light, t0: S.t0, t1: S.t1, faces: [], layers: null, ambience: def.ambience || [] };
  Kit.qa.shots[i] = qa;
  (S.props || []).forEach((p, j) => H.props.push(placeProp(ctx, env, p, i, j)));
  (S.chars || []).forEach((C, j) => { const c = placeChar(ctx, env, C, i, j); H.chars[C.who] = c; qa.faces.push(`#${c.id} .face`); });
  if (env.front) env.front(ctx, H);
  if (window.EXTRA && S.custom && window.EXTRA[S.custom]) window.EXTRA[S.custom](ctx, env, H);
  S.focus = env.focus;
  qa.cam = Kit.camera(S, S.camera || 'push', S.t0 - .45, S.t1 + .45, sh);
  qa.layers = Array.from(new Set(ctx.layers)); }

function firstPlane(ctx){ return Object.values(ctx.planes)[0] || (ctx.plane('main', 1), ctx.planes.main); }
function spotOf(env, o){ const sp = Object.assign({ x: 540, y: env.ground || 1380, s: 1, plane: 'main' }, env.spots[o.spot || 'center'] || {});
  if (o.x != null) sp.x = o.x <= 1.5 ? o.x * 1080 : o.x; if (o.y != null) sp.y = o.y; if (o.plane) sp.plane = o.plane; return sp; }
function group(plane, id, x, y, s, flip, markup){ const g = document.createElementNS(Kit.NS, 'g'); g.id = id;
  g.innerHTML = `<g class="pos"><g class="act">${markup}</g></g>`; plane.appendChild(g);
  gsap.set(g.querySelector('.pos'), { x, y, scaleX: s * flip, scaleY: s, svgOrigin: '0 0' }); gsap.set(g.querySelector('.act'), { svgOrigin: '0 0' }); return g; }

// ---- props ---------------------------------------------------------------------------------------------------------------
function placeProp(ctx, env, p, i, j){ const def = Props.get(p.name); const S = ctx.S, tl = Kit.tl;
  const sp = spotOf(env, p); const plane = ctx.planes[sp.plane || 'main'] || firstPlane(ctx);
  const g = group(plane, `p${i}_${j}`, sp.x, sp.y, (p.s || 1) * (sp.s || 1), p.flip ? -1 : 1, def.svg(Object.assign({ palette: ctx.P }, p), ctx));
  const act = g.querySelector('.act');
  if (p.glow) { act.insertAdjacentHTML('afterbegin', Fx.glowSVG({ x: 0, y: -120, r: 260, color: p.glow, op: .45 })); }
  if (p.pop) { const t = Kit.at(S, p.pop, S.t0 + .3); tl.set(act, { scale: 0 }, 0);
    tl.fromTo(act, { scale: 0 }, { scale: 1, duration: .45, ease: 'back.out(2)', immediateRender: false }, t); Kit.qa.sfx.push({ t, name: 'pop' }); }
  if (p.float) Fx.float(act, { t0: ctx.t0, t1: ctx.t1, y: 12, rot: 2, period: 3, seed: 30 + i * 7 + j });
  if (p.spin) tl.fromTo(act, { rotation: 0 }, { rotation: 360, duration: 6, ease: 'none', repeat: Math.ceil((ctx.t1 - ctx.t0) / 6) }, ctx.t0);
  if (def.animate) def.animate(g, p, ctx, S);
  return g; }

// ---- characters ----------------------------------------------------------------------------------------------------------
function placeChar(ctx, env, C, i, j){ const spec = C.spec || {}; const def = Chars.get(spec.kind); const S = ctx.S, tl = Kit.tl;
  const sp = spotOf(env, C); const plane = ctx.planes[sp.plane || 'main'] || firstPlane(ctx);
  const id = `c${i}_${j}`; const flip = C.facing === 'left' ? -1 : 1;
  const g = group(plane, id, sp.x, sp.y, (C.s || 1) * (sp.s || 1) * (spec.s || 1), flip, def.svg(spec, id));
  const c = { id, el: g, act: g.querySelector('.act'), pos: g.querySelector('.pos'), x: sp.x, y: sp.y, flip, def, spec,
    q: sel => g.querySelector(sel), qa: sel => g.querySelectorAll(sel) };
  // idle: breathing + blinks keep every character alive
  const body = c.q('.body'); if (body) tl.fromTo(body, { scaleY: 1, svgOrigin: '0 0' }, { scaleY: 1.018, duration: 1.6, ease: 'sine.inOut', yoyo: true, repeat: Math.ceil((ctx.t1 - ctx.t0) / 1.6) + 1 }, ctx.t0);
  const eyes = c.q('.eyes'); if (eyes) { const r = Kit.rng(9 + i * 13 + j); gsap.set(eyes, { transformOrigin: '50% 50%' });
    for (let t = ctx.t0 + .6 + r() * 1.5; t < ctx.t1; t += 2.2 + r() * 2.4) { tl.to(eyes, { scaleY: .1, duration: .06 }, t); tl.to(eyes, { scaleY: 1, duration: .08 }, t + .1); } }
  expr(c, C.face || 'neutral', 0);
  (C.faces || []).forEach(fc => expr(c, fc.face, Kit.at(S, fc.at, S.t0 + .5)));
  if (C.talk) talk(c, S);
  (C.actions || []).forEach(a => act(c, a, S, ctx));
  return c; }

function expr(c, name, t){ const all = c.qa('[class*="expr-"]'); if (!all.length) return;
  all.forEach(e => Kit.tl.set(e, { opacity: e.classList.contains('expr-' + name) ? 1 : 0 }, t)); }

function talk(c, S){ const m = c.q('.mouth'); if (!m) return; gsap.set(m, { transformOrigin: '50% 50%' });
  for (let k = S.w0; k <= S.w1; k++) { const w = Kit.W[k]; Kit.tl.to(m, { scaleY: 2.2, duration: .06 }, w.start); Kit.tl.to(m, { scaleY: 1, duration: .08 }, Math.max(w.start + .07, w.end - .08)); } }

function act(c, a, S, ctx){ const tl = Kit.tl, A = c.act, name = a.action, t = Kit.at(S, a.at, S.t0 + .25);
  const custom = (c.def.actions || {})[name]; if (custom) return custom(c, S, a, tl);
  if (name === 'enter') { const dx = (a.from === 'right' ? 1 : -1) * 700; tl.fromTo(A, { x: dx }, { x: 0, duration: .7, ease: 'power3.out', immediateRender: false }, t); tl.set(A, { x: dx }, 0); Kit.qa.sfx.push({ t, name: 'whoosh' }); }
  else if (name === 'exit') { tl.to(A, { x: (a.to === 'left' ? -1 : 1) * 800, duration: .6, ease: 'power2.in' }, t); Kit.qa.sfx.push({ t, name: 'whoosh' }); }
  else if (name === 'jump') { tl.to(A, { y: -140, duration: .25, ease: 'power2.out' }, t); tl.to(A, { y: 0, duration: .28, ease: 'bounce.out' }, t + .25); }
  else if (name === 'bounce') { for (let k = 0; k < 3; k++) { tl.to(A, { y: -40, duration: .14, ease: 'power1.out' }, t + k * .3); tl.to(A, { y: 0, duration: .14, ease: 'power1.in' }, t + k * .3 + .14); } }
  else if (name === 'nod') { tl.to(A, { rotation: 4, duration: .15 }, t); tl.to(A, { rotation: -2, duration: .15 }, t + .15); tl.to(A, { rotation: 0, duration: .2 }, t + .3); }
  else if (name === 'shake') { for (let k = 0; k < 5; k++) tl.to(A, { x: k % 2 ? -12 : 12, duration: .06 }, t + k * .06); tl.to(A, { x: 0, duration: .06 }, t + .3); }
  else if (name === 'spin') { tl.fromTo(A, { rotation: 0 }, { rotation: 360, duration: .7, ease: 'power2.inOut', immediateRender: false }, t); }
  else if (name === 'pop') { tl.set(A, { scale: 0 }, 0); tl.fromTo(A, { scale: 0 }, { scale: 1, duration: .45, ease: 'back.out(2)', immediateRender: false }, t); Kit.qa.sfx.push({ t, name: 'pop' }); }
  else if (name === 'shrink') { tl.to(A, { scale: a.to || .6, duration: .5, ease: 'power2.inOut' }, t); }
  else if (name === 'grow') { tl.to(A, { scale: a.to || 1.3, duration: .5, ease: 'back.out(1.6)' }, t); }
  else if (name === 'tilt') { tl.to(A, { rotation: a.to || -8, duration: .4, ease: 'sine.inOut' }, t); }
  else if (name === 'hide') { tl.to(A, { opacity: 0, duration: .3 }, t); }
  else if (name === 'show') { tl.set(A, { opacity: 0 }, 0); tl.to(A, { opacity: 1, duration: .3 }, t); }
  else if (name === 'walk') { const to = a.to <= 1.5 ? a.to * 1080 : a.to; const d = a.dur || 1.6;
    tl.to(c.pos, { x: to, duration: d, ease: 'none' }, t); for (let k = 0; k < d / .32; k++) { tl.to(A, { y: -14, duration: .16, ease: 'sine.out' }, t + k * .32); tl.to(A, { y: 0, duration: .16, ease: 'sine.in' }, t + k * .32 + .16); } }
  else if (name === 'wave' || name === 'point') { const arm = c.q('.arm-r'); if (!arm) return; gsap.set(arm, { svgOrigin: arm.dataset.pivot || '0 0' });
    if (name === 'point') tl.to(arm, { rotation: -80, duration: .3, ease: 'back.out(2)' }, t);
    else for (let k = 0; k < 4; k++) tl.to(arm, { rotation: k % 2 ? -110 : -150, duration: .18, ease: 'sine.inOut' }, t + k * .18), k === 3 && tl.to(arm, { rotation: 0, duration: .3 }, t + .8); }
  else console.warn('unknown action ' + name); }

window.Episode = Episode;
})();
