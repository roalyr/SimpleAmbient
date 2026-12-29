# Agent Instructions — SimpleAmbient (Audio-as-Code)

High-signal invariants and regression guards for working on this repository. Read this before editing `space/engine.scd`, `space/library.py`, `space/generate_random.py`, `space/tui*.py`, or any launcher script.

## 1. Project Overview & File Map

Termux / Linux + SuperCollider 3.14 + PipeWire-JACK / JACK2 (ALSA / OpenSL ES) setup for live-coded, hot-reloading ambient space music (GNU GPLv3 — see `LICENSE`).

- **`space/engine.scd`** — Audio engine: master bus, 10 texture SynthDefs, 9 sequence SynthDefs (`\space_bell`, `\space_swell`, `\space_keys`, `\space_brass`, `\space_organ`, `\space_glass`, `\space_pluck`, `\space_marimba`, `\space_flute`), `~arc`, `~blocks`, `~chords`, `~motif`, click-free hot-reload loop, live telemetry (`SPACE_STATE:`, `SPACE_CHORD:`), `SPACE_CTRL_REQ` (`resetpos`, `pause`, `resume`, `restart`, `nextblock`), and `SPACE_RENDER_REQ` in-engine WAV recording. **Core SuperCollider UGens only (no `sc3-plugins`).**
- **`space/library.py`** — Unified pure-data library with mood suitability tags + `*_for_mood()` helpers (textures, bands, scales, progressions, voicings, pentatonic maps, 30 arps, 19 motifs, 14 ordered Key Shifts, numeric Dynamics labels, `DYNAMICS_SMOOTHNESS`, moods, voices, registers, cadences, and UI labels).
- **`space/generate_random.py`** — Deterministic seeded preset generator (stdlib Python only) importing & re-exporting from `space/library.py`.
- **`tui.sh` / `space/tui.py` / `space/tui_state.py` / `space/audio_convert.py`** — Live studio TUI: 4 texture slots + per-slot & section volumes, `Shift Target` & `Dyn Smooth` toggles, seed-only TUI RNG, pattern sparkline, live loop bar, `Space`/`.`/`Tab` transport, `[m]` mute, `[w]` WAV render (defaults to 1 full loop) + optional 3-quality OGG conversion (`libsndfile` via `ctypes`, `oggenc`/`ffmpeg` fallback; note `SFC_SET_VBR_ENCODING_QUALITY` is inverted: `0.0` = highest quality), `.tui_session.scd` autosave/resume, and auto-`Custom` preservation for manual `[e]` edits.
- **`space/lib_audio.sh` / `install.sh`** — Shared platform/audio helpers and Linux/Termux installer (`--check`).
- **`random.sh`** — Interactive live crossfading seed surfer (single persistent `sclang` process) plus `--mood`, `--save`, `--edit`, `--print`.
- **`edit.sh` / `play.sh` / `render.sh`** — Live editor, listener, and offline WAV renderer (`recordings/*.wav`).
- **`patch.scd` & `presets/*.scd`** — Active user patch and saved presets (must stay 100% backward-compatible).
- **`start-audio.sh` / `examples/*.scd`** — Raw standalone SuperCollider launchers and examples.

## 2. Termux Environment & Tooling Rules

- **Available:** `sclang` (3.14.x), `scsynth`, `jackd` (including `jack_dummy.so` for silent headless tests), `jack_lsp`, `python3` (stdlib only).
- **Not installed:** `which` (use `command -v`), `numpy`, `ffmpeg`, `sox` (analyze WAVs using Python `wave`, `struct`, `array`, and `math`).
- **`sclang` CLI quirks:**
  - Never pass `-e` or `/dev/stdin` (`Primitive '_FileLength' failed` or REPL hang). Always execute a real `.scd` file.
  - Terminate scripts with `0.exit;` or `if (fails > 0) { 1.exit; } { 0.exit; };` — never `0.exit(fails)` (throws/hangs).
- **Process & audio hygiene:**
  - Check `ps -ef | grep -E 'jackd|sclang|scsynth' | grep -v grep` before/after tests. Always clean up spawned daemons via `trap`.
  - Never blast automated test audio through `opensles`; use `Score.recordNRT` or `jackd -r -d dummy`.

## 3. DSP & Engine Invariants (`space/engine.scd`)

### Master Bus & Sub-Bass Phase Coherence
- Keep `1x` sub fundamentals in `\space_void`, `\space_pulse`, and `\space_abyss` mono-coherent (`! 2`). Put stereo detuning only on harmonics (`> 125 Hz`). Stereo-detuned sub fundamentals invert L/R phase (`MinCorr = -0.98`) and cancel in mono.
- In `\space_master`, keep sub-bass (`< 135 Hz`) mono-coherent and **out of `FreeVerb2`**. Apply mid-side `width` only above the `135 Hz` crossover.
- `FreeVerb2` has no internal L/R cross-feed: preserve explicit true-stereo cross-feed + gently modulated `AllpassC` pre-diffusion, `8.2 kHz` reverb high-cut, `.lag(1.2)` on master controls, and `softclip` + `Limiter`.

### Mode-Agnostic 12-TET Overtones & Stereo Symmetry
- Never bake a Major 3rd (`2.5`) into drone/texture SynthDefs (clashes against minor/dorian chords). Use octaves, `7.midiratio`, `19.midiratio`, and `14.midiratio` (sus2 9th).
- Keep pitched air drift subtle (`\space_comet`: `±0.0045` ≈ `±8c`, never `±0.06` / ±1 semitone siren wobble).
- Interleave partial amplitudes in `Splay.ar` (`\space_shimmer`, `\space_ice`) so L/R power stays balanced (never monotonic `[0.30..0.10]`).
- Keep `\space_abyss` stereo comb/resonator structure symmetric with delay floor `0.0015s` (never `0.004s`).

### Safe `.clip()` Pitch Floors
Keep SynthDef lower `.clip()` bounds well below the lowest shifted/transposed note so layers never freeze on a floor while others transpose:
- `void`, `pulse`, `abyss`: `28 Hz` | `swell`, `keys`, `brass`, `organ`: `40 Hz` | `nebula`: `45 Hz`
- `choir`, `comet`, `bell`, `pluck`, `marimba`, `glass`: `55 Hz` | `shimmer`: `80 Hz` | `ice`, `pulsar`, `flute`: `110 Hz`

### NRT Loudness Calibration Targets
Measure every new or modified SynthDef in NRT (no NaN/Inf, clean headroom, balanced L/R):
- Low foundations (`void`, `abyss`, `pulse`): `-27..-35 dB` RMS
- Mid pads (`nebula`, `choir`): `-31..-36 dB` RMS
- Air/high textures (`solarWind`, `comet`, `shimmer`, `ice`): `-37..-43 dB` RMS (`pulsar` Peak ~`-25 dB`)
- Chord voices (`swell`, `keys`, `brass`, `organ`, `glass`): within **`±2.5 dB`** of `\space_swell` (`-34.9 dB`)
- Motif voices (`bell`, `pluck`, `marimba`, `keys`, `flute`): within **`±2.5 dB`** of `\space_bell` (`-34.3 dB`)

### SuperCollider Language & Hot-Reload Rules
- Declare **all `var`s at the very top** of every `{ ... }` block.
- Never name `Event` pseudo-methods `stop`, `play`, `free`, or `reset` (`Object` shadows them).
- Keep `~loadPatch` order-independent: defer `~blocks`/`~arc`/`~chords`/`~motif` player startup until `compiled.value` succeeds, reset `~space` to `~defaultSpace` when `~space` is commented out, and roll back all state on syntax/runtime error.
- Preserve deterministic beat-boundary micro-offsets: `~blocks`/`~arc` at `+0ms`, `~chords` at `+0.001` beats, `~motif` at `+0.002` beats.
- Keep `arcGlide` clipped to `0.5..60.0s`, interpolate `~chords`/`~motif` via `~currentArcEnergy` (smoothstep across `~arcGlide * 0.65`) with all numeric motif notes always playing (no hard mute or note dropping), and gate `~blockMotifOct` by `~blockShiftMotif`.
- Sanitize user-edited collections/durations (`asArray`, empty-array fallback, `durs` clamped `>= 0.125` beats) so saving `durs: [0]` or `notes: []` never freezes `sclang`.
- Poll `patchPath` via `File.readAllString` content diff (not integer-second `File.mtime`, which misses sub-second reloads).
- Preserve 100% backward compatibility with older presets omitting `voice:` on `~chords` (default `\swell`), `followBass:`, `followChords:`, or `~arc`.

## 4. Harmonic, Rhythmic & Generator Invariants (`space/generate_random.py`)

- **Zero out-of-key Hz clamping:** Never `min`/`max`-clamp layer frequencies to arbitrary Hz (creates microtonal drift). Pick exact multiples `(0.5, 1, 2, 4, 8)` of `root` that naturally stay inside each SynthDef's safe range. Keep `LOW_BAND` and `MID_BAND` tonic-anchored.
- **Mode-safe progressions (zero diminished chords):**
  - `dorian`: omit degree `5` (`vi°`)
  - `natural_minor`: omit degree `1` (`ii°`)
  - `phrygian`: omit degree `4` (`v°`); exclude `shimmer` (`14.midiratio` M9 clashes with `b2`) and direct `[1,2,5]` motifs (`b2` vs `5` tritone)
  - `mixolydian`: omit degree `2` (`iii°`)
  - `lydian`: omit degree `3` (`#iv°`)
- **Validated 3-note chord voicings (no post-hoc `±12` folding):** Reject any voicing with `len != 3` or pairwise interval in `{1, 2, 6, 11, 13}`. Accept `(0, 4, 8)` add9 only when `n2 - n0 == 14`. Enforce low-interval limit: whenever `n0 < 48` (`C3`), require `n1 - n0 >= 7`.
- **Zero 3-chord overlap:** Scale `attack` and `release` per `chord_voice` and `min_chord_sec` so `attack + hold + release < 1.65 * min_chord_sec` (`~chords` allows `attack >= 0.01s` for `\keys`; gate `2.0`-beat chords to `bpm <= 76`).
- **Mode-aware anhemitonic pentatonic motifs/arps:** Map minor modes through `(0, 2, 3, 4, 6, 7)` and major modes (`mixolydian`/`lydian`) through `(0, 1, 2, 4, 5, 7)` (`suspended_dawn` `(0, 1, 4)` is universal). Every pattern must include at least one `Rest()`, arp `step_sec >= 0.34s`, and avoid duplicating `chord_voice` on `~motif`.
- **Macro blocks, `~arc` & chord tracking:**
  - Force `shiftLayers: true` whenever `shiftChords` is `true` and `semis` contains any non-zero shift (keeping drones locked to chords across `Shift Target` modes).
  - Never stack negative `semi` and `-12` `motifOct` in the same block.
  - Align `blockBeats` to integer multiples of `chord_cycle_beats` with `blockBeats * 60 / bpm >= 16s`.
  - Keep Block 1 `~arc` energy inviting (`>= 0.52`, typically `0.58..0.78`) before quiet valleys (`0.36..0.45`).
  - Detect true chord root across inversions (`[0,3,7]`, `[0,4,7]`, `[0,2,7]`) rather than assuming `chord[0]` is root. Fold tracked bass shifts into `MIDI 33..46` (`55..116 Hz`), or down to `MIDI 28..46` (`41..116 Hz`) when `baseMidi` is intentionally placed in the dark sub-bass octave. Snap motif notes against the actual sounding transposed chord pool using semitone-/tritone-free pools (`m7`, `add9`, `sus2`, open `5th`) so 3rd-less voicings never snap out of scale.
- **Manual-tweakability ergonomics:** Keep formatted lines narrow for Termux `nano`, print mood description + structure summary + MIDI/Hz scale table in the header, and include pre-tuned commented-out `// ~...` companion lines.

## 5. CLI & Workflow Invariants

- **`random.sh` live surfer:** Keep one persistent `sclang` process alive; symlink `$LIVE_PATCH -> presets/seed_<SEED>.scd` during `[e]` editing (survives in-place and atomic saves), then restore a file copy on editor exit so surfing never overwrites saved presets. Preserve non-TTY fallback.
- **`tui.sh` / `space/tui.py`:** Keep autosave (`.tui_session.scd`, gitignored) unmuted; keep playback position preserved on individual tweaks (`resetpos` only on full scene switches: `r`, `l`, `Mood Preset`, `.`). Never overwrite `live.scd` when `PATCH ERR` occurs on `[e]` exit.
- **`play.sh` / `render.sh`:** Validate patch file existence (and positive numeric duration in `render.sh`) before booting JACK2/SC.
- **Mood sync:** Keep `MOOD_DESCRIPTIONS` and mood summaries in sync across `space/library.py`, `random.sh`, and `README.md`.

## 6. Required Verification Checklist

Before wrapping up changes, run whichever checks cover the files you touched:

1. **NRT SynthDef calibration** (any DSP/gain edit in `space/engine.scd`): verify RMS window, safe Peak (`< -10 dB`), balanced `|L - R|`, no extreme anti-phase sub cancellation, and zero NaN/Inf.
2. **2,000-seed statistical & musical audit** (any edit in `space/generate_random.py`): assert **`0 / 2000` defects** (no bad chord intervals, low-interval mud, 2-note collapses, 3-chord overlaps, mid-chord cuts, Hz clamps, block clips, or motif clashes) and healthy variety across modes, registers, cadences, lengths, and voices.
3. **`sclang` compile sweep:** compile 100 generated presets + 100 uncommented-companion variants + `space/engine.scd` + `patch.scd` + all `presets/*.scd` with `0` failures.
4. **Headless JACK (`jackd -r -d dummy`) E2E render & PTY smoke test** (engine/CLI changes): confirm `SPACE_RENDER_DONE`, zero `SPACE_PATCH_ERROR`, balanced RMS/Peak, and clean surfer key handling (`Enter`, `p`, `m`, `s`, `e`, `q`).
5. **Cleanup:** remove temporary scratch files and verify no lingering `jackd`/`sclang`/`scsynth` processes. Do not auto-commit unless requested.
