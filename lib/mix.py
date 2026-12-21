"""Episode mix: narration + ambience beds (declared by each set) + SFX cues + one constant music bed -> -14 LUFS, mux.

Two buses: the voice, and an FX bus (ambience + SFX). The voice sidechain-ducks the FX bus so effects never sit on
top of a word. The music is NOT ducked: it stays at one constant level the whole time (a pumping bed sounds cheap).
Stems are written so qa.py can check the voice beats the effects (voice_margin).
All bundled sounds are CC0 or synthesised locally (lib/audio/CREDITS.md).
"""
import os, json, subprocess, re

K = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(K, 'lib', 'audio')
# Ducking: FX bus drops ~8-10 dB under speech and recovers in ~0.4 s between lines. FX_TRIM = overall FX bus trim.
DUCK = {'thr': 0.03, 'ratio': 3, 'attack': 5, 'release': 380, 'look': 0.15}
FX_TRIM = -2.0
MARGIN = {'p5': 6.0, 'min': 2.0}   # voice must beat FX by 6 dB in 95% of speech windows, and by 2 dB always
ON_WORD = 0.5      # a hit that lands inside a spoken word plays at half volume (-6 dB); ducking alone misses fast transients
TAIL_MAX = {'thunder.mp3': 1.6}   # hard cut (with a 0.6 s fade) so long rolls don't fill the next pause
LONG = {'thunder.mp3': .6, 'swell.wav': .7, 'sting.wav': .7}
# name -> list of (file, volume, offset into the file where its hit is, so the hit lands on the cue)
SFX = {
    'tr_flash': [('impact-bass-1.mp3', .4, .05)], 'tr_black': [('whoosh1.mp3', .14, .55)],
    'tr_wipe': [('whoosh2.mp3', .2, 0)], 'tr_slide': [('whoosh3.mp3', .18, .6)], 'tr_zoom': [('whoosh1.mp3', .16, .55)],
    'whoosh': [('whoosh1.mp3', .2, .55)], 'swish': [('whoosh2.mp3', .22, 0)], 'impact': [('impact-bass-1.mp3', .5, .05)],
    'boom': [('impact-bass-2.mp3', .45, 1.8)], 'thunder': [('thunder.mp3', .8, 16.75)], 'sting': [('sting.wav', .55, 0)],
    'swell': [('swell.wav', .5, 0)], 'pop': [('click.wav', .35, 0)], 'click': [('click.wav', .3, 0)], 'clink': [('clink.wav', .3, 0)],
    'thud': [('thud.wav', .35, 0)], 'step': [('thud.wav', .3, 0), ('click.wav', .1, -.03)], 'stamp': [('stamp.wav', .5, 0)],
    'hiss': [('hiss.wav', .32, 0)], 'splash': [('splash.wav', .4, 0)], 'flap': [('flap.wav', .5, 0)],
}


def music_cfg(plan, sty):
    m = (sty or {}).get('music') or {}
    if str(plan.get('music', 'on')).lower() in ('off', 'false', 'none', '0') or not m.get('file'):
        return None
    f = os.path.join(K, m['file'])
    if not os.path.exists(f):
        print(f'mix: music file {f} not found, mixing without music'); return None
    return f, float(plan.get('music_vol') or m.get('volume', .22))


def run_graph(ins, script, args):
    """ffmpeg 7+ reads a filter graph from a file with -/filter_complex; older builds use -filter_complex_script."""
    base = ['ffmpeg', '-v', 'error', '-y'] + sum([['-i', f] for f in ins], [])
    r = subprocess.run(base + ['-/filter_complex', script] + args, capture_output=True, text=True, timeout=600)
    if r.returncode:
        r2 = subprocess.run(base + ['-filter_complex_script', script] + args, capture_output=True, text=True, timeout=600)
        if r2.returncode:
            raise RuntimeError('ffmpeg mix failed:\n' + r.stderr[-1500:] + '\n' + r2.stderr[-1500:])


def mix(plan, probe, narration, OFF, silent, final, out, sty=None):
    END = plan['END']; shots = plan['shots']
    ins = [narration]; fl = [f"[0:a]aresample=48000,aformat=channel_layouts=stereo,adelay={int(OFF * 1000)}|{int(OFF * 1000)}[a0]"]; lab = ['[a0]']
    def add_bed(f, v, off, t0, t1, lp, fade=.6):
        p = f if os.path.isabs(f) else os.path.join(A, f)
        if not os.path.exists(p):
            print(f'mix: ambience {f} not found, skipped'); return
        ins.append(p); k = len(ins) - 1; d = max(.2, t1 - t0)
        lpf = f',lowpass=f={lp}' if lp else ''
        fl.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,aloop=loop=-1:size=2e9,atrim={off}:{off + d},asetpts=PTS-STARTPTS{lpf},volume={v},"
                  f"afade=t=in:d={fade},afade=t=out:st={max(0, d - fade)}:d={fade},adelay={int(t0 * 1000)}|{int(t0 * 1000)}[b{k}]"); lab.append(f'[b{k}]')
    # ambience: each set declares `ambience: [{file, vol, offset, lowpass}]`; consecutive shots on the same bed merge
    amb = {s['i']: s.get('ambience') or [] for s in probe.get('shots', [])}
    runs = []
    for S in shots:
        key = json.dumps(amb.get(S['i'], []), sort_keys=True)
        t0 = max(0, S['t0'] - .4); t1 = min(END, S['t1'] + .2)
        if runs and runs[-1][0] == key: runs[-1][2] = t1
        else: runs.append([key, t0, t1])
    for key, t0, t1 in runs:
        for a in json.loads(key):
            add_bed(a['file'], a.get('vol', .3), a.get('offset', 0) + t0 * .37, t0, t1, a.get('lowpass', 0))
    rt = (sty or {}).get('room_tone') or {}
    if rt.get('file') and rt.get('volume'):
        add_bed(os.path.join(K, rt['file']), float(rt['volume']), 0, 0, END, 0, fade=1.0)
    # cues: from the page (transitions, character actions) + story.yaml `sfx:` per line
    cues = list(probe.get('sfx', []))
    for S in shots:
        for c in S.get('sfx', []) or []:
            c = c if isinstance(c, dict) else {'name': c}
            t = S['t0'] + .3
            at = c.get('at')
            if isinstance(at, (int, float)): t = S['t0'] + at
            elif at:
                for i in range(S['w0'], S['w1'] + 1):
                    if re.sub(r'[^a-z0-9]', '', plan['W'][i]['text'].lower()) == re.sub(r'[^a-z0-9]', '', str(at).lower()): t = plan['W'][i]['start']; break
            cues.append({'t': t, 'name': c['name'], 'vol': c.get('vol')})
    n = 0
    for c in cues:
        parts = SFX.get(c['name'], [])
        if not parts and os.path.exists(os.path.join(A, c['name'])): parts = [(c['name'], .5, 0)]   # a file name in lib/audio works too
        if not parts:
            print(f"mix: unknown sfx '{c['name']}' skipped (names: {', '.join(sorted(SFX))}, or a file in lib/audio)"); continue
        for f, v, off in parts:
            trim = max(0, off - .05); t = max(0, c['t'] - (.05 if off > 0 else 0) + (off if off < 0 else 0))
            ins.append(os.path.join(A, f)); k = len(ins) - 1; vol = (c.get('vol') or 1) * v
            if any(w['start'] - .5 <= t <= w['end'] for w in plan['W']): vol *= ON_WORD
            vol *= LONG.get(f, 1)
            cut = f",atrim=0:{TAIL_MAX[f]},afade=t=out:st={TAIL_MAX[f] - .6:.2f}:d=0.6" if f in TAIL_MAX else ''
            fl.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,atrim={trim:.3f},asetpts=PTS-STARTPTS{cut},volume={vol:.3f},adelay={int(t * 1000)}|{int(t * 1000)}[s{k}]")
            lab.append(f'[s{k}]'); n += 1
    fx = lab[1:]
    if not fx:   # no ambience or SFX at all: a silent FX bus keeps the graph the same shape
        fl.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{END}[sil]"); fx = ['[sil]']
    fl.append(f"{''.join(fx)}amix=inputs={len(fx)}:normalize=0:duration=longest,apad,atrim=0:{END}[fxraw]")
    fl.append(f"[a0]apad,atrim=0:{END},asplit=3[vo][vsc0][vstem]")
    fl.append(f"[vsc0]atrim=start={DUCK['look']},asetpts=PTS-STARTPTS,apad[vsc]")   # lookahead: hits on a word onset are already ducked
    fl.append(f"[fxraw][vsc]sidechaincompress=threshold={DUCK['thr']}:ratio={DUCK['ratio']}:attack={DUCK['attack']}:release={DUCK['release']}:knee=3,"
              f"volume={FX_TRIM}dB,atrim=0:{END},asplit=2[fxd][fxstem]")
    mc = music_cfg(plan, sty)
    if mc:
        ins.append(mc[0]); k = len(ins) - 1
        fl.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,aloop=loop=-1:size=2e9,atrim=0:{END},asetpts=PTS-STARTPTS,"
                  f"volume={mc[1]},afade=t=in:d=1.5,afade=t=out:st={max(0, END - 2.5)}:d=2.5[mus]")
    fl.append(f"[vo][fxd]{'[mus]' if mc else ''}amix=inputs={3 if mc else 2}:normalize=0:duration=longest,atrim=0:{END},afade=t=in:d=0.3,afade=t=out:st={END - 0.7}:d=0.7[mix]")
    raw, wav = os.path.join(out, 'mix_raw.wav'), os.path.join(out, 'mix.wav')
    vst, fst = os.path.join(out, 'stem_voice.wav'), os.path.join(out, 'stem_fx.wav')
    # one 6-channel output (mix | voice stem | FX stem), split afterwards: some ffmpeg builds hang on graphs with 3 outputs
    fl.append("[vstem]atrim=0:%s[vst2];[mix][vst2][fxstem]amerge=inputs=3[all]" % END)
    script = os.path.join(out, 'mix_filter.txt'); open(script, 'w').write(';\n'.join(fl))
    allw = os.path.join(out, 'mix_all.wav')
    run_graph(ins, script, ['-map', '[all]', '-ar', '48000', '-t', f'{END}', allw])
    for f, ch in ((raw, 'c0=c0|c1=c1'), (vst, 'c0=c2|c1=c3'), (fst, 'c0=c4|c1=c5')):
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', allw, '-af', f'pan=stereo|{ch}', f], check=True)
    if plan.get('fake_voice'):
        m = {'skipped': 'fake voice (silent narration)', 'ok': True}
        print('voice over FX: skipped (fake voice)')
    else:
        m = voice_margin(vst, fst, plan['W'])
        print(f"voice over FX during speech: median {m['median']:.1f} dB, worst 5% {m['p5']:.1f} dB, worst {m['min']:.1f} dB at {m['min_t']:.1f} s"
              f" ({m['under']} windows under {MARGIN['p5']} dB)")
    json.dump(m, open(os.path.join(out, 'voice_margin.json'), 'w'), indent=1)
    I = loud(raw)
    # gain to -14 then a limiter (loudnorm alone stalls short of the target on this kind of material)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-af', f'volume={-14 - I:.2f}dB,alimiter=limit=0.75:level=false:attack=2:release=60', wav], check=True)
    I2 = loud(wav)
    if abs(I2 + 14) > .4:
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-af', f'volume={-14 - I + (-14 - I2):.2f}dB,alimiter=limit=0.75:level=false:attack=2:release=60', wav], check=True)
    print(f'mix: {len(ins)} inputs, {n} sfx, loudness {I:.1f} -> {loud(wav):.1f} LUFS')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', silent, '-i', wav, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
                    '-movflags', '+faststart', '-shortest', final], check=True)
    for f in (allw,):
        try: os.remove(f)
        except OSError: pass
    return final


def loud(f):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', f, '-af', 'loudnorm=I=-14:TP=-1.5:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
    return float(json.loads(r[r.rindex('{'):r.rindex('}') + 1])['input_i'])


def voice_margin(vst, fst, W, win=.1):
    """Voice RMS minus FX RMS (dB) over 100 ms windows inside spoken words where the voice is actually sounding."""
    import numpy as np
    def rd(f):
        r = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True, check=True).stdout
        return np.frombuffer(r, np.float32)
    v, x = rd(vst), rd(fst); sr = 16000; out = []
    for w in W:
        t = w['start']
        while t < w['end'] - .05:
            a, b = int(t * sr), int(min(w['end'], t + win) * sr)
            if b - a > 400 and b <= len(v):
                vr = np.sqrt(np.mean(v[a:b] ** 2)) + 1e-9; xr = np.sqrt(np.mean(x[a:b] ** 2)) + 1e-9
                if vr > 10 ** (-35 / 20): out.append((min(60.0, 20 * np.log10(vr / xr)), t, 20 * np.log10(vr)))   # 60 = no audible FX
            t += win
    if out:   # keep the voiced core of each word (within 12 dB of the voice's loud level); breaths read as false alarms
        top = float(np.percentile([o[2] for o in out], 90)); out = [o for o in out if o[2] > top - 12]
    d = np.array([o[0] for o in out]) if out else np.array([99.0]); i = int(d.argmin())
    return {'median': float(np.median(d)), 'p5': float(np.percentile(d, 5)), 'min': float(d.min()),
            'min_t': float(out[i][1]) if out else 0, 'under': int((d < MARGIN['p5']).sum()), 'windows': len(d),
            'ok': bool(np.percentile(d, 5) >= MARGIN['p5'] and d.min() >= MARGIN['min'])}
