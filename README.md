# Audio-as-Code on Termux — Ambient Space Workflow

A low-friction, hot-reloading setup for **amelodic ambient space music** powered by SuperCollider 3.14 + JACK2 (OpenSL ES).

## The 3-Command Workflow

```bash
cd ~/audio-as-code

./edit.sh                         # Open patch.scd with live audio — save to crossfade
./play.sh presets/deep_void.scd   # Just listen (or hot-reload on save; Ctrl+C to stop)
./random.sh                       # Live seed surfer (Enter=next, p=prev, m=mood, s=save, e=edit)
./random.sh --mood dark           # Surf a specific mood (drift|cathedral|orbital|starlight|monolith|dark)
./random.sh 4242                  # Replay/surf starting from a specific seed
./random.sh 4242 --save           # Save a favorite seed -> presets/seed_4242.scd
./random.sh 4242 --edit           # Save & open seed directly in live hot-reload editor
./render.sh 60 my_drift           # Export 60s to recordings/my_drift.wav
```

- **Only one file to edit:** [patch.scd](patch.scd)
- **In `nano`:** `Ctrl+O` then `Enter` saves & crossfades; `Ctrl+X` exits and stops audio
- **Zero clicks/pops:** every save crossfades smoothly over 2.5 seconds
- **Typo-safe:** if you make a syntax error, the previous sound keeps playing

## Layer Cheat Sheet

Most knobs are `0.0` to `1.0`. `freq` is in Hz. Comment out a line with `//` to mute it.

| Function | What it sounds like | Main knobs |
| --- | --- | --- |
| `~space.value(...)` | Master airy reverb & width | `size`, `damp`, `mix`, `width`, `level` |
| `~bpm.value(bpm)` | Tempo for `~chords` & `~motif` | `bpm` (default `60`) |
| `~blocks.value(...)` | Per-block semitone & octave shifts | `semis`, `motifOcts`, `blockBeats`, `shiftLayers` |
| `~arc.value(...)` | Macro arrangement & timbral tide | `energy` (per-block `0..1` array), `glide` |
| `~void.value(...)` | Warm open foundation pad | `freq`, `warmth`, `level`, `followChords` |
| `~nebula.value(...)` | Luminous drifting stereo cloud | `freq`, `drift`, `brightness`, `level` |
| `~solarWind.value(...)` | Airy breezing filtered wind | `tone`, `gust`, `level` |
| `~shimmer.value(...)` | Pure radiant overtone mist | `freq`, `density`, `level` |
| `~pulse.value(...)` | Gentle harmonic breathing | `freq`, `rate`, `depth`, `level`, `followChords` |
| `~pulsar.value(...)` | Soft distant starlight glints | `freq`, `rate`, `decay`, `level` |
| `~choir.value(...)` | Serene celestial formant choir | `freq`, `vowel`, `drift`, `level` |
| `~ice.value(...)` | Pure harmonic crystalline partials | `freq`, `frost`, `drift`, `level` |
| `~abyss.value(...)` | Warm resonant harmonic chamber | `freq`, `metal`, `depth`, `level`, `followChords` |
| `~comet.value(...)` | Drifting luminous aurora arc | `freq`, `speed`, `tail`, `level` |
| `~chords.value(...)` | Slow or flowing chord progression | `progression`, `durs`, `level`, `tone`, `attack`, `release`, `followBass`, `voice` (`\swell`, `\keys`, `\brass`, `\organ`, `\glass`) |
| `~motif.value(...)` | Sparse chime/arp note sequence | `notes`, `durs`, `voice` (`\bell`, `\pluck`, `\marimba`, `\keys`, `\flute`, `\swell`, `\glass`, `\brass`, `\organ`), `release`, `level`, `tone`, `panSpread`, `followChords` |

## Mood Profiles (`--mood`)

Each mood couples tempo, reverb character, chord register/cadence, instrument palette, and modal tilt:

| Mood | Tempo | Character |
| --- | --- | --- |
| `auto` | — | Pick a mood automatically from the seed (default) |
| `drift` | `50–70 BPM` | Slow meditative cosmic drift, lush space, deep pads & sparse motifs |
| `cathedral` | `56–76 BPM` | Celestial choir & organ/brass harmonies, wide resonant halls |
| `orbital` | `66–94 BPM` | Rhythmic cosmic sequencer flow, crisp space, arps & flowing chords |
| `starlight` | `60–84 BPM` | Weightless crystalline sparkle, brighter modal tilt, high shimmer & chimes |
| `monolith` | `44–62 BPM` | Monumental dark-cinematic space drone, low harmonies & slow swells |
| `dark` | `38–58 BPM` | Brooding subterranean dark ambient, sub-bass gravity, damped caverns & Phrygian shadows |

## Presets

- `presets/deep_void.scd` — dark cavernous gravity drone
- `presets/solar_wind.scd` — sweeping wind + warm nebula + slow pulse
- `presets/starlight_mist.scd` — airy high glassy shimmer

Copy a preset into `patch.scd` or pass it directly to `./edit.sh`, `./play.sh`, or `./render.sh`.

---

## Raw SuperCollider (Optional)

If you ever want to write raw SuperCollider code from scratch:

```bash
./start-audio.sh examples/01_hello_synth.scd   # Run a standalone script
./start-audio.sh examples/02_ambient_drone.scd # Generative ambient example
./start-audio.sh                               # Interactive sclang REPL
```

Override JACK sample rate / buffer period with env vars if needed:

```bash
JACK_RATE=48000 JACK_PERIOD=512 ./edit.sh
```

## License

Licensed under the [GNU General Public License v3.0](LICENSE).
