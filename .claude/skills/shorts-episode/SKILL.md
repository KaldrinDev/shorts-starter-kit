---
name: shorts-episode
description: Make a new faceless animated Short / TikTok with this kit - research the topic, write episodes/<slug>/story.yaml, render the narration, build and render the video, pass qa.py and hand over the MP4, thumbnail and caption. Use when the user says "make an episode about X", "make a short about X", "new video", "another one", or asks to fix or re-render an episode.
---

# Make an episode

Everything runs from the kit folder (the one with `make_episode.py`). Read `style.json` first: it holds the
channel's niche, tone, palette, caption style, music and length window. If `style.json` still says
`"art_style": "placeholder ..."` or `lib/sets/` only has `studio.js`, suggest running the **style-setup** skill first
(the example set and boxy character are placeholders, not a look to publish with). You can still make a test episode.

Python: use `python` (or `python3` on Mac). If a command fails because something is missing, see README "Install".

## 1. Pick and research the topic
- Pick something that fits `style.json` channel.niche. Don't copy another creator's episode or angle.
- **Two independent sources for every factual claim** (official sites, museums, universities, reputable press,
  the sources cited on Wikipedia, not Wikipedia alone). Record them in `sources:` as `{claim, refs: [url, url]}`.
- A detail with only one source, or sources that disagree: leave it out of the script, or frame it as
  "some say..." / "one theory is...". Never invent quotes, numbers or names.
- Real people and victims: respectful, no gore, nothing defamatory. Medical/financial topics: no advice.

## 2. Write `episodes/<slug>/story.yaml`
Start from `episodes/example/story.yaml` (copy the folder, rename it, rewrite the content).

**Script rules**
- **The hook is line 1**: the most surprising fact or question, landing in the first 3 seconds. No intro, no "hey guys".
- Talk to one person. Mix short punches with flowing lines. Use questions ("The blood? [break] Blue.").
- Every line = one shot, 4-16 words. Shots must be at least 1.2 s. 8-20 lines.
- End on `cta:` (a question that invites comments); it is voiced as the last line and shows an end card.
- **Length**: the video must land inside `style.json` length.min-max. At a natural pace that is about
  2.4-2.7 words per second, minus the pauses. `make_episode.py` tells you exactly how many words to add or cut.
  Fit the length by changing the words, **never** by speeding the voice up.
- Write unusual words in normal case (`Nguyen`, not `NGUYEN`): TTS voices spell ALL-CAPS words letter by letter.
  CAPS on one short stressed word mid-line is fine ("It's BLUE."), never at the very end of a line.

**Performance direction (required on every line)**: Fish voices read flat unless directed.
- Start every sentence with an emotion tag, varied, never the same twice in a row: `[whispering]` hooks/secrets,
  `[curious]` setups, `[excited]` big facts, `[shocked]` reveals, `[serious]` consequences, `[sad]` loss,
  `[emphatic]` strong claims, `[laughing]`/`[amused]` for light moments if the tone allows.
- Ellipses for held beats ("Three days later... it was gone."), `[break]` / `[long-break]` for dramatic pauses.
- Tags and `[break]`s are spoken directions only; they never show in captions.

**Visual fields per line** (see `lib/episode.js` and each module's header comment for options)
- `set:` a set from `lib/sets/` (+ `light:` preset, `set_opts:`). Vary sets and lights; change something every shot.
- `chars:` from `cast:` (top of the file: `name: { kind: <character module>, ...options }`), each with `spot`
  (left/center/right or x), `facing`, `face` / `faces: {word: expression}`, `action`/`actions` with `at: word`,
  `talk: true`. Built-in actions: enter, exit, jump, bounce, nod, shake, spin, pop, shrink, grow, wave, point, walk, tilt, hide, show.
- `props:` from `lib/props/` with options (`pop: word`, `float`, `spin`, `glow`, `spot`, `s`, ...).
- `camera:` push, pull, push_fast, pan_left, pan_right, parallax, tilt_up, tilt_down, drift, or
  `{move: push, punch: true, at: word}` / `{move: shake, at: word}`.
- `transition:` crossfade (default), cut, black, flash, wipe, slide, zoom. Use the loud ones on beats, not every line.
- `emphasis: [word]`: at most one highlighted keyword per line.
- `sfx: [{name: impact, at: word}]` (names in `lib/mix.py` SFX, or a file in `lib/audio/`).
- `caption_y: 1300` lifts one line's captions off a busy area.
- `custom: name` + `episodes/<slug>/extra.js` (`window.EXTRA = {name(ctx, env, H){...}}`) for a one-off visual.

Top-level fields: `title, hook, thumb_title, thumb_accent, thumb: {line, at}, post_caption, description, hashtags`
(5), `cast, sources, lines, cta`, optional `voice_take`, `pronounce: {Word: respelling}`, `music: off`, `music_vol`.

## 3. Voice, layout check
```
python make_episode.py <slug> --stills
```
This renders the narration once (cached; costs Fish credit only when the text or take changes), times every word,
and writes `out/stills.jpg` (one frame per shot). **Look at it.** Fix empty or cluttered shots, characters cut off,
captions over important things, repeated-looking shots. Re-run `--stills` (the voice stays cached).

**Pronunciation**: read `out/audio/heard.txt` (what the speech recogniser heard) against the script, name by
name. A mangled word → add a respelling to `pronounce:` in story.yaml (or `voice.json` for channel-wide words).

**Takes**: Fish reads differ a lot. Render 3-4 takes: change `voice_take: 1`, `2`, `3` and re-run
`--stills` each time (every take is kept in `out/audio/takes/`). Compare them:
```
python tools/voice_metrics.py episodes/<slug>/out/audio/takes/take*.wav
```
Keep the take with the highest pitchIQR (7.5+ is lively, ~6 is flat), no gap over ~1.2 s, every word right,
and a length that fits. Set `voice_take:` to it.

**Pauses**: the kit splices silence so every break between lines is at least `style.json` line_gap (0.6 s).
Budget for it in the length.

## 4. Render
```
python make_episode.py <slug>
```
Renders the video (~1-3 min), mixes it (voice over sidechain-ducked effects, constant music bed, -14 LUFS),
makes `thumbnail.jpg`, `caption.txt`, `description.txt`, then runs `qa.py`.
After audio-only changes: `python make_episode.py <slug> --reuse-render`.

## 5. QA before delivery (never skip)
`qa.py` must print **QA PASSED**: duration in the window; -14 ±1 LUFS, no clipping; voice at least 6 dB over
effects in 95% of speech; captions inside the safe zone and off faces; no shot under 1.2 s or static over 3.5 s;
enough moving layers per shot; word timing drift under 120 ms; no stray black frames; sane exposure.
Then **look** at `out/qa-sheet.jpg` and `out/thumbnail.jpg`, and compare `out/heard_final.txt` with the script.
Fix anything that looks off even if QA passed. Music too loud or quiet? `style.json` music.volume (or `music_vol:`
per episode); it stays at one constant level, it is not ducked.

## 6. Deliver
Tell the user where the files are: `episodes/<slug>/out/<slug>.mp4`, `thumbnail.jpg`, `caption.txt` (paste its
text in your reply), `description.txt` (YouTube description with every source). Don't post anything anywhere:
the user posts. Mention anything you weren't sure about (a claim, a pronunciation).

## Troubleshooting
- `No Fish Audio key` / `No voice picked`: README steps 5-6 (`.env` and `voice.json`).
- `episode would be X s`: add/cut the words it says.
- `unknown set/prop/character`: check the name against `lib/sets`, `lib/props`, `lib/chars`.
- `page error: ...`: a JS module has a bug; open `episodes/<slug>/out/build/index.html` in Chrome and check the console.
- Render fails: check `node -v` is 20+ and `ffmpeg -version` works.
- Test without spending credit: `python make_episode.py <slug> --fake-voice` (silent, layout only).
