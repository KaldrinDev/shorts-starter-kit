"""Make an original background music bed, synthesised locally (no samples, no licence, no Content ID risk).

    python tools/music_bed.py --mood curious --out lib/audio/music/my_bed.mp3
    python tools/music_bed.py --mood tense --bpm 92 --key D --seed 4 --out lib/audio/music/tense.mp3
    python tools/music_bed.py --list

Moods are presets below (tempo, scale, chords, instruments, drums). Add your own preset to MOODS, or ask Claude to
(the style-setup skill does this for your chosen mood). The bed is ~64 s, sits in the mid range (phone speakers),
fades in/out, and is meant to sit ~12 dB under the voice at a constant level (style.json music.volume).
"""
import argparse, os, subprocess, tempfile, wave
import numpy as np

SR = 44100
NOTE = {'C': 0, 'C#': 1, 'Db': 1, 'D': 2, 'D#': 3, 'Eb': 3, 'E': 4, 'F': 5, 'F#': 6, 'Gb': 6, 'G': 7, 'G#': 8, 'Ab': 8, 'A': 9, 'A#': 10, 'Bb': 10, 'B': 11}
SCALES = {'major': [0, 2, 4, 5, 7, 9, 11], 'minor': [0, 2, 3, 5, 7, 8, 10], 'dorian': [0, 2, 3, 5, 7, 9, 10], 'mixolydian': [0, 2, 4, 5, 7, 9, 10]}
# chords are scale degrees (0 = I). lead: marimba | pluck | keys | bell. drums: pattern names below or None.
MOODS = {
    'curious':  dict(bpm=100, key='F', scale='major', chords=[0, 4, 5, 3], lead='marimba', bass='round', drums='soft', pad=.6),
    'upbeat':   dict(bpm=118, key='G', scale='major', chords=[0, 5, 3, 4], lead='pluck', bass='bouncy', drums='pop', pad=.4),
    'chill':    dict(bpm=82, key='Eb', scale='major', chords=[1, 4, 0, 5], lead='keys', bass='round', drums='lofi', pad=.8),
    'tense':    dict(bpm=92, key='D', scale='minor', chords=[0, 0, 5, 6], lead='pluck', bass='pulse', drums='tick', pad=.9),
    'epic':     dict(bpm=96, key='C', scale='minor', chords=[0, 5, 2, 6], lead='bell', bass='pulse', drums='big', pad=1.0),
    'dreamy':   dict(bpm=76, key='A', scale='mixolydian', chords=[0, 6, 3, 0], lead='bell', bass='round', drums=None, pad=1.0),
    'quirky':   dict(bpm=108, key='Bb', scale='dorian', chords=[0, 3, 0, 4], lead='marimba', bass='bouncy', drums='tick', pad=.3),
}
DRUMS = {   # 16 steps per bar: k = kick, s = snare/clap, h = hat
    'soft': dict(k='x.......x.......', s='....x.......x...', h='..x...x...x...x.', vol=.55),
    'pop':  dict(k='x...x...x...x...', s='....x.......x...', h='x.x.x.x.x.x.x.x.', vol=.7),
    'lofi': dict(k='x......x..x.....', s='....x.......x...', h='x.x.x.x.x.x.x.xx', vol=.55),
    'tick': dict(k='x.......x.....x.', s='................', h='x.xxx.xxx.xxx.xx', vol=.45),
    'big':  dict(k='x.......x.x.....', s='....x.......x...', h='..x...x...x...x.', vol=.75),
}


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / d)


def tone(m, dur, kind, vel):
    n = int(dur * SR); t = np.arange(n) / SR; f = hz(m)
    if kind == 'marimba':
        w = np.sin(2 * np.pi * f * t) * env(n, .002, .35) + .35 * np.sin(2 * np.pi * f * 4 * t) * env(n, .001, .05)
    elif kind == 'pluck':
        w = sum(np.sin(2 * np.pi * f * k * t) / k ** 1.4 * np.exp(-t * (3 + 4 * k)) for k in range(1, 7)) * np.minimum(1, t / .003)
    elif kind == 'keys':
        w = (np.sin(2 * np.pi * f * t) + .3 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 3)) * env(n, .01, .9) * (1 + .15 * np.sin(2 * np.pi * 4.5 * t))
    elif kind == 'bell':
        w = (np.sin(2 * np.pi * f * t) + .5 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 2) + .25 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t * 4)) * env(n, .003, 1.1)
    else:
        w = np.sin(2 * np.pi * f * t) * env(n, .005, .4)
    return w * vel


def bass(m, dur, kind, vel):
    n = int(dur * SR); t = np.arange(n) / SR; f = hz(m)
    if kind == 'pulse':
        w = sum(np.sin(2 * np.pi * f * k * t) / k for k in range(1, 6)) * env(n, .005, .18)
    elif kind == 'bouncy':
        w = (np.sin(2 * np.pi * f * t) + .25 * np.sin(4 * np.pi * f * t)) * env(n, .004, .22)
    else:
        w = np.sin(2 * np.pi * f * t) * np.minimum(1, t / .01) * np.minimum(1, (dur - t) / .05).clip(0)
    return w * vel


def pad(ms, dur, amt):
    n = int(dur * SR); t = np.arange(n) / SR; e = np.minimum(1, t / 1.0) * np.minimum(1, (dur - t) / 1.0).clip(0)
    w = np.zeros(n)
    for m in ms:
        for d in (-.08, .08):
            w += np.sin(2 * np.pi * hz(m) * 2 ** (d / 12) * t)
    return w * e * .02 * amt


def drum(kind, n, rng):
    t = np.arange(n) / SR
    if kind == 'k':
        f = 45 + 80 * np.exp(-t * 30); return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) * .9
    noise = rng.standard_normal(n)
    if kind == 's':
        return (np.convolve(noise, np.ones(4) / 4, 'same') * np.exp(-t * 22) * .35 + np.sin(2 * np.pi * 190 * t) * np.exp(-t * 25) * .2)
    return np.diff(noise, prepend=0) * np.exp(-t * 70) * .12   # hat: high-passed noise tick


def make(mood, bpm=None, key=None, seed=1, seconds=64):
    p = dict(MOODS[mood]); bpm = bpm or p['bpm']; root = 48 + NOTE[key or p['key']]; sc = SCALES[p['scale']]
    rng = np.random.default_rng(seed); beat = 60 / bpm; bar = 4 * beat
    bars = max(8, int(round(seconds / bar / 4)) * 4); N = int(bars * bar * SR) + SR * 2
    L = np.zeros(N); R = np.zeros(N)
    def add(x, s, pan=.5):
        s = int(s); e = min(N, s + len(x)); x = x[:e - s]; L[s:e] += x * (1 - pan); R[s:e] += x * pan
    deg = lambda d, o=0: root + 12 * (o + d // 7) + sc[d % 7]
    patt = [0, 2, 1, 2, 0, 2, 1, 3]   # arpeggio over chord tones, eighth notes
    motif = [int(rng.integers(0, 5)) for _ in range(8)]   # a little seeded melody, repeated with variation
    for b in range(bars):
        c = p['chords'][b % len(p['chords'])]; tones = [deg(c), deg(c + 2), deg(c + 4), deg(c + 7)]
        s0 = b * bar * SR
        if p['pad'] and b % 1 == 0: add(pad([deg(c, 1), deg(c + 2, 1), deg(c + 4, 1)], bar + .3, p['pad']), s0)
        intro = b < 2
        for i, k in enumerate(patt):
            if intro and i % 2: continue
            v = (.16 if i % 2 == 0 else .11) * (1 + .08 * rng.standard_normal())
            add(tone(tones[k] + 12, 1.6, p['lead'], v), s0 + i * beat / 2 * SR, .3 + .4 * k / 3)
        for i in range(4 if p['bass'] != 'round' else 2):
            step = beat if p['bass'] != 'round' else 2 * beat
            add(bass(deg(c, -1) + (12 if p['bass'] == 'bouncy' and i % 2 else 0), step * .9, p['bass'], .3), s0 + i * step * SR)
        if b >= 4 and b % 8 in (4, 5, 6):   # a sparse top melody in the second half of each 8-bar phrase
            for i, m in enumerate(motif[:4]):
                add(tone(deg(c + m, 1) + 12, 1.2, 'bell' if p['lead'] != 'bell' else 'marimba', .05), s0 + (i * 2 + 1) * beat / 2 * SR, .65)
        dk = DRUMS.get(p['drums']) if p['drums'] and not intro else None
        if dk:
            for st in range(16):
                for kind in 'ksh':
                    if dk[kind][st] == 'x':
                        add(drum(kind, int(.4 * SR), rng) * dk['vol'] * (.8 + .2 * rng.random()), s0 + st * beat / 4 * SR, .5 if kind != 'h' else .62)
    def verb(x, taps):
        y = x.copy()
        for d, g in taps:
            k = int(d * SR); y[k:] += x[:-k] * g
        return y
    L = verb(L, [(.031, .3), (.067, .24), (.109, .18), (.173, .12), (.29, .07)])
    R = verb(R, [(.041, .3), (.079, .24), (.127, .18), (.191, .12), (.31, .07)])
    x = np.stack([L, R], 1)[:int(bars * bar * SR)]; x /= np.abs(x).max() * 1.12
    fi, fo = int(1.2 * SR), int(3 * SR)
    x[:fi] *= np.linspace(0, 1, fi)[:, None]; x[-fo:] *= np.linspace(1, 0, fo)[:, None]
    return x


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--mood', default='curious'); ap.add_argument('--bpm', type=float); ap.add_argument('--key')
    ap.add_argument('--seed', type=int, default=1); ap.add_argument('--seconds', type=float, default=64)
    ap.add_argument('--out', default='lib/audio/music/bed.mp3'); ap.add_argument('--list', action='store_true')
    a = ap.parse_args()
    if a.list:
        for k, v in MOODS.items(): print(f"{k:9s} {v['bpm']} bpm, {v['key']} {v['scale']}, lead {v['lead']}, drums {v['drums']}")
        return
    if a.mood not in MOODS:
        raise SystemExit(f"unknown mood '{a.mood}' (have: {', '.join(MOODS)})")
    x = make(a.mood, a.bpm, a.key, a.seed, a.seconds)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    tmp = os.path.join(tempfile.gettempdir(), 'music_bed_tmp.wav')
    with wave.open(tmp, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype('<i2').tobytes())
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp, '-b:a', '160k', a.out], check=True); os.remove(tmp)
    print(f'{a.out}: {len(x) / SR:.1f} s, mood {a.mood}')


if __name__ == '__main__':
    main()
