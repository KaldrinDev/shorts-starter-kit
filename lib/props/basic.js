/* basic props: plain, generic info graphics that suit almost any niche. Ground contact (bottom centre) at 0,0.
 *   card      { title, text, width }                      a rounded info card (text wraps)
 *   counter   { value, from, prefix, suffix, count: 'word', label }   a big number that counts up on the word
 *   arrow     { draw: 'word', angle }                      a thick arrow that draws itself on the word
 *   question  {}                                           a big question mark badge
 *   chart     { values: [3, 5, 9], labels: [...], grow: 'word' }       bars that grow on the word
 *   pin       {}                                           a location pin with a pulsing ring
 * Every prop also takes: pop: 'word', float: true, spin: true, glow: '#hex', s, x, y, spot, plane (see episode.js)
 */
(function(){
const T = (x, y, size, fill, txt, anchor) => `<text x="${x}" y="${y}" text-anchor="${anchor || 'middle'}" font-family="CapFont, sans-serif" font-weight="800" font-size="${size}" fill="${fill}">${txt}</text>`;
const wrap = (s, n) => { const out = []; let cur = ''; String(s || '').split(/\s+/).forEach(w => { if ((cur + ' ' + w).trim().length > n && cur) { out.push(cur); cur = w; } else cur = (cur + ' ' + w).trim(); }); if (cur) out.push(cur); return out; };
const pal = o => o.palette || Kit.palette();

Props.define('card', { svg(o){ const P = pal(o), w = o.width || 680; const lines = wrap(o.text, Math.round(w / 30));
  const h = 120 + (o.title ? 80 : 0) + lines.length * 56;
  return `<rect x="${-w / 2 + 10}" y="${-h + 14}" width="${w}" height="${h}" rx="36" fill="#000" opacity=".18"/>
    <rect x="${-w / 2}" y="${-h}" width="${w}" height="${h}" rx="36" fill="${P.ink}"/>
    <rect x="${-w / 2}" y="${-h}" width="18" height="${h}" rx="9" fill="${P.accent2}"/>
    ${o.title ? T(-w / 2 + 60, -h + 100, 58, P.shade, o.title, 'start') : ''}
    ${lines.map((l, k) => T(-w / 2 + 60, -h + (o.title ? 180 : 100) + k * 56, 42, shade(P.shade, 1.35), l, 'start')).join('')}`; } });

Props.define('counter', {
  svg(o){ const P = pal(o); return `<g class="num"></g>${o.label ? T(0, 70, 48, P.ink, o.label) : ''}`; },
  animate(g, o, ctx, S){ const P = pal(o), to = +o.value || 100, from = +o.from || 0, t = Kit.at(S, o.count, S.t0 + .3), steps = 20;
    const fmt = v => (o.prefix || '') + Math.round(v).toLocaleString('en-US') + (o.suffix || '');
    const host = g.querySelector('.num'); let s = '';
    for (let k = 0; k <= steps; k++) s += `<g class="n${k}" opacity="${k ? 0 : 1}">${T(0, 0, 210, P.accent, fmt(from + (to - from) * Kit.smooth(k / steps)))}</g>`;
    host.innerHTML = s;
    for (let k = 1; k <= steps; k++) { Kit.tl.set(host.querySelector('.n' + (k - 1)), { opacity: 0 }, t + k * .06); Kit.tl.set(host.querySelector('.n' + k), { opacity: 1 }, t + k * .06); Kit.tl.set(host.querySelector('.n' + k), { opacity: 0 }, 0); }
    Kit.qa.sfx.push({ t: t + steps * .06, name: 'clink' }); } });

Props.define('arrow', {
  svg(o){ const P = pal(o); return `<g transform="rotate(${o.angle || 0})"><path class="shaft" d="M-200,-40 C-80,-180 80,-180 170,-90" fill="none" stroke="${P.accent}" stroke-width="30" stroke-linecap="round"/>
    <path class="head" d="M190,-150 L200,-60 L110,-70 Z" fill="${P.accent}" stroke="${P.accent}" stroke-width="14" stroke-linejoin="round"/></g>`; },
  animate(g, o, ctx, S){ const sh = g.querySelector('.shaft'), hd = g.querySelector('.head'); const L = 520, t = Kit.at(S, o.draw, S.t0 + .3);
    gsap.set(sh, { strokeDasharray: L }); Kit.tl.set(sh, { strokeDashoffset: L }, 0); Kit.tl.set(hd, { opacity: 0 }, 0);
    Kit.tl.to(sh, { strokeDashoffset: 0, duration: .4, ease: 'power2.out' }, t); Kit.tl.to(hd, { opacity: 1, duration: .1 }, t + .32); Kit.qa.sfx.push({ t, name: 'swish' }); } });

Props.define('question', { svg(o){ const P = pal(o);
  return `<circle cx="0" cy="-150" r="150" fill="${P.accent}"/><circle cx="0" cy="-150" r="150" fill="none" stroke="${P.ink}" stroke-width="10" opacity=".6"/>${T(0, -82, 210, P.shade, '?')}`; } });

Props.define('chart', {
  svg(o){ const P = pal(o), v = o.values || [3, 6, 10], m = Math.max(...v), bw = 120, gap = 50, W = v.length * bw + (v.length - 1) * gap;
    return `<rect x="${-W / 2 - 40}" y="-4" width="${W + 80}" height="10" rx="5" fill="${P.ink}"/>` + v.map((x, k) => { const h = 460 * x / m, X = -W / 2 + k * (bw + gap);
      return `<g class="bar" data-h="${h}"><rect x="${X}" y="${-h}" width="${bw}" height="${h}" rx="18" fill="${k === v.length - 1 ? P.accent : P.ink}" opacity="${k === v.length - 1 ? 1 : .8}"/></g>`
        + ((o.labels || [])[k] ? T(X + bw / 2, 60, 40, P.ink, o.labels[k]) : ''); }).join(''); },
  animate(g, o, ctx, S){ const t = Kit.at(S, o.grow, S.t0 + .3);
    g.querySelectorAll('.bar').forEach((b, k) => { gsap.set(b, { svgOrigin: '0 0' }); Kit.tl.set(b, { scaleY: 0 }, 0);
      Kit.tl.to(b, { scaleY: 1, duration: .5, ease: 'back.out(1.4)' }, t + k * .15); }); } });

Props.define('pin', {
  svg(o){ const P = pal(o); return `<ellipse class="ring" cx="0" cy="0" rx="70" ry="22" fill="none" stroke="${P.accent}" stroke-width="6"/>
    <path d="M0,0 C-30,-60 -90,-110 -90,-170 A90,90 0 1 1 90,-170 C90,-110 30,-60 0,0 Z" fill="${P.accent2}"/><circle cx="0" cy="-172" r="36" fill="${P.ink}"/>`; },
  animate(g, o, ctx){ const ring = g.querySelector('.ring'); gsap.set(ring, { transformOrigin: '50% 50%' });
    for (let t = ctx.t0; t < ctx.t1; t += 1.2) Kit.tl.fromTo(ring, { scale: .5, opacity: .9 }, { scale: 1.6, opacity: 0, duration: 1.1, ease: 'power1.out', immediateRender: false }, t); } });
})();
