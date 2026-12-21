"""Narration: Fish TTS with your voice (voice.json), then word times with faster-whisper (audio decoded by ffmpeg,
aligned to the script words with difflib). Cached by a hash of the text + voice settings, so re-runs are free.

Performance tags such as [whispering] or [excited] and pauses such as [break] go to the TTS but never show in captions.
"""
import os, re, json, hashlib, subprocess, difflib

K = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def script_words(text):
    """caption words: the script without [tags]."""
    return re.sub(r'\[[^\]]*\]', ' ', text).split()


def probe(f):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f],
                                capture_output=True, text=True).stdout.strip())


def decode16k(wav):
    import numpy as np
    return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', wav, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'],
                                        capture_output=True).stdout, np.float32)


def voice_cfg():
    return json.load(open(os.path.join(K, 'voice.json'), encoding='utf8'))


_MODEL = {}


def whisper_words(wav, model=None):
    from faster_whisper import WhisperModel
    model = model or voice_cfg().get('whisper_model', 'medium.en')
    if model not in _MODEL:
        _MODEL[model] = WhisperModel(model, device='cpu', compute_type='int8')
    segs, _ = _MODEL[model].transcribe(decode16k(wav), word_timestamps=True, vad_filter=False)
    return [dict(text=w.word.strip(), start=w.start, end=w.end) for s in segs for w in s.words]


norm = lambda t: re.sub(r'[^a-z0-9]', '', t.lower())


def align(words, WH):
    """script words -> [start, end] from whisper words; unmatched runs are spread by length between neighbours."""
    sm = difflib.SequenceMatcher(None, [norm(t) for t in words], [norm(w['text']) for w in WH], autojunk=False)
    out = [None] * len(words)
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            w = WH[blk.b + k]; out[blk.a + k] = [w['start'], w['end']]
    i = 0
    while i < len(words):
        if out[i] is None:
            j = i
            while j < len(words) and out[j] is None:
                j += 1
            t0 = out[i - 1][1] if i > 0 else 0.0
            t1 = out[j][0] if j < len(words) else (WH[-1]['end'] if WH else t0 + .3 * (j - i))
            L = [len(words[k]) + 1 for k in range(i, j)]; tot = sum(L); t = t0
            for k in range(i, j):
                d = (t1 - t0) * L[k - i] / tot; out[k] = [t, t + d]; t += d
            i = j
        else:
            i += 1
    matched = sum(b.size for b in sm.get_matching_blocks())
    return [dict(text=words[k], start=round(out[k][0], 3), end=round(out[k][1], 3)) for k in range(len(words))], matched / max(1, len(words))


def spoken(text, extra=None):
    """apply the pronunciation map (voice.json `pronounce` + story.yaml `pronounce`) to the text sent to the TTS only.
    Tip: write unusual words in normal case; TTS voices often spell ALL-CAPS words letter by letter."""
    m = {**(voice_cfg().get('pronounce') or {}), **(extra or {})}
    for k, v in sorted(m.items(), key=lambda kv: -len(kv[0])):
        text = re.sub(r'(?<![\w-])' + re.escape(k) + r'(?![\w-])', v, text)
    return text


def build_voice(text, outdir, force=False, log=print, take=None, pronounce=None):
    cv = voice_cfg()
    if take is not None: cv['take'] = take      # story.yaml `voice_take:` = which Fish render of this script to keep
    os.makedirs(outdir, exist_ok=True)
    say = spoken(text, pronounce).replace('*', '')
    key = hashlib.md5(json.dumps([say, cv['voice'], cv['speed'], cv['atempo'], cv['temperature'], cv.get('top_p'), cv.get('take', 0)]).encode()).hexdigest()[:12]
    wav, wj, kf = (os.path.join(outdir, n) for n in ('narration.wav', 'words.json', 'voice.key'))
    if not force and all(os.path.exists(p) for p in (wav, wj, kf)) and open(kf).read() == key:
        log('voice: cached'); return wav, json.load(open(wj)), False
    from fish import tts
    raw = os.path.join(outdir, f'tts_{key}.mp3')
    if not os.path.exists(raw):
        log(f"voice: Fish TTS {cv.get('name') or cv['voice']}, {len(script_words(text))} words (take {cv.get('take', 0)})")
        tts(say, cv['voice'], raw, speed=cv['speed'], temperature=cv['temperature'], top_p=cv['top_p'], model=cv['model'])
    flt = f"atempo={cv['atempo']}," if abs(cv['atempo'] - 1) > 1e-3 else ''
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-af',
                    f'{flt}highpass=f=70,equalizer=f=3000:t=q:w=1.2:g=2,acompressor=threshold=-18dB:ratio=3:attack=5:release=80,loudnorm=I=-16:TP=-1.5',
                    '-ar', '48000', '-ac', '1', wav], check=True)
    log(f"voice: aligning words (faster-whisper {cv.get('whisper_model', 'medium.en')}; the first run downloads the model)")
    WH = whisper_words(wav, cv.get('whisper_model'))
    res, ratio = align(script_words(text), WH)
    json.dump(res, open(wj, 'w'), indent=0)
    heard = ' '.join(w['text'] for w in WH)
    open(os.path.join(outdir, 'heard.txt'), 'w', encoding='utf8').write(heard)
    takes = os.path.join(outdir, 'takes'); os.makedirs(takes, exist_ok=True)   # every take kept for comparison (tools/voice_metrics.py)
    tk = cv.get('take', 0)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', wav, os.path.join(takes, f'take{tk}.wav')], check=True)
    open(os.path.join(takes, f'heard{tk}.txt'), 'w', encoding='utf8').write(heard)
    open(kf, 'w').write(key)
    log(f'voice: {probe(wav):.1f} s, {len(res)} words, {ratio:.0%} matched by whisper')
    return wav, res, True


def fake_voice(text, outdir, wps=2.75):
    """layout testing without a TTS call: silent wav + evenly paced word times (pauses at punctuation / [break])."""
    os.makedirs(outdir, exist_ok=True); t = .05; res = []
    for tok in re.findall(r'\[[^\]]*\]|\S+', text):
        if tok.startswith('['):
            t += .45 if 'break' in tok else 0; continue
        d = .12 + .055 * len(tok); res.append(dict(text=tok, start=round(t, 3), end=round(t + d, 3))); t += d + .05
        if re.search(r'[.?!]$', tok): t += .35
        elif tok.endswith(','): t += .15
    wav = os.path.join(outdir, 'narration_fake.wav')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=mono', '-t', str(t + .3), wav], check=True)
    return wav, res
