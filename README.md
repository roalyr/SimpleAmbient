# SimpleAmbient

Terminal-first generative ambient space synth powered by SuperCollider 3.14 over PipeWire-JACK / JACK2 (Linux & Termux).

![SimpleAmbient TUI](SimpleAmbientTUI.jpg)

## Setup

```bash
./install.sh          # Install deps, init workspace & verify
./install.sh --check  # Verify without modifying anything
```

On Termux without `termux-exec`, run `bash install.sh` / `bash tui.sh`.

## Commands

```bash
./tui.sh                          # Live TUI (resumes last autosaved session)
./tui.sh --mood dark              # Start on a mood (or pass a seed / .scd file)
./random.sh                       # Live seed surfer (Enter=next, m=mood, s=save, e=edit)
./edit.sh [preset.scd]            # Open patch.scd (or preset) in live hot-reload editor
./play.sh [preset.scd]            # Listen with hot-reload on save (Ctrl+C to stop)
./render.sh 60 my_drift           # Offline render -> recordings/my_drift.wav
```

All live edits crossfade smoothly over 2.5s. Syntax errors keep the previous sound playing.

## TUI Controls

| Key | Action | Key | Action |
| --- | --- | --- | --- |
| `Up/Dn` (`j/k`) | Select field | `Space` | Pause / resume |
| `Lt/Rt` | Adjust value / pick slot texture | `.` | Restart loop |
| `+/-` (`[`/`]`) | Slot volume / fine step | `Tab` | Jump to next block |
| `Enter` | Toggle ON/OFF / step | `m` | Mute / unmute app |
| `r` | New random seed | `w` | Render WAV (+ optional OGG) |
| `p` (`Bksp`) | Back / undo | `l` / `s` / `e` / `q` | Load / Save / Edit / Quit |

- Header shows live loop position (`Block`, `Dyn %`, `Chord`).
- `Shift Target` chooses which parts follow `Key Shifts`; `Dyn Smooth` adjusts cross-block dynamics glide (`Standard` / `Smooth` / `Ultra Smooth`).
- `[w]` defaults to 1 full loop and can also convert the WAV to `.ogg` (`Low` / `Medium` / `High` via `libsndfile`, or `oggenc`/`ffmpeg` fallback).
- Changes autosave to `.tui_session.scd` and preserve playback position on individual tweaks.
- Hand-edited blocks saved via `[e]` are auto-detected as `Custom` and preserved untouched.

## Moods (`--mood`)

| Mood | Tempo | Character |
| --- | --- | --- |
| `auto` | — | Pick mood from seed (default) |
| `drift` | `50–70 BPM` | Slow cosmic drift, deep pads & sparse motifs |
| `cathedral` | `56–76 BPM` | Choir, organ/brass & wide resonant halls |
| `orbital` | `66–94 BPM` | Rhythmic arps & flowing chords |
| `starlight` | `60–84 BPM` | Bright crystalline shimmer & chimes |
| `monolith` | `44–62 BPM` | Monumental dark-cinematic drone & swells |
| `dark` | `38–58 BPM` | Sub-bass dark ambient & Phrygian shadows |

## Patch API (`.scd`)

Comment a line with `//` to mute it. Knobs are mostly `0.0..1.0`; `freq` is Hz.

| Function | Role | Key args |
| --- | --- | --- |
| `~space.value(...)` | Master reverb & width | `size`, `damp`, `mix`, `width`, `level` |
| `~bpm.value(bpm)` | Tempo | `bpm` (default `60`) |
| `~blocks.value(...)` | Key/octave shifts per block | `semis`, `motifOcts`, `blockBeats`, `shiftLayers`, `shiftChords`, `shiftMotif` |
| `~arc.value(...)` | Global dynamics tide | `energy`, `glide` (`0.5..60s`) |
| `~void` / `~abyss` / `~pulse` | Low textures | `freq`, `level`, `followChords`, ... |
| `~nebula` / `~choir` | Mid textures | `freq`, `drift`, `level`, ... |
| `~solarWind` / `~comet` | Air textures | `tone`/`speed`, `gust`/`tail`, `level` |
| `~shimmer` / `~ice` / `~pulsar` | High textures | `freq`, `density`/`frost`/`rate`, `level` |
| `~chords.value(...)` | Chord progression | `progression`, `durs`, `level`, `voice` (`\swell` `\keys` `\brass` `\organ` `\glass`) |
| `~motif.value(...)` | Motif / arp sequence | `notes`, `durs`, `level`, `voice` (`\bell` `\pluck` `\marimba` `\keys` `\flute` + chord voices) |

## Audio Overrides & Raw SC

```bash
JACK_RATE=48000 JACK_PERIOD=512 ./tui.sh
AUDIO_BACKEND=pipewire ./tui.sh           # Linux: PipeWire-JACK (pw-jack)
JACK_DRIVER=alsa JACK_DEVICE=hw:0 ./play.sh
JACK_DRIVER=dummy ./render.sh 60 out      # Headless offline render
./start-audio.sh examples/02_ambient_drone.scd
```

## License

[GNU GPLv3](LICENSE)
