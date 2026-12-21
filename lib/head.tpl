<!doctype html>
<html lang="en" data-resolution="portrait">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=1080, height=1920" />
<script src="lib/gsap.min.js"></script>
<style>
/*FONTFACE*/
* { margin:0; padding:0; box-sizing:border-box; }
html, body { width:1080px; height:1920px; overflow:hidden; background:#000; }
#root { position:relative; width:1080px; height:1920px; overflow:hidden; background:#000; }
.shot { position:absolute; inset:0; overflow:hidden; opacity:0; display:none; }
.layer { position:absolute; left:0; top:0; width:1080px; height:1920px; will-change:transform; }
.layer svg { position:absolute; left:0; top:0; overflow:visible; }
.fx-in { position:absolute; left:0; top:0; width:1080px; height:1920px; will-change:transform; }
#grain { position:absolute; inset:0; mix-blend-mode:overlay; pointer-events:none; z-index:80; }
#vig { position:absolute; inset:0; pointer-events:none; z-index:81; }
#flash { position:absolute; inset:0; background:#ffffff; opacity:0; z-index:84; pointer-events:none; }
#fadeblk { position:absolute; inset:0; background:#000; opacity:0; z-index:85; pointer-events:none; }
.cap { position:absolute; left:110px; width:860px; top:1500px; text-align:center; z-index:100; opacity:0; font-family:CapFont, sans-serif; line-height:1.12; }
.cap span { display:inline-block; margin:0 9px; padding:0 8px; border-radius:12px; }
#cta { position:absolute; left:100px; top:360px; width:880px; padding:56px 56px 50px; z-index:95; opacity:0; text-align:center; font-family:CapFont, sans-serif; border-radius:34px; transform-origin:540px 400px; }
#cta .ct { font-size:84px; line-height:1.04; }
#cta .cs { margin-top:26px; font-size:46px; opacity:.85; }
#cta .cf { margin-top:26px; font-size:30px; opacity:.7; }
#wm { position:absolute; left:46px; bottom:150px; z-index:90; font-family:CapFont, sans-serif; font-size:26px; color:rgba(255,255,255,.4); }
</style>
<script>
window.STYLE = /*STYLE*/;
(function(){ const S = window.STYLE, C = S.captions || {}, L = S.look || {}, P = L.palette || {};
  const sh = [];
  if (C.shadow !== false) sh.push('0 0 4px rgba(0,0,0,.9)', '0 0 12px rgba(0,0,0,.6)', '0 4px 8px rgba(0,0,0,.8)');
  const ol = +C.outline_px || 0;
  const v = +(L.vignette == null ? .3 : L.vignette);
  document.write(`<style>
  .cap { top:${(C.rows_y || [1500])[0]}px; font-weight:${C.weight || 800}; font-size:${C.size || 72}px; ${C.uppercase ? 'text-transform:uppercase;' : ''} }
  .cap span { color:${C.upcoming || '#c3c8d0'}; ${sh.length ? `text-shadow:${sh.join(',')};` : ''} ${ol ? `-webkit-text-stroke:${ol}px ${C.outline || '#000'}; paint-order:stroke fill;` : ''} }
  #vig { background:radial-gradient(ellipse 85% 65% at 50% 50%, rgba(0,0,0,0) 50%, rgba(0,0,0,${v}) 100%); }
  #cta { background:${P.ink || '#f3f1ec'}; color:${P.shade || '#121a2c'}; font-weight:${C.weight || 800}; box-shadow:0 30px 80px rgba(0,0,0,.45); }
  #cta .ac { color:${P.accent2 || P.accent || '#ff7a59'}; }
  </style>`); })();
</script>
<script src="lib/fx.js"></script>
<script src="lib/core.js"></script>
<script src="lib/registry.js"></script>
<!--MODULES-->
<script src="lib/episode.js"></script>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="/*END*/" data-width="1080" data-height="1920">
  <div id="grain"></div><div id="vig"></div><div id="flash"></div><div id="fadeblk"></div>
  <div id="wm">/*WATERMARK*/</div>
  <div id="caps"></div>
</div>
<script>
window.PLAN = /*PLAN*/;
/*EXTRA*/
Episode.build(window.PLAN);
</script>
</body>
</html>
