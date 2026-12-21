"""Compare narration takes and pick the liveliest one.

    python tools/voice_metrics.py episodes/<slug>/out/audio/takes/take*.wav

For each take: words per second, pitch range (pitchIQR, in semitones: higher = more expressive; a flat read is ~6,
a lively one 7.5+), the longest gap between words (over ~1.2 s sounds like a mistake) and the loudness range.
Keep the take with the highest pitchIQR that has no long gaps and reads every word right (check the transcript).
Then set `voice_take: N` in story.yaml.
"""
import sys, subprocess
import numpy as np


def load(f):
    return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True).stdout, np.float32)


def f0s(a, sr=16000):
    fr, hop, out = 1024, 256, []
    for i in range(0, len(a) - fr, hop):
        x = a[i:i + fr]
        if np.sqrt((x ** 2).mean()) < 0.015: continue
        x = x - x.mean(); c = np.correlate(x, x, 'full')[fr - 1:]
        lo, hi = int(sr / 400), int(sr / 65); k = lo + np.argmax(c[lo:hi])
        if c[k] > 0.45 * c[0]: out.append(sr / k)
    return np.array(out)


def main(files):
    from faster_whisper import WhisperModel
    m = WhisperModel('small.en', device='cpu', compute_type='int8')
    for f in files:
        a = load(f); segs, _ = m.transcribe(a, word_timestamps=True)
        W = [w for s in segs for w in s.words]
        if len(W) < 2: print(f, 'no speech found'); continue
        sp = W[-1].end - W[0].start; gaps = [W[i + 1].start - W[i].end for i in range(len(W) - 1)]
        p = f0s(a); st = 12 * np.log2(p / np.median(p))
        rms = np.array([np.sqrt((a[i:i + 1600] ** 2).mean()) for i in range(0, len(a) - 1600, 800)]); rms = rms[rms > 0.01]
        print(f"{f.replace(chr(92), '/').split('/')[-1]:14s} wps={len(W) / sp:.2f} pitchIQR={np.percentile(st, 90) - np.percentile(st, 10):.1f}st "
              f"maxgap={max(gaps):.2f}s dyn={20 * np.log10(np.percentile(rms, 90) / np.percentile(rms, 20)):.1f}dB\n    {' '.join(w.word.strip() for w in W)}")


if __name__ == '__main__':
    if len(sys.argv) < 2: print(__doc__); sys.exit(2)
    main(sys.argv[1:])
