# Shorts starter kit

Make faceless animated YouTube Shorts and TikToks on your computer, with Claude Code doing the heavy lifting.

You give it a topic. It researches it (two sources per fact), writes a script with a strong hook, records the
narration with your AI voice, animates it in your own art style, adds karaoke captions, sound effects and music,
checks the result with an automatic quality gate, and hands you an MP4, a thumbnail and a ready-to-paste caption.

Every video is made from code (HTML + animation, rendered to video), so there are no stock clips and no per-video
AI-video costs. The only paid part is the voice (Fish Audio, a few cents per video).

---

## Install (once)

### Windows
1. **Claude Code**: https://claude.com/claude-code (install it, sign in).
2. **Python 3.12**: https://www.python.org/downloads/ . In the installer, tick **"Add python.exe to PATH"**.
3. **Node.js 20 or newer** (the LTS button): https://nodejs.org
4. **ffmpeg**: open PowerShell and run `winget install Gyan.FFmpeg`, then close and reopen PowerShell.
5. Check: `python --version`, `node -v`, `ffmpeg -version` should all print a version.

### Mac
1. **Claude Code**: https://claude.com/claude-code
2. **Homebrew** (if you don't have it): https://brew.sh
3. In Terminal: `brew install python@3.12 node ffmpeg`
4. Use `python3` wherever this guide says `python`.

### Then, in this folder (both systems)
Open a terminal in the kit folder and run:
```
pip install -r requirements.txt
python -m playwright install chromium
```
(Mac: `pip3` / `python3`.) The first real video also downloads a speech-recognition model (~1.5 GB, once).

### Voice (Fish Audio)
5. Make an account at https://fish.audio and add a little credit.
   Create an API key (your account menu -> **API keys**).
   Copy `.env.example` to a new file called `.env` in this folder and paste the key after `FISH_AUDIO_API_KEY=`.
   (`.env` never gets uploaded: it's in `.gitignore`.)
6. Pick a narrator: browse voices on fish.audio, open one you like, and copy its id (the long code in the page
   address). Paste it into `voice.json` as `"voice": "..."`. Claude can help you choose during setup.

### Check it works (no voice needed)
```
python make_episode.py example --fake-voice
```
After a minute or two you get `episodes/example/out/example.mp4` (silent, placeholder visuals) and **QA PASSED**.

---

## First run: make it yours

Open this folder in Claude Code and say:

> **set up my style**

Claude asks you a few questions (your niche, tone, art style, colours, captions, characters, narrator, music mood),
then builds your own scenes, characters, props and a music track. It shows you preview frames until you like it.
The example's boxy character and teal stage are just placeholders: don't publish with them.

## Every video after that

> **make an episode about** the deepest hole ever dug

Claude researches, writes `episodes/<name>/story.yaml`, records the voice (a few takes, keeps the liveliest),
checks the layout, renders, and runs the quality checks. You get, in `episodes/<name>/out/`:
- `<name>.mp4`: the video (1080x1920, loudness set for Shorts/TikTok)
- `thumbnail.jpg`, `caption.txt` (post text + hashtags), `description.txt` (YouTube description with sources)
- `qa-sheet.jpg`: frames from the video, to eyeball before posting

Want changes? Just say so ("make the hook punchier", "slower camera on line 3", "the music is too loud").

---

## Handy commands
```
python make_episode.py <name> --stills        # quick: voice + one frame per shot (out/stills.jpg)
python make_episode.py <name>                 # full render + mix + thumbnail + QA
python make_episode.py <name> --reuse-render  # re-mix and re-check without re-rendering (audio-only changes)
python make_episode.py <name> --fake-voice    # silent test, no voice credit used
python tools/voice_metrics.py episodes/<name>/out/audio/takes/take*.wav   # compare voice takes
python tools/music_bed.py --list              # music moods you can generate
```

## What's in here
- `make_episode.py`: the pipeline (story -> voice -> word timings -> plan -> animation -> render -> mix -> thumbnail -> QA)
- `qa.py`: the quality gate (length, loudness, voice clearly above effects, captions safe and off faces, pacing, black frames)
- `style.json`: your look and sound (palette, captions, music, length). `voice.json`: your narrator settings
- `lib/sets`, `lib/chars`, `lib/props`: your scenes, characters and objects (JavaScript + SVG)
- `lib/core.js`, `lib/episode.js`, `lib/fx.js`: the animation engine (camera moves, transitions, captions, motion helpers)
- `lib/mix.py`, `lib/voice.py`: audio mix and narration. `lib/audio/`: sound effects and ambience (all free to use, see `CREDITS.md`)
- `.claude/skills/`: the instructions Claude follows (`style-setup`, `shorts-episode`)

## Troubleshooting
- **"No Fish Audio key"**: step 5 (the `.env` file must be in this folder and named exactly `.env`).
- **"No voice picked"**: step 6.
- **"episode would be 75 s"**: the script is too long or short; Claude adds or cuts words.
- **Render fails**: check `node -v` (20+) and `ffmpeg -version`. Run the command again and paste the error to Claude.
- **pip not found (Windows)**: reinstall Python with "Add to PATH" ticked, or use `py -m pip install -r requirements.txt`.

Music and sound effects in this kit are self-made or CC0 (public domain), so they're safe to monetise. If you add
any sound, check its licence and add a line to `lib/audio/CREDITS.md`. Animation uses GSAP (free, https://gsap.com)
and HyperFrames (renders HTML to video). The caption font is Inter (SIL Open Font License, `lib/fonts/OFL-Inter.txt`).
