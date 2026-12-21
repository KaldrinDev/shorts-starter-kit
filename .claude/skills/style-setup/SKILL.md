---
name: style-setup
description: First-run setup of the channel's own look and sound - interview the user (niche, tone, art style, palette, captions, characters, narrator voice, music mood), then write style.json and build their own sets, characters, props and music bed for this kit. Use when the user says "set up my style", "set up my channel", "change my look", "new art style", or when style.json still says placeholder.
---

# Set up your channel's style

Goal: a look and sound that is **the user's own**, recognisable, and clearly different from other faceless channels.
The kit ships with placeholders (`lib/sets/studio.js`, `lib/chars/block.js`, `lib/props/basic.js`, the example
music bed). This skill replaces them with modules built for the user's niche.

## 1. Interview (short, friendly, one or two questions at a time)
Ask, and offer 3-4 concrete options for each so they can just pick (they can also describe their own):
1. **Niche and audience**: what are the videos about? Who watches? Example topics for the first 5 episodes.
2. **Tone**: e.g. curious and upbeat / calm and cosy / dramatic documentary / funny and fast / eerie but not gory.
3. **Art style**: e.g. paper cut-out collage, bold geometric / Bauhaus shapes, isometric miniature worlds, risograph
   print with halftone texture, neon line art on black, chunky claymation-look shapes, blueprint / diagram, pixel art,
   watercolour washes, comic panels with halftone, minimal infographic. Ask for a reference channel or image they like
   (to learn from, never to copy).
4. **Colour palette**: offer 3 palettes that fit the art style (5-7 hex colours each: two backgrounds, ground, ink,
   accent, accent2, shade). Show them as a quick preview (step 3) if they can't decide.
5. **Captions**: font feel (clean sans / rounded / condensed bold / serif / handwritten), colours, highlight style
   (`color` = the spoken word changes colour, `box` = the spoken word sits on a coloured box), uppercase or not,
   outline or shadow, words per group (1-3).
6. **Characters**: do they want a recurring host/mascot, a cast, or no characters at all (objects, maps, diagrams)?
   What shape language? (e.g. tall paper silhouettes, geometric robots, animals, blob creatures, stick figures with
   big hands, faceless mannequins, hand-drawn doodles.)
7. **Narrator voice**: gender/age/accent/energy. Send them to https://fish.audio to browse voices and paste the
   voice id into `voice.json` ("voice"). Speed stays 1.0.
8. **Music mood**: curious / upbeat / chill / tense / epic / dreamy / quirky (or describe). Tempo feel.
9. **Length**: typical range (e.g. 30-45 s, 45-60 s, 60-90 s) and their handle for the end card.

### Keep it distinct (required)
Steer away from these, which are already the signature look of an existing faceless channel. If the user asks for
one of them, suggest a different direction instead:
- a flat cartoon cast with **round heads** (circle-head characters with dot eyes),
- **skeleton / bone monsters** built from segments,
- **parchment-scroll** flashbacks or shadow-puppet backstory scenes on old paper,
- **pink karaoke keywords** (hot-pink highlighted caption words) with a pink speech-bubble end card,
- a **moonlit folk-horror palette** (deep indigo/navy night sky, big glowing moon, mist bands, lantern light).
Also don't recreate any specific existing channel, show or game's characters or look.

## 2. Write `style.json`
Fill every field: `channel` (name, handle, niche, tone, narrator), `look` (art_style description, palette, grain 0-0.3,
vignette 0-0.6), `captions` (font, font_file, weight, size 60-84, colours, highlight, uppercase, outline_px, shadow,
words_per_group, max_chars, rows_y), `end_card`, `music` (file + volume ~0.18-0.26), `length` {min, max},
`line_gap`, `hashtags` (5 that fit the niche), `qa.min_layers` (keep 3 unless the style is deliberately minimal: 2).

**Font**: it must be a font file with a licence that allows redistribution (SIL OFL is ideal). Get it with
`npm pack @fontsource/<font-name>` in a temp folder, take `files/<font>-latin-<weight>-normal.woff2`, copy it into
`lib/fonts/`, add its licence file next to it, and point `captions.font_file` at it. Google Fonts are all OFL/Apache.

## 3. Build the visual modules
Read `lib/registry.js` (the module API), `lib/fx.js` (motion helpers) and the placeholder modules as working examples.
Write new files; then delete or keep the placeholders as the user prefers (keep `studio.js` until the new sets render).

**Sets** (`lib/sets/<name>.js`, 4-6 to start, chosen for the niche: e.g. for space facts: launch pad, orbit, planet
surface, control room, star map). Each set:
- draws 4+ depth layers back to front with `ctx.layer(k, svg)` (k = 0 sky/backdrop ... 1 character plane ... 1.2 foreground),
- adds at least 3 **moving** layers and registers each with `ctx.add('name')` (drifting shapes, particles, weather,
  blinking lights, scrolling clouds, water shimmer, light sweeps; use `Fx.*` or `Kit.tl` tweens over `ctx.t0..ctx.t1`),
- creates `ctx.plane('main', 1)` for characters/props, declares `spots` (left/center/right at the ground line, plus
  anything special) and `lights` presets with `palettes` overrides,
- declares `ambience: [{file, vol, lowpass}]` from `lib/audio/` (only CC0 or self-made files; credit them in
  `lib/audio/CREDITS.md`),
- takes a few `set_opts` for variety (e.g. `view`, `crowd`, `word`, a toggle for a key object).
Colours always come from `ctx.P` (the palette), so a palette change restyles everything.

**Characters** (`lib/chars/<kind>.js`), in the chosen shape language. Each needs: ground contact at 0,0, about
400-600 px tall, one element with class `face` (captions avoid it), and ideally `.body`, `.eyes`, `.mouth`,
`.arm-l`, `.arm-r` (with `data-pivot="x y"` at the shoulder) and 3-5 `.expr-<name>` groups (neutral, happy,
surprised, worried, ...; only `expr-neutral` visible by default). Options via the cast spec (colours, outfit,
accessories), so one module can make several distinct people. Add custom actions in `actions:` if the style needs them.

**Props** (`lib/props/<file>.js`): 8-15 objects the niche uses all the time, plus info graphics in the channel style
(the kit's `card`, `counter`, `chart`, `arrow` can be restyled or replaced).

Rules: deterministic only (no Math.random: use `ctx.r` / `Kit.rng(seed)`; no CSS animations; everything on `Kit.tl`).
Flat SVG is fastest to render; filters (blur, drop-shadow) are fine in moderation.

## 4. Music bed
Add a preset for their mood to `MOODS` in `tools/music_bed.py` (tempo, key, scale, chords, lead instrument, bass,
drums, pad), or write a new instrument function if the mood needs one (e.g. a synth arp for retro-tech, soft
strings for cosy). Then:
```
python tools/music_bed.py --mood <their-mood> --seed 1 --out lib/audio/music/theme.mp3
```
Make 2-3 seeds, let them pick, set `style.json` music.file, and add a line to `lib/audio/CREDITS.md`
("synthesised locally by tools/music_bed.py"). Never use commercial music or AI music with unclear rights.

## 5. Preview and iterate
Write `episodes/style-test/story.yaml`: one line per set (each set at each light, the cast doing a few actions and
expressions, several props), then:
```
python make_episode.py style-test --fake-voice --stills
```
Show `episodes/style-test/out/stills.jpg` to the user. Iterate until they love it. Then render it fully
(`python make_episode.py style-test --fake-voice`) and check the qa-sheet passes (layers, exposure, captions).
Finally, check side by side that nothing drifted toward the "Keep it distinct" list.

## 6. Wrap up
Update `episodes/example/story.yaml` to use the new sets/cast (so the example shows their style), summarise the
style in a few lines, and tell them they're ready: "make an episode about <topic>".
