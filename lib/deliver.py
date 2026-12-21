"""thumbnail.jpg (a strong frame, captions hidden, big title in your caption font + accent colour),
caption.txt (post caption + 5 hashtags) and description.txt (YouTube description with every sourced claim)."""
import os, re, sys, json

K = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def pick_time(st, plan):
    """story `thumb: {line: N, at: 0.6}` wins; else the first line marked `thumb: true`; else line 1."""
    th = st.get('thumb') or {}
    if isinstance(th, dict) and 'line' in th:
        S = plan['shots'][th['line'] - 1]; return S['t0'] + (S['t1'] - S['t0']) * th.get('at', .6)
    for k, L in enumerate(st['lines']):
        if L.get('thumb'):
            S = plan['shots'][k]; return S['t0'] + (S['t1'] - S['t0']) * .6
    S = plan['shots'][0]
    return S['t0'] + (S['t1'] - S['t0']) * .7


def thumbnail(st, plan, out):
    sys.path.insert(0, K)
    from make_episode import open_page
    from playwright.sync_api import sync_playwright
    t = pick_time(st, plan); b = os.path.join(out, 'build'); raw = os.path.join(out, 'thumb_raw.png')
    title = st.get('thumb_title') or st['title']; accent = st.get('thumb_accent') or ''
    with sync_playwright() as p:
        br, pg = open_page(p, b)
        pg.evaluate("""([t, title, accent]) => {
          document.getElementById('caps').style.display = 'none'; const wm = document.getElementById('wm'); if (wm) wm.style.display = 'none';
          window.__timelines.main.seek(t, false);
          const S = window.STYLE || {}, C = S.captions || {}, P = (S.look || {}).palette || {};
          const n = s => s.toLowerCase().replace(/[^a-z0-9]/g, '');
          const words = title.split(/\\s+/).map(w => accent && n(w) === n(accent) ? `<span style="color:${C.current || P.accent || '#ffd23f'}">${w}</span>` : w).join(' ');
          const d = document.createElement('div');
          d.style.cssText = 'position:absolute;left:0;top:0;width:1080px;padding:170px 70px 220px;z-index:200;text-align:center;' +
            'background:linear-gradient(to bottom, rgba(0,0,0,.72), rgba(0,0,0,.45) 60%, rgba(0,0,0,0));' +
            `font-family:CapFont, sans-serif;font-weight:${C.weight || 800};font-size:124px;line-height:1.02;color:#fff;text-transform:uppercase;` +
            'text-shadow:0 6px 14px rgba(0,0,0,.8)';
          d.innerHTML = words; document.getElementById('root').appendChild(d);
          let fs = 124; while (d.scrollHeight > 900 && fs > 70) { fs -= 8; d.style.fontSize = fs + 'px'; } }""", [t, title, accent])
        pg.wait_for_timeout(150)
        pg.screenshot(path=raw); br.close()
    from PIL import Image
    f = os.path.join(out, 'thumbnail.jpg'); Image.open(raw).convert('RGB').save(f, quality=90); os.remove(raw)
    print('thumbnail:', f, f'(frame at {t:.2f} s)'); return f


def caption(st, out, sty):
    dflt = sty.get('hashtags') or ['#shorts']
    tags = [t if t.startswith('#') else '#' + t for t in (st.get('hashtags') or dflt)][:5]
    for t in dflt:
        if len(tags) >= 5: break
        if t not in tags: tags.append(t)
    srcs = [x for x in (st.get('sources') or []) if isinstance(x, dict) and x.get('claim') and x.get('refs')]
    hosts = []
    for x in srcs:
        for r in x['refs']:
            h = re.sub(r'^https?://(www\.)?', '', str(r)).split('/')[0].split(' ')[0]
            if h and h not in hosts: hosts.append(h)
    text = (st.get('post_caption') or st['hook']).strip() + '\n\n'
    text = re.sub(r'\[[^\]]*\]\s*', '', text)
    if hosts: text += 'Sources: ' + ', '.join(hosts[:6]) + ' (full list in the description)\n\n'
    text += ' '.join(tags) + '\n'
    f = os.path.join(out, 'caption.txt'); open(f, 'w', encoding='utf8').write(text); print('caption:', f)
    description(st, out, tags, srcs); return f


def description(st, out, tags, srcs):
    clean = lambda s: re.sub(r'\s+', ' ', re.sub(r'\[[^\]]*\]', '', s)).strip()
    L = [st['title'], '', clean(st.get('description') or st.get('post_caption') or st['hook']), '']
    c = st.get('cta')
    if c: L += [clean(c.get('say') if isinstance(c, dict) else str(c)), '']
    if srcs:
        L.append('Sources:')
        for x in srcs:
            L.append('- ' + x['claim'])
            for r in x['refs']: L.append('  ' + str(r))
        L.append('')
    L.append(' '.join(tags))
    f = os.path.join(out, 'description.txt'); open(f, 'w', encoding='utf8').write('\n'.join(L) + '\n'); print('description:', f); return f
