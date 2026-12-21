/* registry.js: where sets, characters and props register themselves. One module per file in lib/sets, lib/chars, lib/props.
 *
 * SET      Sets.define(name, {
 *            lights: ['day', 'night'],                  // presets a story line can pick with `light:` (first = default)
 *            palettes: { night: { bg1: '#...' } },      // per-light overrides of style.json look.palette
 *            spots: { left: {x, y, s}, center: {...}, right: {...} },   // where characters/props stand (y = ground line)
 *            ambience: [{ file: 'wind.mp3', vol: .3, lowpass: 0 }],      // looped under the shot (files in lib/audio)
 *            build(ctx) { ...draw layers back to front...; return { focus: [x, y], ground: y, front(ctx, H) {} }; } })
 *          ctx = { S (shot plan), sh (shot div), t0, t1 (build window incl. transitions), light, o (story set_opts), r (rng),
 *                  P (palette), layer(k, svg, cls), plane(name, k) (a layer characters/props go on), add(name) (count a
 *                  moving layer for QA) }
 *
 * CHARACTER  Chars.define(kind, { svg(spec, id) -> markup, ground contact at 0,0, x centred, about 400-600 px tall;
 *              must contain one element with class "face" (captions are kept off it). Optional groups the engine animates:
 *              .body (breathing), .eyes (blinks), .mouth (talks), .arm-l / .arm-r (wave, point),
 *              .expr-<name> (one shown at a time: story `face: happy`, `faces: {word: surprised}`)
 *              actions: { name(c, S, a, tl) {} }   // extra actions on top of the built-in ones (episode.js) })
 *
 * PROP     Props.define(name, { svg(o, ctx) -> markup, ground contact at 0,0; o = the prop's options from story.yaml
 *              animate(g, o, ctx, S) {} (optional) })
 */
(function(){
const mk = (label) => { const all = {}; return { all, define(name, def){ def.name = name; all[name] = def; },
  get(name){ const d = all[name]; if (!d) throw new Error(`unknown ${label} '${name}'`); return d; } }; };
window.Sets = mk('set');
window.Chars = mk('character');
window.Props = mk('prop');
// colour helper for modules: shade('#rrggbb', .8) darker, shade(c, 1.2) lighter
window.shade = function(c, k){ const n = parseInt(c.slice(1), 16); let r = n >> 16, g = (n >> 8) & 255, b = n & 255;
  const f = v => Math.max(0, Math.min(255, Math.round(k < 1 ? v * k : v + (255 - v) * (k - 1))));
  return '#' + ((1 << 24) + (f(r) << 16) + (f(g) << 8) + f(b)).toString(16).slice(1); };
window.f = v => (+v).toFixed(1);
})();
