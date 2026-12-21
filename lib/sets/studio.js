/* studio: the example set. A plain, clean placeholder stage (soft gradient, dot grid, floating shapes, a platform)
 * so the pipeline renders out of the box. Replace it with your own sets: run the style-setup skill.
 *
 * lights: day (style.json palette), night (darker), warm
 * set_opts: word: 'TEXT' (a huge word behind everything), shapes: false, platform: false
 * spots: left, center, right (on the platform), high (mid-air, for floating props), card (above the platform)
 */
Sets.define('studio', {
  lights: ['day', 'night', 'warm'],
  palettes: {
    night: { bg1: '#14323a', bg2: '#21535a', ground: '#0f2a30' },
    warm: { bg1: '#b84f3a', bg2: '#ef9a4c', ground: '#8a3a2c', accent: '#fff1a8' },
  },
  spots: { left: { x: 290, y: 1390 }, center: { x: 540, y: 1390 }, right: { x: 790, y: 1390 },
           high: { x: 540, y: 1000 }, card: { x: 540, y: 1180 } },
  ambience: [],
  build(ctx){ const P = ctx.P, o = ctx.o, id = 'st' + ctx.S.i, r = ctx.r;
    // backdrop: vertical gradient + two big soft discs (drift slowly)
    ctx.layer(0, `<defs><linearGradient id="${id}g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${P.bg1}"/><stop offset="1" stop-color="${P.bg2}"/></linearGradient></defs>
      <rect x="-400" y="-400" width="1880" height="2720" fill="url(#${id}g)"/>`);
    const discs = Fx.layer(ctx.sh, .15, `<circle cx="${f(180 + r() * 120)}" cy="520" r="420" fill="${P.ink}" opacity=".07"/>
      <circle cx="${f(860 + r() * 100)}" cy="1180" r="360" fill="${P.accent2}" opacity=".13"/>`);
    Fx.drift(discs, { t0: ctx.t0, t1: ctx.t1, x: -60, y: 20 }); ctx.add('backdrop drift');
    // dot grid
    let dots = ''; for (let y = 140; y < 1500; y += 70) for (let x = -60; x < 1160; x += 70) dots += `<circle cx="${x}" cy="${y}" r="3.2"/>`;
    ctx.layer(.3, `<g fill="${P.ink}" opacity=".12">${dots}</g>`); ctx.add('dot grid');
    if (o.word) { ctx.layer(.4, `<text x="540" y="900" text-anchor="middle" font-family="CapFont, sans-serif" font-weight="800" font-size="${o.word.length > 6 ? 200 : 280}" fill="${P.ink}" opacity=".12">${o.word}</text>`); ctx.add('big word'); }
    if (o.shapes !== false) { Fx.shapes(ctx.sh, { k: .55, n: 9, colors: [P.accent, P.ink, P.accent2], op: .4, seed: 20 + ctx.S.i, t0: ctx.t0, t1: ctx.t1, box: [-40, 160, 1120, 1150] }); ctx.add('floating shapes'); }
    // platform the characters stand on
    if (o.platform !== false) ctx.layer(.85, `<ellipse cx="540" cy="1430" rx="620" ry="120" fill="${P.ground}"/><ellipse cx="540" cy="1400" rx="600" ry="100" fill="${shade(P.ground, 1.18)}"/>
      <rect x="-200" y="1430" width="1480" height="700" fill="${P.ground}"/>`);
    ctx.plane('main', 1);
    return { focus: [540, 1150], ground: 1390,
      front(ctx){ Fx.particles(ctx.sh, { k: 1.15, n: 26, color: P.ink, r: [2, 5], op: [.12, .4], seed: 5 + ctx.S.i, t0: ctx.t0, t1: ctx.t1 }); ctx.add('particles');
        Fx.sweep(ctx.sh, { t0: ctx.t0, t1: ctx.t1, color: P.ink, op: .09, every: 4 }); ctx.add('light sweep'); } };
  },
});
