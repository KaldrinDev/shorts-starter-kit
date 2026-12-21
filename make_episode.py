"""Make one faceless Short from one story file.

    python make_episode.py <slug>                 full run: voice -> plan -> build -> probe -> render -> mix -> thumbnail -> QA
    python make_episode.py <slug> --stills        stop after a contact sheet of one still per shot (fast layout check)
    python make_episode.py <slug> --fake-voice    no TTS call: silent, evenly paced fake word times (layout tests only)
    python make_episode.py <slug> --force-voice   re-render the narration even if cached
    python make_episode.py <slug> --no-render     build + probe only (out/build/index.html opens in a browser)
    python make_episode.py <slug> --reuse-render  remix/QA again without re-rendering the video (after audio-only changes)
    python make_episode.py <slug> --skip-qa       don't run qa.py at the end (not for publishing)

Reads episodes/<slug>/story.yaml (+ optional extra.js) and style.json. Writes episodes/<slug>/out/: <slug>.mp4,
thumbnail.jpg, caption.txt, description.txt, qa-sheet.jpg, qa.json, stills.jpg, build/ (the HyperFrames project), audio/.
"""
import os, sys, re, json, time, shutil, subprocess, glob, math
K = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(K, 'lib'))
import yaml
from voice import build_voice, fake_voice, script_words

PY = sys.executable
OFF = 0.4            # silence before the first word
TAIL = 1.7           # hold after the last word (incl. the 0.6 s fade out)
CTA_HOLD = 2.6       # with a `cta:` end card: hold this long after the last word
HF = ['npx', '--yes', 'hyperframes@0.10.55']


class Fail(Exception):
    pass


def log(*a):
    print(*a, flush=True)


def style():
    return json.load(open(os.path.join(K, 'style.json'), encoding='utf8'))


def registry(kind):
    """names of the JS modules in lib/<kind>/ (sets, chars, props): each file defines one or more names."""
    names = set()
    for p in glob.glob(os.path.join(K, 'lib', kind, '*.js')):
        src = open(p, encoding='utf8').read()
        names |= set(re.findall(r"\b(?:Sets|Chars|Props)\.define\(\s*['\"]([\w-]+)['\"]", src))
    return names


# ---------------------------------------------------------------------------------------------------------- story
def load_story(slug):
    ep = os.path.join(K, 'episodes', slug)
    sp = os.path.join(ep, 'story.yaml')
    if not os.path.exists(sp):
        raise Fail(f'no story at {sp}')
    st = yaml.safe_load(open(sp, encoding='utf8'))
    for f in ('title', 'lines'):
        if f not in st:
            raise Fail(f'story.yaml is missing `{f}`')
    st.setdefault('hook', st['lines'][0]['say'])
    c = st.get('cta')
    if c:   # comment call to action: voiced as the final line + an end card
        ec = style().get('end_card', {})
        c = {'say': c} if isinstance(c, str) else dict(c)
        last = st['lines'][-1]
        L = {k: c.get(k, last.get(k)) for k in ('set', 'light', 'set_opts')}
        L.update(say=c['say'], chars=c.get('chars', []), camera=c.get('camera', 'drift'), transition=c.get('transition', 'crossfade'),
                 emphasis=c.get('emphasis', []), props=c.get('props', []), cta=True)
        if c.get('sfx'): L['sfx'] = c['sfx']
        st['lines'].append(L)
        st['cta'] = {'say': c['say'], 'title': c.get('title', ec.get('title', 'What do you think?')),
                     'accent': c.get('accent_word', ec.get('accent_word', '')), 'sub': c.get('sub', ec.get('sub', 'Tell me in the comments')),
                     'foot': c.get('foot', ec.get('foot', ''))}
    sets, chars, props = registry('sets'), registry('chars'), registry('props')
    if not sets:
        raise Fail('no sets in lib/sets/ (run the style-setup skill or keep the example set)')
    cast = st.get('cast', {}) or {}
    for who, spec in cast.items():
        kind = (spec or {}).get('kind') if isinstance(spec, dict) else spec
        if kind not in chars:
            raise Fail(f"cast '{who}': unknown character kind '{kind}' (have: {', '.join(sorted(chars)) or 'none'})")
    for i, L in enumerate(st['lines']):
        if 'say' not in L:
            raise Fail(f'line {i + 1} has no `say`')
        L.setdefault('set', st['lines'][i - 1]['set'] if i else sorted(sets)[0])
        if L['set'] not in sets:
            raise Fail(f"line {i + 1}: unknown set '{L['set']}' (have: {', '.join(sorted(sets))})")
        for p in L.get('props', []) or []:
            n = p['name'] if isinstance(p, dict) else p
            if n not in props:
                raise Fail(f"line {i + 1}: unknown prop '{n}' (have: {', '.join(sorted(props))})")
    return ep, st


def narration(st):
    return ' '.join(L['say'].strip() for L in st['lines'])


# ---------------------------------------------------------------------------------------------------------- line pauses
def quiet_cut(a, sr, ch, w0, w1, frame=0.01):
    """Sample index (interleaved) to splice silence at: the middle of the longest quiet run between two words.
    Aligned word edges can be off by 100-200 ms, so cutting at the aligned midpoint could land inside a word."""
    import numpy as np
    lo, hi = max(0.0, w0['start'] + 0.05), w1['start'] + 0.1
    n = int(frame * sr); i0, i1 = int(lo * sr), int(hi * sr)
    mono = a.reshape(-1, ch).astype(np.float32).mean(1) if ch > 1 else a.astype(np.float32)
    seg = mono[i0:i1]
    fallback = int(((w0['end'] + w1['start']) / 2) * sr) * ch
    if len(seg) < n * 3:
        return fallback
    rms = np.sqrt((seg[:len(seg) // n * n].reshape(-1, n) ** 2).mean(1))
    quiet = rms < max(200.0, 0.03 * float(np.abs(mono).max() or 1))
    best, run_start, best_len = None, None, 0
    for j, q in enumerate(list(quiet) + [False]):
        if q and run_start is None: run_start = j
        if not q and run_start is not None:
            if j - run_start >= best_len: best, best_len = (run_start + j) // 2, j - run_start
            run_start = None
    if best is None:
        best = int(np.argmin(rms))
    return (i0 + best * n + n // 2) * ch


def line_gaps(wav, W, st, gap):
    """Splice silence into the narration so every break between story lines is at least `gap` s; shift word times."""
    import wave as wv, numpy as np
    with wv.open(wav) as f:
        sr, ch, sw = f.getframerate(), f.getnchannels(), f.getsampwidth(); a = np.frombuffer(f.readframes(f.getnframes()), np.int16)
    ends, i = [], 0
    for L in st['lines'][:-1]:
        i += len(script_words(L['say'])); ends.append(i)
    out, W2, shift, pos = [], [dict(w) for w in W], 0.0, 0
    for k in ends:
        if k >= len(W): break
        cur = W[k]['start'] - W[k - 1]['end']
        if cur >= gap: continue
        cut = quiet_cut(a, sr, ch, W[k - 1], W[k])
        out.append(a[pos:cut]); out.append(np.zeros(int((gap - cur) * sr) * ch, np.int16)); pos = cut
        add = gap - cur
        for w in W2[k:]:
            w['start'] = round(w['start'] + add, 3); w['end'] = round(w['end'] + add, 3)
        shift += add
    out.append(a[pos:])
    g = wav.replace('.wav', '_gaps.wav')
    with wv.open(g, 'wb') as f:
        f.setnchannels(ch); f.setsampwidth(sw); f.setframerate(sr); f.writeframes(np.concatenate(out).tobytes())
    log(f'line gaps: added {shift:.1f} s so every line break is >= {gap} s')
    return g, W2


# ---------------------------------------------------------------------------------------------------------- plan
def caption_groups(W, END, per=3, max_chars=19):
    groups, cur = [], []
    for i, w in enumerate(W):
        if cur and sum(len(W[j]['text']) + 1 for j in cur) + len(w['text']) > max_chars:
            groups.append(cur); cur = []
        cur.append(i)
        if len(cur) == per or re.search(r'[.,?!:;]$', w['text']) or i == len(W) - 1:
            groups.append(cur); cur = []
    G = []
    for gi, g in enumerate(groups):
        ws = []
        for k, i in enumerate(g):
            nxt = W[i + 1]['start'] if i + 1 < len(W) else W[i]['end'] + .3
            off = min(W[i]['end'] + .05, nxt) if k < len(g) - 1 else W[i]['end'] + .12
            ws.append(dict(text=W[i]['text'], start=W[i]['start'], off=round(off, 3), i=i))
        t0 = max(0, W[g[0]]['start'] - .06)
        nstart = W[groups[gi + 1][0]]['start'] - .06 if gi + 1 < len(groups) else END - .3
        t1 = min(W[g[-1]]['end'] + .35, nstart - .02)
        G.append(dict(t0=round(t0, 3), t1=round(max(t1, t0 + .15), 3), words=ws))
    return G


def norm(t):
    return re.sub(r'[^a-z0-9]', '', t.lower())


def make_plan(st, W, sty):
    lines = st['lines']; cast = st.get('cast', {}) or {}
    idx, ranges = 0, []
    for L in lines:
        n = len(script_words(L['say'])); ranges.append((idx, idx + n - 1)); idx += n
    if idx != len(W):
        raise Fail(f'word count mismatch: script {idx} vs timed {len(W)}')
    cta = st.get('cta')
    END = round(W[-1]['end'] + (CTA_HOLD if cta else TAIL), 2)
    shots, emph = [], []
    for k, L in enumerate(lines):
        w0, w1 = ranges[k]
        t0 = 0.0 if k == 0 else round(max(W[w0]['start'] - .12, shots[-1]['t0'] + 1.25), 3)
        S = dict(i=k, set=L['set'], light=L.get('light'), w0=w0, w1=w1, t0=t0,
                 camera=L.get('camera', 'push'), transition=L.get('transition', 'crossfade'), props=[], chars=[],
                 setOpts=L.get('set_opts') or {}, custom=L.get('custom'), say=L['say'])
        for p in L.get('props', []) or []:
            S['props'].append(dict(p) if isinstance(p, dict) else {'name': p})
        chars = L.get('chars', []) or []
        autospots = {1: ['center'], 2: ['left', 'right'], 3: ['left', 'center', 'right']}.get(len(chars), ['center'] * 4)
        for j, c in enumerate(chars):
            c = dict(c) if isinstance(c, dict) else {'who': c}
            who = c['who']
            if who not in cast:
                raise Fail(f"line {k + 1}: character '{who}' is not in `cast:`")
            spec = cast[who]; c['spec'] = dict(spec) if isinstance(spec, dict) else {'kind': spec}
            c.setdefault('spot', autospots[j] if j < len(autospots) else 'center')
            acts = c.pop('actions', None) or []
            if 'action' in c:
                a = c.pop('action'); acts.insert(0, a if isinstance(a, dict) else {'action': a, 'at': c.pop('at', None)})
            c['actions'] = [a if isinstance(a, dict) else {'action': a} for a in acts]
            f = c.get('faces')
            if isinstance(f, dict):
                c['faces'] = [{'at': kk, 'face': vv} for kk, vv in f.items()]
            S['chars'].append(c)
        if L.get('sfx'):
            S['sfx'] = L['sfx']
        if L.get('caption_y'):
            S['caption_y'] = int(L['caption_y'])
        for e in L.get('emphasis', []) or []:
            hit = [i for i in range(w0, w1 + 1) if norm(W[i]['text']) == norm(e)]
            if not hit:
                raise Fail(f"line {k + 1}: emphasis word '{e}' isn't in the line")
            emph.append(hit[0])
        shots.append(S)
    for k, S in enumerate(shots):
        S['t1'] = shots[k + 1]['t0'] if k + 1 < len(shots) else END
    cs = sty.get('captions', {})
    GROUPS = caption_groups(W, END, int(cs.get('words_per_group', 3)), int(cs.get('max_chars', 19)))
    for S in shots:
        if S.get('caption_y'):
            for g in GROUPS:
                if g['words'] and S['w0'] <= g['words'][0]['i'] <= S['w1']: g['y'] = S['caption_y']
    return dict(END=END, W=W, GROUPS=GROUPS, shots=shots, emphasis=emph, title=st['title'],
                music=st.get('music', 'on'), music_vol=st.get('music_vol'),
                cta=dict(cta, t=round(W[ranges[-1][0]]['start'] + .25, 2), handle=sty.get('channel', {}).get('handle', '')) if cta else None)


# ---------------------------------------------------------------------------------------------------------- build
def build(ep, plan, out, sty):
    b = os.path.join(out, 'build'); os.makedirs(os.path.join(b, 'assets', 'fonts'), exist_ok=True)
    lib = os.path.join(b, 'lib')
    if os.path.exists(lib):
        shutil.rmtree(lib)
    shutil.copytree(os.path.join(K, 'lib'), lib, ignore=shutil.ignore_patterns('audio', '__pycache__', '*.py', 'fonts', 'hf'))
    cs = sty.get('captions', {})
    font = os.path.join(K, cs.get('font_file', 'lib/fonts/Inter-ExtraBold.woff2'))
    if not os.path.exists(font):
        raise Fail(f'caption font not found: {font} (style.json captions.font_file)')
    fname = os.path.basename(font); shutil.copy(font, os.path.join(b, 'assets', 'fonts', fname))
    for f in ('hyperframes.json', 'package.json'):
        shutil.copy(os.path.join(K, 'lib', 'hf', f), os.path.join(b, f))
    tags = []
    for kind in ('sets', 'chars', 'props'):
        tags += [f'<script src="lib/{kind}/{os.path.basename(p)}"></script>' for p in sorted(glob.glob(os.path.join(K, 'lib', kind, '*.js')))]
    extra = os.path.join(ep, 'extra.js')
    fmt = {'woff2': 'woff2', 'woff': 'woff', 'ttf': 'truetype', 'otf': 'opentype'}.get(fname.rsplit('.', 1)[-1].lower(), 'truetype')
    fontface = f'@font-face {{ font-family: "CapFont"; font-weight: {cs.get("weight", 800)}; src: url("assets/fonts/{fname}") format("{fmt}"); }}'
    html = open(os.path.join(K, 'lib', 'head.tpl'), encoding='utf8').read()
    html = (html.replace('/*FONTFACE*/', fontface).replace('<!--MODULES-->', '\n'.join(tags)).replace('/*END*/', str(plan['END']))
            .replace('/*WATERMARK*/', sty.get('watermark', '') or '').replace('/*STYLE*/', json.dumps(sty))
            .replace('/*PLAN*/', json.dumps(plan)).replace('/*EXTRA*/', open(extra, encoding='utf8').read() if os.path.exists(extra) else ''))
    open(os.path.join(b, 'index.html'), 'w', encoding='utf8').write(html)
    return b


def open_page(p, b):
    br = p.chromium.launch(); pg = br.new_page(viewport={'width': 1080, 'height': 1920})
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('file:///' + os.path.join(b, 'index.html').replace('\\', '/'))
    for _ in range(240):
        if errs or pg.evaluate('!!(window.__timelines && window.__timelines.main)'):
            break
        pg.wait_for_timeout(250)
    if errs or not pg.evaluate('!!(window.__timelines && window.__timelines.main)'):
        br.close(); raise Fail('page error: ' + (errs[0] if errs else 'timeline never appeared'))
    pg.evaluate('document.fonts.ready')
    return br, pg


def probe_build(b, plan, shots_at=None):
    """load the built page in headless Chromium, seek the timeline, read back caption/face boxes and the QA record."""
    from playwright.sync_api import sync_playwright
    G = plan['GROUPS']
    with sync_playwright() as p:
        br, pg = open_page(p, b)
        res = pg.evaluate("""(G) => { const tl = window.__timelines.main, K = window.__kit; const out = [];
          const box = el => { const r = el.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
          G.forEach((g, gi) => { const ts = [g.t0 + .1, (g.t0 + g.t1) / 2, g.t1 - .1]; const rec = { gi, cap: [], faces: [] };
            ts.forEach(t => { tl.seek(t, false); const c = document.getElementById('cap' + gi); rec.cap.push(box(c));
              K.qa.shots.forEach(s => { if (t < s.t0 - .2 || t > s.t1 + .2) return; const shotEl = document.getElementById('sh' + s.i);
                if (+getComputedStyle(shotEl).opacity < .05) return;
                s.faces.forEach(sel => shotEl.querySelectorAll(sel).forEach(h => { const b = box(h); if (b[2] - b[0] > 2) rec.faces.push({ t, sel, b }); })); }); });
            out.push(rec); });
          return { groups: out, shots: K.qa.shots.map(s => ({ i: s.i, set: s.set, light: s.light, layers: s.layers, ambience: s.ambience, t0: s.t0, t1: s.t1, tin: s.tin })), sfx: K.qa.sfx }; }""", G)
        stills = []
        if shots_at:
            for i, t in shots_at:
                pg.evaluate(f'window.__timelines.main.seek({t}, false); 0'); f = os.path.join(b, f'_still_{i:02d}.png'); pg.screenshot(path=f); stills.append(f)
        br.close()
    res['stills'] = stills
    return res


def overlaps(rec, pad=8):
    hits = []
    for c in rec['cap']:
        for h in rec['faces']:
            b = h['b']
            if c[0] - pad < b[2] and c[2] + pad > b[0] and c[1] - pad < b[3] and c[3] + pad > b[1]:
                hits.append(h['sel'])
    return hits


def fit_captions(ep, plan, out, sty):
    """move caption groups to the next row in style.json captions.rows_y while they would cover a face."""
    rows = sty.get('captions', {}).get('rows_y', [1500, 1300, 330])
    b = build(ep, plan, out, sty); pr = probe_build(b, plan)
    for _ in range(len(rows) - 1):
        bad = [r['gi'] for r in pr['groups'] if overlaps(r)]
        if not bad:
            break
        for gi in bad:
            g = plan['GROUPS'][gi]; cur = g.get('y', rows[0]); g['y'] = rows[min(len(rows) - 1, (rows.index(cur) if cur in rows else 0) + 1)]
        log(f'captions: moved {len(bad)} group(s) off faces')
        b = build(ep, plan, out, sty); pr = probe_build(b, plan)
    return b, pr


def contact(images, path, cols=4, w=270, labels=None):
    from PIL import Image, ImageDraw
    ims = [Image.open(f).convert('RGB').resize((w, int(w * 16 / 9))) for f in images]
    rows = math.ceil(len(ims) / cols); h = ims[0].height
    sheet = Image.new('RGB', (cols * w, rows * h), (12, 12, 14)); d = ImageDraw.Draw(sheet)
    for i, im in enumerate(ims):
        x, y = (i % cols) * w, (i // cols) * h; sheet.paste(im, (x, y))
        if labels:
            d.rectangle([x, y, x + w, y + 22], fill=(0, 0, 0)); d.text((x + 6, y + 4), labels[i], fill=(235, 235, 235))
    sheet.save(path, quality=88); return path


# ---------------------------------------------------------------------------------------------------------- run
def main(argv):
    if not argv or argv[0].startswith('-'):
        print(__doc__); return 2
    slug = argv[0]; opt = set(argv[1:]); sty = style()
    T = {}; tstart = time.time()
    def stage(name, t0):
        T[name] = round(time.time() - t0, 1); log(f'  [{name}: {T[name]} s]')
    ep, st = load_story(slug)
    out = os.path.join(ep, 'out'); os.makedirs(out, exist_ok=True)
    text = narration(st); nw = len(script_words(text))
    LMIN, LMAX = float(sty['length']['min']), float(sty['length']['max'])
    log(f"== {st['title']}  ({len(st['lines'])} lines, {nw} words; target {LMIN:.0f}-{LMAX:.0f} s)")
    fake = '--fake-voice' in opt
    t0 = time.time()
    if fake:
        wav, W = fake_voice(text, os.path.join(out, 'audio'))
    else:
        wav, W, _ = build_voice(text, os.path.join(out, 'audio'), force='--force-voice' in opt, log=log,
                                take=st.get('voice_take'), pronounce=st.get('pronounce'))
        wav, W = line_gaps(wav, W, st, float(sty.get('line_gap', 0.6)))
    stage('voice', t0)
    W = [dict(w, start=round(w['start'] + OFF, 3), end=round(w['end'] + OFF, 3)) for w in W]
    plan = make_plan(st, W, sty); plan['fake_voice'] = fake
    END = plan['END']
    log(f'length: {END:.1f} s (narration {W[-1]["end"] - OFF:.1f} s + lead-in/tail)')
    if not LMIN <= END <= LMAX:
        wps = len(W) / max(1, W[-1]['end'] - W[0]['start'])
        need = (LMIN + 1.5 - END) if END < LMIN else (LMAX - 1.5 - END)
        msg = f'episode would be {END:.1f} s; target {LMIN:.0f}-{LMAX:.0f} s. {"Add" if need > 0 else "Cut"} about {abs(round(need * wps))} words, then rerun.'
        if not fake:
            raise Fail(msg)
        log('  warning: ' + msg)
    t0 = time.time()
    b, pr = fit_captions(ep, plan, out, sty)
    json.dump(pr, open(os.path.join(out, 'probe.json'), 'w'), indent=1)
    json.dump(plan, open(os.path.join(out, 'plan.json'), 'w'), indent=1)
    stage('build+probe', t0)
    need = int(sty.get('qa', {}).get('min_layers', 3))
    thin = [s for s in pr['shots'] if len(s['layers']) < need]
    if thin:
        log(f'  warning: shots with < {need} motion layers: ' + ', '.join(str(s['i'] + 1) for s in thin))
    if '--stills' in opt or '--no-render' in opt:
        t0 = time.time()
        at = [(s['i'], round((s['t0'] + s['t1']) / 2, 2)) for s in plan['shots']]
        pr2 = probe_build(b, plan, shots_at=at)
        contact(pr2['stills'], os.path.join(out, 'stills.jpg'), labels=[f"{i + 1} {plan['shots'][i]['set']} {t}s" for i, t in at])
        stage('stills', t0); log('stills:', os.path.join(out, 'stills.jpg'))
        return 0
    t0 = time.time()
    silent = os.path.join(out, 'video_silent.mp4')
    if '--reuse-render' in opt and os.path.exists(silent):
        log('render: reusing video_silent.mp4 (--reuse-render)'); r = subprocess.CompletedProcess([], 0)
    else:
        r = subprocess.run(HF + ['render', '-o', silent], cwd=b, shell=(os.name == 'nt'))
    if r.returncode or not os.path.exists(silent):
        raise Fail('hyperframes render failed (see output above)')
    stage('render', t0)
    t0 = time.time()
    import mix
    final = os.path.join(out, f'{slug}.mp4')
    mix.mix(plan, pr, wav, OFF, silent, final, out, sty)
    stage('mix', t0)
    t0 = time.time()
    import deliver
    deliver.thumbnail(st, plan, out); deliver.caption(st, out, sty)
    stage('thumbnail+caption', t0)
    T['total_local'] = round(time.time() - tstart, 1)
    json.dump(T, open(os.path.join(out, 'timing.json'), 'w'), indent=1)
    if '--skip-qa' not in opt:
        rc = subprocess.run([PY, os.path.join(K, 'qa.py'), slug]).returncode
        if rc:
            raise Fail('QA failed: fix the issues listed above, then rerun (the voice is cached).')
    log(f'done: {final}')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except Fail as e:
        print('FAIL:', e); sys.exit(1)
