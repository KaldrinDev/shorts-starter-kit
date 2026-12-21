/* block: the example placeholder character (a simple boxy figure with a visor). It exists only so the example renders;
 * the style-setup skill replaces it with characters in your own style.
 * cast spec: { kind: block, color: '#hex' (body), head: '#hex', s: 1 }
 * expressions: neutral, happy, surprised, worried. Parts: .body .face .eyes .mouth .arm-l .arm-r
 */
Chars.define('block', {
  svg(spec, id){ const P = Kit.palette(); const body = spec.color || P.accent2 || '#ff7a59', head = spec.head || P.ink || '#fdf8ef', dark = P.shade || '#173f45';
    return `
    <ellipse cx="0" cy="4" rx="120" ry="16" fill="#000" opacity=".22"/>
    <rect x="-62" y="-86" width="44" height="86" rx="14" fill="${shade(body, .7)}"/><rect x="18" y="-86" width="44" height="86" rx="14" fill="${shade(body, .7)}"/>
    <g class="arm-l"><rect x="-128" y="-316" width="40" height="160" rx="20" fill="${shade(body, .82)}"/></g>
    <g class="body"><rect x="-96" y="-330" width="192" height="262" rx="44" fill="${body}"/>
      <rect x="-96" y="-330" width="60" height="262" rx="30" fill="${shade(body, 1.12)}" opacity=".6"/>
      <rect x="-40" y="-250" width="80" height="12" rx="6" fill="${shade(body, .75)}"/></g>
    <g class="arm-r" data-pivot="108 -300"><rect x="88" y="-316" width="40" height="160" rx="20" fill="${shade(body, .82)}"/></g>
    <rect x="-14" y="-356" width="28" height="34" fill="${shade(head, .8)}"/>
    <rect class="face" x="-104" y="-520" width="208" height="172" rx="48" fill="${head}"/>
    <rect x="-80" y="-482" width="160" height="66" rx="33" fill="${dark}"/>
    <g class="eyes">
      <g class="expr-neutral"><circle cx="-34" cy="-449" r="12" fill="${P.accent || '#ffd23f'}"/><circle cx="34" cy="-449" r="12" fill="${P.accent || '#ffd23f'}"/></g>
      <g class="expr-happy" opacity="0"><path d="M-48,-444 q14,-18 28,0 M20,-444 q14,-18 28,0" stroke="${P.accent || '#ffd23f'}" stroke-width="9" fill="none" stroke-linecap="round"/></g>
      <g class="expr-surprised" opacity="0"><circle cx="-34" cy="-449" r="19" fill="none" stroke="${P.accent || '#ffd23f'}" stroke-width="8"/><circle cx="34" cy="-449" r="19" fill="none" stroke="${P.accent || '#ffd23f'}" stroke-width="8"/></g>
      <g class="expr-worried" opacity="0"><path d="M-50,-458 l28,8 M50,-458 l-28,8" stroke="${P.accent || '#ffd23f'}" stroke-width="8" stroke-linecap="round"/><circle cx="-34" cy="-442" r="9" fill="${P.accent || '#ffd23f'}"/><circle cx="34" cy="-442" r="9" fill="${P.accent || '#ffd23f'}"/></g>
    </g>
    <rect class="mouth" x="-22" y="-392" width="44" height="9" rx="4.5" fill="${dark}"/>`; },
});
