"""Quality gate for a rendered episode. Exits 1 with a clear message unless every check passes.

    python qa.py <slug>

 1 duration inside style.json length.min-max        5 every shot has >= qa.min_layers moving layers (default 3)
 2 loudness -14 +/-1 LUFS, no clipping               6 word timing drift < 120 ms (whisper on the final mix vs captions)
 2b voice over FX: voice >= 6 dB above effects in    7 no black frames except the intended fades
    95% of speech, >= 2 dB always                    8 exposure: frames not crushed to black or blown out
 3 captions inside the safe zone, never over a face
 4 no shot < 1.2 s, no static stretch > 3.5 s (motion measured on the render)
With --fake-voice renders, 2b and 6 are skipped (the narration is silent).
Writes episodes/<slug>/out/qa.json and qa-sheet.jpg. Look at qa-sheet.jpg before you post anything.
"""
import os, sys, json, subprocess
K = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, K); sys.path.insert(0, os.path.join(K, 'lib'))
import numpy as np

SAFE = dict(x0=90, x1=990, y0=250, y1=1660)     # TikTok/Shorts UI: right rail, bottom caption bar, top bar
FPS = 6


def frames(video, fps=FPS, w=270, h=480):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', video, '-vf', f'fps={fps},scale={w}:{h}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)


def luma(f):
    return f[..., 0] * .299 + f[..., 1] * .587 + f[..., 2] * .114


def main(slug):
    out = os.path.join(K, 'episodes', slug, 'out'); video = os.path.join(out, f'{slug}.mp4')
    sty = json.load(open(os.path.join(K, 'style.json'), encoding='utf8'))
    plan = json.load(open(os.path.join(out, 'plan.json'))); R = []
    fake = bool(plan.get('fake_voice'))
    def check(name, ok, detail, skip=False):
        R.append(dict(check=name, ok=bool(ok), skipped=skip, detail=detail))
        print(('SKIP ' if skip else 'PASS ' if ok else 'FAIL ') + f'{name}: {detail}', flush=True)
    if not os.path.exists(video):
        print('FAIL: no video at', video); return 1
    # 1 duration
    lo, hi = float(sty['length']['min']), float(sty['length']['max'])
    dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', video], capture_output=True, text=True).stdout)
    check('duration', lo <= dur <= hi, f'{dur:.2f} s (target {lo:.0f}-{hi:.0f}, style.json length)')
    # 2 loudness + clipping
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', video, '-af', 'loudnorm=I=-14:TP=-1.5:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
    L = json.loads(r[r.rindex('{'):r.rindex('}') + 1]); I, TP = float(L['input_i']), float(L['input_tp'])
    a = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', video, '-vn', '-f', 'f32le', '-acodec', 'pcm_f32le', '-'], capture_output=True).stdout, np.float32)
    clip = int((np.abs(a) >= .999).sum())
    check('loudness', abs(I + 14) <= 1 and TP <= -.5 and clip == 0, f'{I:.1f} LUFS, true peak {TP:.1f} dBTP, {clip} clipped samples')
    # 2b voice over FX
    vm = os.path.join(out, 'voice_margin.json')
    if fake:
        check('voice_over_fx', True, 'fake voice: no narration to measure', skip=True)
    elif os.path.exists(vm):
        m = json.load(open(vm))
        check('voice_over_fx', m['ok'], f"voice beats FX by {m['p5']:.1f} dB in 95% of speech (need 6), worst {m['min']:.1f} dB at {m['min_t']:.1f} s (need 2)")
    else:
        check('voice_over_fx', False, 'no voice_margin.json: re-run the mix')
    # 3 captions: safe zone + faces (fresh probe of the built page)
    import make_episode as M
    pr = M.probe_build(os.path.join(out, 'build'), plan)
    bad_zone, bad_face = [], []
    for rec in pr['groups']:
        for c in rec['cap']:
            if c[0] < SAFE['x0'] or c[2] > SAFE['x1'] or c[1] < SAFE['y0'] or c[3] > SAFE['y1']: bad_zone.append(rec['gi']); break
        if M.overlaps(rec, pad=4): bad_face.append(rec['gi'])
    words = lambda gi: ' '.join(w['text'] for w in plan['GROUPS'][gi]['words'])
    check('captions', not bad_zone and not bad_face, f"{len(pr['groups'])} groups; outside safe zone: {[words(g) for g in bad_zone] or 'none'}; over a face: {[words(g) for g in bad_face] or 'none'}")
    # 4 shot lengths + static stretches (motion on the render, captions cropped out)
    lens = [round(S['t1'] - S['t0'], 2) for S in plan['shots']]; short = [i + 1 for i, d in enumerate(lens) if d < 1.2]
    F = frames(video); Y = np.stack([luma(f) for f in F])
    crop = Y[:, 20:20 + (int(480 * .76) - 20) // 6 * 6, :]
    small = crop.reshape(crop.shape[0], crop.shape[1] // 6, 6, crop.shape[2] // 6, 6).mean(axis=(2, 4))
    diff = np.abs(np.diff(small, axis=0)).mean(axis=(1, 2))
    still = diff < .28; run, worst, worst_t = 0, 0, 0
    for k, s in enumerate(still):
        run = run + 1 if s else 0
        if run > worst: worst, worst_t = run, (k + 1) / FPS
    longest = worst / FPS
    check('shot pacing', not short and longest <= 3.5, f'shortest shot {min(lens):.2f} s (shots < 1.2 s: {short or "none"}); longest static stretch {longest:.2f} s (ends {worst_t:.1f} s); {len(lens)} shots, mean {np.mean(lens):.2f} s')
    # 5 moving layers per shot
    need = int(sty.get('qa', {}).get('min_layers', 3))
    thin = [(s['i'] + 1, s['layers']) for s in pr['shots'] if len(s['layers']) < need]
    check('layers', not thin, f"moving layers per shot: {[len(s['layers']) for s in pr['shots']]} (need {need})" + (f'; thin: {thin}' if thin else ''))
    # 6 timing drift: whisper on the final audio vs the times the captions use
    if fake:
        check('timing drift', True, 'fake voice: nothing to transcribe', skip=True)
    else:
        from voice import whisper_words
        wav = os.path.join(out, 'qa_audio.wav'); subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', video, '-ac', '1', '-ar', '16000', wav], check=True)
        WH = whisper_words(wav)
        sm = __import__('difflib').SequenceMatcher(None, [M.norm(w['text']) for w in plan['W']], [M.norm(w['text']) for w in WH], autojunk=False)
        dr = [abs(plan['W'][b.a + k]['start'] - WH[b.b + k]['start']) for b in sm.get_matching_blocks() for k in range(b.size)]
        med = float(np.median(dr)) * 1000 if dr else 999; p90 = float(np.percentile(dr, 90)) * 1000 if dr else 999
        check('timing drift', med < 120 and len(dr) > .7 * len(plan['W']), f'median {med:.0f} ms, p90 {p90:.0f} ms over {len(dr)}/{len(plan["W"])} matched words')
        open(os.path.join(out, 'heard_final.txt'), 'w', encoding='utf8').write(' '.join(w['text'] for w in WH))
    # 7 blank / black frames outside intended fades
    fades = [(0, .7), (plan['END'] - .9, plan['END'] + 1)] + [(s['tin']['t0'] - .1, s['tin']['t1'] + .15) for s in pr['shots'] if s.get('tin') and s['tin'].get('black')]
    blank = []
    for k, y in enumerate(Y):
        t = k / FPS
        if y.mean() < 3 and np.percentile(y, 99) < 14 and not any(a <= t <= b for a, b in fades): blank.append(round(t, 2))
    check('blank frames', not blank, f'{len(blank)} unintended black frames' + (f' at {blank[:8]}' if blank else ''))
    # 8 exposure: most frames have real contrast, not crushed to black or blown out
    idx = [int(round(x)) for x in np.linspace(FPS * 1.5, len(F) - FPS * 1.5, 16)]
    st = np.array([(np.median(Y[k]), np.percentile(Y[k], 99) - np.percentile(Y[k], 1)) for k in idx])
    dark = int((st[:, 0] < 18).sum()); flat = int((st[:, 1] < 40).sum()); blown = int((st[:, 0] > 235).sum())
    check('exposure', dark <= 2 and flat <= 2 and blown == 0, f'of 16 sample frames: {dark} very dark, {flat} flat (low contrast), {blown} blown out; median brightness {np.median(st[:, 0]):.0f}/255')
    # contact sheet
    from PIL import Image, ImageDraw
    W_, H_ = 200, 356
    sheet = Image.new('RGB', (W_ * 8, H_ * 2 + 24), (16, 16, 18)); d = ImageDraw.Draw(sheet)
    bad = [x['check'] for x in R if not x['ok']]
    d.text((8, 5), f"{plan['title']}  |  {dur:.1f} s  |  {I:.1f} LUFS  |  {'ALL PASS' if not bad else 'FAILS: ' + ', '.join(bad)}", fill=(235, 235, 235))
    for k, fi in enumerate(idx):
        sheet.paste(Image.fromarray(F[fi]).resize((W_, H_)), ((k % 8) * W_, 24 + (k // 8) * H_)); d.text(((k % 8) * W_ + 4, 28 + (k // 8) * H_), f'{fi / FPS:.1f}s', fill=(255, 255, 255))
    sheet.save(os.path.join(out, 'qa-sheet.jpg'), quality=86)
    json.dump(dict(slug=slug, passed=not bad, fake_voice=fake, results=R), open(os.path.join(out, 'qa.json'), 'w'), indent=1)
    print('qa-sheet:', os.path.join(out, 'qa-sheet.jpg'))
    if not bad:
        print('QA PASSED' + (' (fake voice: voice checks skipped, not for publishing)' if fake else '')); return 0
    print('QA FAILED:', ', '.join(bad)); return 1


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(2)
    sys.exit(main(sys.argv[1]))
