#!/usr/bin/env python3
"""Deterministic seeded random preset generator for space/engine.scd.

Coherence & sound-quality guardrails:
- 6 mood archetypes (drift, cathedral, orbital, starlight, monolith, dark) spanning radiant
  cosmic shimmer through brooding subterranean dark ambient
- 5 consonant-triad modes (dorian, natural_minor, phrygian, mixolydian, lydian) with 2/3/4-chord cycles
- Sub-bass dark roots (down to G1 ~49 Hz, shifting down to ~36.7 Hz) and baritone motif octaves
- 3 chord registers (low_warm with low-interval guard, mid_open, high_airy)
- 3 cadence styles (short_flow, medium_drift, slow_bloom) with BPM- & voice-scaled envelopes
- Expanded chord voices (swell, keys, brass, organ, glass) and motif voices (bell, pluck,
  marimba, keys, flute, swell, glass, brass, organ) calibrated to a balanced post-master mix
- Macro arrangement & timbral breathing (~arc) for living multi-minute evolution
- Chord-following bass (followBass) and chord-aware motif voice leading (followChords)
- Strict frequency-band balance (at most 1 active layer per band)
- Pure tonic-anchored harmonic frequencies with zero out-of-key Hz clamping
- Mode-aware anhemitonic pentatonic arpeggios & breathing motifs with phrase rests
- Aligned macro block arcs (never cuts mid-chord or leaves drones clashing across keys)
- Human-friendly formatting + scale note cheat sheet + commented-out companion layers
"""

from __future__ import annotations

import argparse
import random
import secrets
import sys

# Strict frequency-band separation so layers never muddy each other
LOW_BAND = ("void", "abyss", "pulse")
MID_BAND = ("nebula", "choir")
AIR_BAND = ("solarWind", "comet")
HIGH_BAND = ("shimmer", "ice", "pulsar")

NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")

# 5 modes spanning dark subterranean phrygian/minor through luminous lydian
SCALES: dict[str, list[int]] = {
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "natural_minor": [0, 2, 3, 5, 7, 8, 10],
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "mixolydian": [0, 2, 4, 5, 7, 9, 10],
    "lydian": [0, 2, 4, 6, 7, 9, 11],
}

MAJOR_SCALES = ("mixolydian", "lydian")
MINOR_SCALES = ("dorian", "natural_minor", "phrygian")

# Mode-specific consonant 2-, 3-, and 4-chord progressions (zero diminished triads):
# - dorian: omits dim deg 5 (vi-dim)
# - natural_minor: omits dim deg 1 (ii-dim)
# - phrygian: omits dim deg 4 (v-dim); highlights dark bII (deg 1) & bVI (deg 5)
# - mixolydian: omits dim deg 2 (iii-dim)
# - lydian: omits dim deg 3 (#iv-dim)
PROGRESSIONS_BY_SCALE: dict[str, tuple[tuple[str, tuple[int, ...]], ...]] = {
    "dorian": (
        ("dorian_i_IV_i_VII", (0, 3, 0, 6)),
        ("dorian_i_VII_IV_i", (0, 6, 3, 0)),
        ("dorian_i_ii_IV_VII", (0, 1, 3, 6)),
        ("dorian_i_v_IV_VII", (0, 4, 3, 6)),
        ("dorian_i_III_VII_IV", (0, 2, 6, 3)),
        ("dorian_IV_i_VII_v", (3, 0, 6, 4)),
        ("dorian_i_IV_VII", (0, 3, 6)),
        ("dorian_i_IV_pendulum", (0, 3)),
    ),
    "natural_minor": (
        ("minor_i_v_VI_iv", (0, 4, 5, 3)),
        ("minor_i_iv_VI_VII", (0, 3, 5, 6)),
        ("minor_VI_VII_i_v", (5, 6, 0, 4)),
        ("minor_i_III_iv_v", (0, 2, 3, 4)),
        ("minor_i_VII_VI_VII", (0, 6, 5, 6)),
        ("minor_i_VI_III_VII", (0, 5, 2, 6)),
        ("minor_i_VI_VII", (0, 5, 6)),
        ("minor_i_VI_pendulum", (0, 5)),
    ),
    "phrygian": (
        ("phryg_i_bII_i_bVII", (0, 1, 0, 6)),
        ("phryg_i_bII_iv_i", (0, 1, 3, 0)),
        ("phryg_i_bVI_bII_i", (0, 5, 1, 0)),
        ("phryg_i_bVII_bVI_bII", (0, 6, 5, 1)),
        ("phryg_i_iv_bII", (0, 3, 1)),
        ("phryg_i_bVI_bVII", (0, 5, 6)),
        ("phryg_i_bII_pendulum", (0, 1)),
    ),
    "mixolydian": (
        ("mixo_I_VII_IV_I", (0, 6, 3, 0)),
        ("mixo_I_v_IV_VII", (0, 4, 3, 6)),
        ("mixo_I_IV_vi_VII", (0, 3, 5, 6)),
        ("mixo_I_ii_IV_I", (0, 1, 3, 0)),
        ("mixo_I_VII_IV", (0, 6, 3)),
        ("mixo_I_VII_pendulum", (0, 6)),
    ),
    "lydian": (
        ("lyd_I_II_I_V", (0, 1, 0, 4)),
        ("lyd_I_II_vi_V", (0, 1, 5, 4)),
        ("lyd_I_V_II_vi", (0, 4, 1, 5)),
        ("lyd_I_iii_II_I", (0, 2, 1, 0)),
        ("lyd_I_II_V", (0, 1, 4)),
        ("lyd_I_II_pendulum", (0, 1)),
    ),
}

# Candidate 3-voice scale-step templates (validated without post-hoc octave folding)
VOICING_TEMPLATES: tuple[tuple[int, int, int], ...] = (
    (0, 4, 9),  # open 10th triad (root + 5th + 10th)
    (0, 4, 8),  # open add9 (accepted only when 9th is major 9th = 14 semitones)
    (0, 2, 4),  # warm triad (root + 3rd + 5th)
    (2, 4, 7),  # first-inversion open triad (3rd + 5th + root)
    (4, 7, 9),  # second-inversion triad (5th + root + 10th)
)

# Mode-aware anhemitonic pentatonic degree maps (zero semitones & zero tritones in every mode):
# Minor pentatonic: 1, b3, 4, 5, b7, 8, b10, 11 -> scale degrees (0, 2, 3, 4, 6, 7, 9, 10)
#   (identical pitch-class offsets [0, 3, 5, 7, 10] across dorian, natural_minor, AND phrygian!)
# Major pentatonic: 1, 2, 3, 5, 6, 8, 9, 10     -> scale degrees (0, 1, 2, 4, 5, 7, 8, 9)
PENTATONIC_MINOR = (0, 2, 3, 4, 6, 7, 9, 10)
PENTATONIC_MAJOR = (0, 1, 2, 4, 5, 7, 8, 9)

# Arpeggios store abstract pentatonic slot indices (0..7) and always include a breathing Rest().
ARP_PATTERNS: tuple[
    tuple[str, tuple[int | None, ...], tuple[float | tuple[float, ...], ...]], ...
] = (
    ("rising_arp", (0, 1, 3, 5, 3, 1, 0, None), (0.5, 0.75, 1.0)),
    ("berlin_pulse", (0, 3, 1, 3, 0, 2, 4, None), (0.5, 0.75)),
    ("stardust_cascade", (5, 3, 1, 0, None, 4, 3, 1, 0, None), (0.5, 0.75, 1.0)),
    ("orbital_cycle", (0, 3, 5, 3, 1, 4, 3, None), (0.75, 1.0)),
    ("glass_pendulum", (0, 1, 3, 1, 0, 2, 3, None), (0.5, 0.75, 1.0)),
    ("comet_spiral", (0, 3, 5, 6, 5, 3, 2, None), (0.5, 0.75, 1.0)),
    ("binary_orbit", (0, 4, 0, 5, 0, 3, 1, None), (0.5, 0.75)),
    ("eclipse_stair", (6, 5, 3, 4, 3, 1, 2, 0, None), (0.5, 0.75, 1.0)),
    ("quasar_skip", (0, 3, None, 5, 4, 1, None, 3, 0, None), (0.5, 0.75)),
    ("solar_loom", (0, 2, 4, 1, 3, 5, 2, 4, 6, None), (0.5, 0.75)),
    ("lunar_ripple", (3, 5, 6, 7, 5, 4, 3, None), (0.75, 1.0)),
    (
        "tachyon_echo",
        (0, 3, 5, None, 4, 1, 3, None),
        ((0.75, 0.75, 1.0, 0.5, 0.75, 0.75, 1.0, 0.5),),
    ),
    ("nebula_weave", (0, 1, 4, 3, 5, 2, None), (0.5, 0.75, 1.0)),
    ("velvet_cascade", (5, 4, 3, None, 4, 3, 1, None, 3, 1, 0, None), (0.5, 0.75)),
    ("pulsar_pendulum", (5, 0, 5, 1, 5, 3, 4, None), (0.5, 0.75)),
    ("phase_five", (0, 3, 5, 2, None), (0.5, 0.75, 1.0)),
    (
        "astral_waltz",
        (0, 2, 3, 5, 3, 2, None),
        ((0.5, 0.5, 1.0, 0.5, 0.5, 1.0, 1.0),),
    ),
    ("horizon_mirror", (0, 2, 5, 7, 5, 2, 0, None), (0.5, 0.75, 1.0)),
    (
        "cosmic_clave",
        (0, 3, 4, 0, 5, 3, 1, None),
        ((0.75, 0.75, 0.5, 0.75, 0.75, 0.5, 1.0, 1.0),),
    ),
    ("drift_ladder", (0, 2, 1, 3, None, 2, 4, 3, 5, None), (0.5, 0.75)),
    ("zenith_fall", (7, 6, 5, 3, None, 5, 3, 1, 0, None), (0.5, 0.75, 1.0)),
    (
        "event_horizon",
        (0, 3, 5, 1, 4, 6, None),
        ((1.0, 0.5, 0.5, 1.0, 0.5, 0.5, 1.0),),
    ),
    ("quartal_bloom", (0, 2, 5, 1, 3, 6, 4, None), (0.75, 1.0)),
    ("silver_thread", (2, 4, 5, 4, None, 3, 5, 6, 5, None), (0.5, 0.75)),
    (
        "meteor_trail",
        (6, 5, 3, 1, 0, None),
        ((0.5, 0.5, 0.75, 1.0, 1.25, 1.0),),
    ),
    ("solstice_loop", (0, 1, 4, 3, 1, None), (0.5, 0.75, 1.0)),
)

# Contemplative & dark motifs store pentatonic slot indices (0..7), except [1, 2, 5] patterns
# ("suspended_dawn", "floating_ninth") which use direct scale degrees in non-Phrygian modes.
MOTIF_PATTERNS: tuple[
    tuple[str, tuple[int | None, ...], tuple[tuple[float, ...], ...], bool], ...
] = (
    (
        "call_and_response",
        (0, 1, 3, None, 4, 3, 1, None),
        (
            (1.5, 1.5, 2.5, 2.5, 1.5, 1.5, 2.5, 2.5),
            (2.0, 2.0, 3.0, 3.0, 2.0, 2.0, 3.0, 3.0),
        ),
        False,
    ),
    (
        "wide_fifths",
        (0, 3, 5, None, 4, 3, 0, None),
        (
            (1.5, 2.0, 2.5, 2.0, 1.5, 2.0, 2.5, 2.0),
            (2.0, 2.5, 3.0, 2.5, 2.0, 2.5, 3.0, 2.5),
        ),
        False,
    ),
    (
        "horizon_echo",
        (3, 5, None, 4, 3, 1, None, 0, None),
        ((1.5, 2.5, 2.0, 1.5, 1.5, 2.5, 2.0, 3.0, 3.5),),
        False,
    ),
    (
        "starlight_lantern",
        (5, 3, None, 1, 3, 0, None),
        ((2.0, 2.5, 2.5, 1.5, 2.0, 3.0, 2.5),),
        False,
    ),
    (
        "suspended_dawn",
        (0, 1, 4, None, 4, 1, 0, None),
        ((1.5, 1.5, 3.0, 2.0, 1.5, 1.5, 3.0, 2.0),),
        True,
    ),
    (
        "distant_beacon",
        (0, 3, None, 5, None, 3, None),
        ((2.0, 3.0, 4.0, 2.5, 3.5, 3.0, 4.0),),
        False,
    ),
    (
        "celestial_arch",
        (0, 2, 3, 5, 6, None, 5, 3, 1, None),
        ((1.5, 1.5, 2.0, 2.0, 3.0, 2.5, 1.5, 2.0, 3.0, 3.0),),
        False,
    ),
    (
        "drifting_chimes",
        (5, None, 6, 4, None, 3, 1, None, 0, None),
        ((2.5, 2.0, 1.5, 2.5, 3.0, 1.5, 2.5, 2.0, 3.5, 3.0),),
        False,
    ),
    (
        "cathedral_bell",
        (5, None, 4, None, 3, None, 0, None),
        (
            (3.0, 2.0, 3.0, 2.0, 3.0, 2.0, 4.0, 3.0),
            (2.5, 1.5, 2.5, 1.5, 2.5, 1.5, 3.5, 2.5),
        ),
        False,
    ),
    (
        "aurora_ribbon",
        (4, 3, None, 5, 3, None, 1, 0, None),
        ((1.5, 2.5, 2.0, 1.5, 2.5, 2.0, 1.5, 3.0, 3.5),),
        False,
    ),
    (
        "deep_sonar",
        (0, None, 3, None, 2, 0, None),
        ((2.5, 3.5, 2.5, 3.0, 1.5, 3.0, 4.0),),
        False,
    ),
    (
        "crystalline_drop",
        (7, 5, None, 6, 4, None, 5, 3, None),
        ((1.5, 2.5, 2.5, 1.5, 2.5, 2.5, 1.5, 3.0, 3.0),),
        False,
    ),
    (
        "floating_ninth",
        (0, 4, 7, None, 1, 4, None, 0, None),
        ((2.0, 2.0, 3.0, 2.5, 1.5, 2.5, 2.0, 3.0, 3.5),),
        True,
    ),
    (
        "tidal_sigh",
        (1, 3, 4, None, 3, 1, 0, None),
        ((2.0, 1.5, 3.0, 2.5, 1.5, 2.0, 3.5, 3.0),),
        False,
    ),
    (
        "midnight_constellation",
        (0, 5, None, 2, 6, None, 3, 1, None, 0, None),
        ((1.5, 2.5, 2.5, 1.5, 2.5, 2.5, 1.5, 2.0, 2.0, 3.0, 3.0),),
        False,
    ),
)

# Macro block pitch arcs: never stack negative semitone shift + -12 octave drop simultaneously
BLOCK_ARCS: dict[str, tuple[tuple[int, ...], tuple[int, ...]]] = {
    "drop_fourth": ((0, 0, -5, 0), (0, -12, 0, 0)),
    "fifth_descent": ((0, 0, -7, -5), (0, -12, 0, 0)),
    "octave_depth": ((0, 0, 0, 0), (0, -12, -12, 0)),
    "stepwise_drift": ((0, -2, -5, 0), (0, 0, 0, -12)),
    "subdominant_wave": ((0, -5, 0, -7), (0, 0, -12, 0)),
    "steady_horizon": ((0, 0, 0, 0), (0, 0, -12, 0)),
    # Dark / baritone-safe block arcs (motifOcts stay at 0 so low oct_shift=1 motifs never hit sub-bass)
    "obsidian_stillness": ((0, 0, 0, 0), (0, 0, 0, 0)),
    "dark_undertow": ((0, 0, -5, -2), (0, 0, 0, 0)),
    "creeping_halfstep": ((0, -1, -2, 0), (0, 0, 0, 0)),
    "phrygian_shadow": ((0, 1, 0, -2), (0, 0, 0, 0)),
}

# Macro arrangement energy arcs (~arc)
ARC_SHAPES: dict[str, tuple[tuple[float, float, float, float], float]] = {
    "bloom_valley": ((0.74, 1.00, 0.42, 0.84), 6.0),
    "tidal_swell": ((0.68, 0.96, 1.00, 0.44), 6.5),
    "cathedral_breath": ((0.78, 0.44, 0.88, 1.00), 7.0),
    "orbital_wave": ((0.76, 1.00, 0.60, 0.92), 5.0),
    "deep_emergence": ((0.52, 0.80, 1.00, 0.44), 8.0),
    "horizon_tide": ((0.70, 0.88, 0.44, 1.00), 6.5),
    "abyssal_tide": ((0.58, 0.84, 0.36, 0.94), 9.0),
    "shadow_drift": ((0.64, 0.38, 0.78, 0.96), 8.5),
}

MOOD_WEIGHTS: tuple[tuple[str, float], ...] = (
    ("drift", 0.18),
    ("cathedral", 0.17),
    ("orbital", 0.20),
    ("starlight", 0.16),
    ("monolith", 0.14),
    ("dark", 0.15),
)

MOOD_NAMES = tuple(m for m, _ in MOOD_WEIGHTS)

MOOD_DESCRIPTIONS: dict[str, str] = {
    "auto": "Pick a mood automatically from the seed",
    "drift": "Slow meditative cosmic drift (50-70 BPM, lush space, deep pads & sparse motifs)",
    "cathedral": "Celestial choir & organ/brass harmonies (56-76 BPM, wide resonant halls)",
    "orbital": "Rhythmic cosmic sequencer flow (66-94 BPM, crisp space, arps & flowing chords)",
    "starlight": "Weightless crystalline sparkle (60-84 BPM, bright modal tilt, high shimmer & chimes)",
    "monolith": "Monumental dark-cinematic space drone (44-62 BPM, low harmonies & slow swells)",
    "dark": "Brooding subterranean dark ambient (38-58 BPM, sub-bass gravity, damped caverns & Phrygian shadows)",
}

CHORD_VOICES = ("swell", "keys", "brass", "organ", "glass")
ALL_MOTIF_VOICES = ("bell", "pluck", "marimba", "keys", "flute", "swell", "glass", "brass", "organ")
ARP_MOTIF_VOICES = ("bell", "pluck", "marimba", "keys")
SLOW_MOTIF_VOICES = ("bell", "pluck", "marimba", "keys", "flute", "swell", "glass")
DARK_MOTIF_VOICES = ("bell", "marimba", "keys", "swell", "glass", "brass", "organ")


def fmt(val: float, digits: int = 2) -> str:
    return f"{val:.{digits}f}"


def midi_to_hz(midi_note: int) -> float:
    return 440.0 * (2.0 ** ((midi_note - 69) / 12.0))


def scale_note(
    root_midi: int, scale: list[int], degree: int, octave_shift: int = 0
) -> int:
    oct_off, idx = divmod(degree, len(scale))
    return root_midi + (oct_off + octave_shift) * 12 + scale[idx]


def pick_mood(rng: random.Random, requested: str | None = None) -> str:
    if requested and requested != "auto":
        if requested not in MOOD_NAMES:
            raise ValueError(
                f"Unknown mood '{requested}'. Choose from: {', '.join(('auto',) + MOOD_NAMES)}"
            )
        return requested
    roll = rng.random()
    acc = 0.0
    for name, weight in MOOD_WEIGHTS:
        acc += weight
        if roll < acc:
            return name
    return MOOD_NAMES[-1]


def pick_scale(rng: random.Random, mood: str) -> str:
    roll = rng.random()
    if mood == "dark":
        return "phrygian" if roll < 0.55 else "natural_minor"
    if mood == "monolith":
        if roll < 0.30:
            return "phrygian"
        if roll < 0.75:
            return "natural_minor"
        return "dorian"
    if mood in ("drift", "orbital"):
        if roll < 0.14:
            return "phrygian"
        if roll < 0.42:
            return "natural_minor"
        if roll < 0.70:
            return "dorian"
        return rng.choice(MAJOR_SCALES)
    if mood == "cathedral":
        if roll < 0.10:
            return "phrygian"
        if roll < 0.35:
            return "natural_minor"
        if roll < 0.60:
            return "dorian"
        return rng.choice(MAJOR_SCALES)
    # starlight
    if roll < 0.22:
        return "dorian"
    if roll < 0.35:
        return "natural_minor"
    return rng.choice(MAJOR_SCALES)


def pick_balanced_layers(
    rng: random.Random, mood: str, scale_name: str
) -> tuple[list[str], list[str]]:
    """Select 2-4 active layers (max 1 per band) plus 1 unused companion band layer."""
    no_shimmer = mood == "dark" or scale_name == "phrygian"

    if mood == "dark":
        low = rng.choice(("abyss", "abyss", "void", "void", "pulse"))
        p_mid, p_air, p_high = 0.85, 0.82, 0.28
        mid_pool = ("nebula", "choir")
        air_pool = ("solarWind", "solarWind", "comet")
        high_pool: tuple[str, ...] = ("pulsar", "pulsar", "ice")
    elif mood == "monolith":
        low = rng.choice(("abyss", "void", "void"))
        p_mid, p_air, p_high = 0.88, 0.78, 0.42
        mid_pool = MID_BAND
        air_pool = AIR_BAND
        high_pool = ("pulsar", "ice") if no_shimmer else ("pulsar", "shimmer", "ice")
    elif mood == "orbital":
        low = rng.choice(("pulse", "pulse", "void", "abyss"))
        p_mid, p_air, p_high = 0.72, 0.55, 0.60
        mid_pool = ("nebula", "nebula", "choir")
        air_pool = AIR_BAND
        high_pool = ("pulsar", "ice") if no_shimmer else HIGH_BAND
    elif mood == "cathedral":
        low = rng.choice(("void", "void", "abyss"))
        p_mid, p_air, p_high = 1.0, 0.48, 0.76
        mid_pool = ("choir", "choir", "nebula")
        air_pool = AIR_BAND
        high_pool = ("ice", "pulsar") if no_shimmer else ("shimmer", "shimmer", "ice")
    elif mood == "starlight":
        low = rng.choice(("void", "pulse"))
        p_mid, p_air, p_high = 0.68, 0.82, 1.0
        mid_pool = ("nebula", "nebula", "choir")
        air_pool = AIR_BAND
        high_pool = ("ice", "pulsar") if no_shimmer else ("ice", "shimmer", "pulsar")
    else:  # drift
        low = rng.choice(("void", "pulse", "abyss"))
        p_mid, p_air, p_high = 0.82, 0.70, 0.64
        mid_pool = MID_BAND
        air_pool = AIR_BAND
        high_pool = ("pulsar", "ice") if no_shimmer else HIGH_BAND

    chosen: list[str] = [low]
    unused_candidates: list[str] = []

    if rng.random() < p_mid:
        chosen.append(rng.choice(mid_pool))
    else:
        unused_candidates.append(rng.choice(mid_pool))

    if rng.random() < p_air:
        chosen.append(rng.choice(air_pool))
    else:
        unused_candidates.append(rng.choice(air_pool))

    if rng.random() < p_high:
        chosen.append(rng.choice(high_pool))
    else:
        unused_candidates.append(rng.choice(high_pool))

    if len(chosen) < 2 and unused_candidates:
        pick = unused_candidates.pop(0)
        chosen.append(pick)

    return chosen, unused_candidates[:1]


def valid_chord_voicings(
    tonal_root_midi: int,
    scale: list[int],
    degree: int,
    min_semi: int,
    register: str = "mid_open",
) -> list[tuple[int, int, int]]:
    """Return consonant 3-note open/triad voicings for the requested register profile."""
    if register == "low_warm":
        lo_bound = max(42, tonal_root_midi + 7, 40 - min_semi)
        hi_bound = min(67, tonal_root_midi + 26)
        templates: tuple[tuple[int, int, int], ...] = VOICING_TEMPLATES + ((0, 4, 7),)
    elif register == "high_airy":
        lo_bound = max(55, tonal_root_midi + 19, 50 - min_semi)
        hi_bound = min(81, tonal_root_midi + 39)
        templates = VOICING_TEMPLATES
    else:  # mid_open
        lo_bound = max(48, tonal_root_midi + 12, 45 - min_semi)
        hi_bound = min(76, tonal_root_midi + 35)
        templates = VOICING_TEMPLATES

    candidates: set[tuple[int, int, int]] = set()

    for tpl in templates:
        for oct_s in (0, 1, 2, 3):
            notes = tuple(
                sorted(
                    scale_note(tonal_root_midi, scale, degree + step, octave_shift=oct_s)
                    for step in tpl
                )
            )
            if len(set(notes)) != 3:
                continue
            n0, n1, n2 = notes
            if n0 < lo_bound or n2 > hi_bound:
                continue
            # Only use (0, 4, 7) open 1-5-8 for low_warm below C3
            if tpl == (0, 4, 7) and not (register == "low_warm" and n0 < 48):
                continue
            # Accept add9 only when 9th is a major 9th (14 semitones)
            if tpl == (0, 4, 8) and (n2 - n0) != 14:
                continue
            ivs = (n1 - n0, n2 - n1, n2 - n0)
            if any(iv < 3 or iv in (6, 11, 13) for iv in ivs):
                continue
            # Low-interval limit: avoid muddy close 3rds below C3 (MIDI 48)
            if n0 < 48 and (n1 - n0) < 7:
                continue
            candidates.add((n0, n1, n2))

    if not candidates:
        for tpl in ((0, 4, 9), (0, 4, 7), (0, 2, 4)):
            for oct_s in (1, 2):
                notes = tuple(
                    sorted(
                        scale_note(tonal_root_midi, scale, degree + step, octave_shift=oct_s)
                        for step in tpl
                    )
                )
                n0, n1, n2 = notes
                ivs = (n1 - n0, n2 - n1, n2 - n0)
                if len(set(notes)) == 3 and not any(iv < 3 or iv in (6, 11, 13) for iv in ivs):
                    if n0 >= 48 or (n1 - n0) >= 7:
                        candidates.add(notes)
                        break
            if candidates:
                break

    return sorted(candidates)


def choose_chord_durs(
    rng: random.Random, n_chords: int, cadence_style: str, bpm: int
) -> tuple[float, ...]:
    """Select BPM-safe chord durations matching progression length (2, 3, or 4 chords)."""
    if cadence_style == "short_flow":
        if n_chords == 2:
            pool: tuple[tuple[float, ...], ...] = (
                ((2.0, 2.0), (3.0, 3.0), (4.0, 4.0))
                if bpm <= 76
                else ((3.0, 3.0), (4.0, 4.0))
            )
        elif n_chords == 3:
            pool = (
                ((2.0, 2.0, 4.0), (3.0, 3.0, 3.0), (4.0, 4.0, 4.0))
                if bpm <= 76
                else ((3.0, 3.0, 6.0), (4.0, 4.0, 4.0))
            )
        else:
            pool = (
                ((2.0, 2.0, 2.0, 2.0), (3.0, 3.0, 3.0, 3.0), (4.0, 4.0, 4.0, 4.0), (2.0, 2.0, 4.0, 4.0))
                if bpm <= 76
                else ((3.0, 3.0, 3.0, 3.0), (4.0, 4.0, 4.0, 4.0), (3.0, 3.0, 4.0, 4.0))
            )
    elif cadence_style == "slow_bloom":
        if n_chords == 2:
            pool = ((8.0, 8.0), (12.0, 12.0), (16.0, 16.0))
        elif n_chords == 3:
            pool = ((8.0, 8.0, 8.0), (8.0, 8.0, 12.0), (12.0, 12.0, 12.0))
        else:
            pool = ((8.0, 8.0, 8.0, 8.0), (8.0, 8.0, 12.0, 12.0), (12.0, 12.0, 12.0, 12.0))
    else:  # medium_drift
        if n_chords == 2:
            pool = ((4.0, 4.0), (6.0, 6.0), (8.0, 8.0))
        elif n_chords == 3:
            pool = ((4.0, 4.0, 8.0), (6.0, 6.0, 6.0), (6.0, 6.0, 8.0))
        else:
            pool = ((4.0, 4.0, 8.0, 8.0), (6.0, 6.0, 6.0, 6.0), (6.0, 6.0, 8.0, 8.0), (8.0, 8.0, 8.0, 8.0))
    return rng.choice(pool)


def build_chords(
    rng: random.Random,
    tonal_root_midi: int,
    scale_name: str,
    scale: list[int],
    bpm: int,
    min_semi: int,
    register: str,
    cadence_style: str,
    chord_voice: str,
    prog_index: int | None = None,
) -> tuple[str, str, str, int, float, float]:
    progs = PROGRESSIONS_BY_SCALE[scale_name]
    if prog_index is None:
        prog_name, degrees = rng.choice(progs)
    else:
        prog_name, degrees = progs[prog_index % len(progs)]
    dur_pat = choose_chord_durs(rng, len(degrees), cadence_style, bpm)

    if register == "low_warm":
        target_center = tonal_root_midi + 16
        spread_bonus = 0.24
    elif register == "high_airy":
        target_center = tonal_root_midi + 29
        spread_bonus = 0.26
    else:
        target_center = tonal_root_midi + 23
        spread_bonus = 0.32 if rng.random() < 0.65 else 0.08

    voiced_chords: list[tuple[int, int, int]] = []
    for deg in degrees:
        cands = valid_chord_voicings(tonal_root_midi, scale, deg, min_semi, register)
        if not voiced_chords:
            scored = sorted(
                cands,
                key=lambda ch: (
                    abs((sum(ch) / 3.0) - target_center)
                    - (spread_bonus * (ch[2] - ch[0]))
                    + rng.uniform(-2.0, 2.0)
                ),
            )
            pick = scored[0]
        else:
            prev = voiced_chords[-1]
            scored = sorted(
                cands,
                key=lambda ch: (
                    sum(abs(a - b) for a, b in zip(prev, ch))
                    - (spread_bonus * (ch[2] - ch[0]))
                    + rng.uniform(-1.8, 1.8)
                ),
            )
            pick = scored[0]
        voiced_chords.append(pick)

    progression_str = (
        "["
        + ", ".join("[" + ", ".join(str(n) for n in ch) + "]" for ch in voiced_chords)
        + "]"
    )
    durs_str = "[" + ", ".join(fmt(d, 1) for d in dur_pat) + "]"
    cycle_beats = int(round(sum(dur_pat)))

    # Scale attack and release to both chord_voice and min_chord_sec so
    # attack + hold + release < 1.65 * min_chord_sec (zero 3-chord overlap).
    min_chord_sec = min(dur_pat) * (60.0 / bpm)
    hold_frac = 0.36 if chord_voice == "keys" else 0.45
    hold_sec = min_chord_sec * hold_frac
    tail_budget = max(0.55, (1.60 * min_chord_sec) - hold_sec)

    if chord_voice == "keys":
        c_attack = rng.uniform(0.015, 0.045)
        c_release = min(3.2, max(0.55, tail_budget - c_attack))
    elif chord_voice == "organ":
        c_attack = min(0.55, max(0.08, tail_budget * rng.uniform(0.14, 0.24)))
        c_release = min(3.4, max(0.50, tail_budget - c_attack))
    else:  # swell, brass, glass
        c_attack = min(2.8, max(0.18, tail_budget * rng.uniform(0.32, 0.40)))
        c_release = min(4.8, max(0.50, tail_budget - c_attack))

    while (c_attack + hold_sec + c_release) >= (1.58 * min_chord_sec):
        c_release = max(0.50, c_release - 0.1)
        if (c_attack + hold_sec + c_release) >= (1.58 * min_chord_sec) and c_attack > 0.02:
            c_attack = max(0.02, c_attack - 0.08)
        else:
            break

    return prog_name, progression_str, durs_str, cycle_beats, c_attack, c_release


def build_motif(
    rng: random.Random,
    tonal_root_midi: int,
    scale_name: str,
    scale: list[int],
    bpm: int,
    style_pref: str,
    chord_voice: str,
    mood_name: str,
    min_motif_oct: int,
    pat_index: int | None = None,
    voice_override: str | None = None,
) -> tuple[str, str, str, str, float, str, int]:
    penta = PENTATONIC_MAJOR if scale_name in MAJOR_SCALES else PENTATONIC_MINOR
    is_dark = mood_name in ("dark", "monolith")

    if style_pref == "arp":
        if pat_index is None:
            pat_name, slots, dur_opts = rng.choice(ARP_PATTERNS)
        else:
            pat_name, slots, dur_opts = ARP_PATTERNS[pat_index % len(ARP_PATTERNS)]
        choice = rng.choice(dur_opts)
        if isinstance(choice, tuple):
            durs_list = list(choice)
            if (min(durs_list) * 60.0 / bpm) < 0.34:
                durs_list = [round(d * 1.5, 2) for d in durs_list]
        else:
            safe_durs = tuple(
                d for d in dur_opts if isinstance(d, (int, float)) and (d * 60.0 / bpm) >= 0.34
            )
            if not safe_durs:
                safe_durs = (0.75,) if (0.75 * 60.0 / bpm) >= 0.34 else (1.0,)
            step_dur = rng.choice(safe_durs)
            durs_list = [step_dur] * len(slots)
        direct_degrees = False
        style = "arp"
        oct_shift = 2
        voice_pool = tuple(v for v in ARP_MOTIF_VOICES if v != chord_voice) or ARP_MOTIF_VOICES
    else:
        # In phrygian, direct_degrees (0, 1, 4) would form a tritone (b2 vs 5th), so filter them out
        avail_motifs = (
            tuple(p for p in MOTIF_PATTERNS if not p[3])
            if scale_name == "phrygian"
            else MOTIF_PATTERNS
        )
        if pat_index is None:
            pat_name, slots, dur_seq_opts, direct_degrees = rng.choice(avail_motifs)
        else:
            pat_name, slots, dur_seq_opts, direct_degrees = avail_motifs[
                pat_index % len(avail_motifs)
            ]
        durs_list = list(rng.choice(dur_seq_opts))
        style = "motif"

        # Allow dark baritone/cello motif octave (oct_shift=1) when block motifOcts stay at 0
        baritone_prob = 0.68 if mood_name == "dark" else (0.45 if mood_name == "monolith" else 0.0)
        if min_motif_oct == 0 and baritone_prob > 0.0 and rng.random() < baritone_prob:
            oct_shift = 1
        else:
            oct_shift = 2

        base_pool = DARK_MOTIF_VOICES if is_dark else SLOW_MOTIF_VOICES
        # Keep flute out of baritone oct_shift=1 so notes never touch space_flute's 110 Hz floor
        voice_pool = tuple(
            v for v in base_pool if v != chord_voice and not (oct_shift == 1 and v == "flute")
        ) or ("bell", "marimba", "keys")

    voice = rng.choice(voice_pool)
    if voice_override is not None:
        voice = voice_override.lstrip("\\")
        if voice == "flute" and oct_shift == 1:
            oct_shift = 2

    notes: list[str] = []
    for slot in slots:
        if slot is None:
            notes.append("Rest()")
        else:
            deg = slot if direct_degrees else penta[slot]
            note = scale_note(tonal_root_midi, scale, deg, octave_shift=oct_shift)
            notes.append(str(note))

    durs_fmt = [fmt(d, 2) if (d * 100) % 10 != 0 else fmt(d, 1) for d in durs_list]

    avg_step_sec = (sum(durs_list) / len(durs_list)) * (60.0 / bpm)
    if style == "arp":
        if voice in ("pluck", "marimba"):
            release = max(1.0, min(2.3, avg_step_sec * 3.0))
        else:
            release = max(1.3, min(2.8, avg_step_sec * 3.4))
    else:
        if voice in ("pluck", "marimba"):
            release = max(1.8, min(3.8, avg_step_sec * 1.8))
        else:
            release = max(2.6, min(5.6, avg_step_sec * 2.1))

    return (
        pat_name,
        "[" + ", ".join(notes) + "]",
        "[" + ", ".join(durs_fmt) + "]",
        "\\" + voice,
        release,
        style,
        oct_shift,
    )


def format_layer_line(
    rng: random.Random,
    layer: str,
    root: float,
    level_scale: float,
    include_chords: bool,
    min_semi: int,
    chord_register: str,
    mood_name: str,
) -> str:
    """Format one layer call using exact harmonic ratios of root (never microtonally clamped)."""
    min_shift_ratio = 2.0 ** (min_semi / 12.0)
    is_dark = mood_name in ("dark", "monolith")
    low_scale = max(0.84, level_scale) * (
        0.90 if (include_chords and chord_register == "low_warm") else 1.0
    )
    mid_scale = max(0.78, level_scale) * (0.84 if include_chords else 1.0)
    upper_scale = max(0.78, level_scale)

    if layer == "void":
        sub_prob = 0.72 if mood_name == "dark" else (0.50 if mood_name == "monolith" else 0.35)
        sub_floor = 32.0 if is_dark else 35.0
        if root >= 72.0 and (root * 0.5 * min_shift_ratio) >= sub_floor and rng.random() < sub_prob:
            freq = root * 0.5
        else:
            freq = root
        warmth = rng.uniform(0.08, 0.34) if is_dark else rng.uniform(0.24, 0.58)
        level = rng.uniform(0.18, 0.28) * low_scale
        return f"~void.value(freq: {fmt(freq)}, warmth: {fmt(warmth)}, level: {fmt(level)});"

    if layer == "abyss":
        if is_dark and root >= 76.0 and (root * 0.5 * min_shift_ratio) >= 33.0 and rng.random() < 0.45:
            freq = root * 0.5
        else:
            freq = root
        metal = rng.uniform(0.42, 0.86) if is_dark else rng.uniform(0.20, 0.56)
        depth = rng.uniform(0.52, 0.92) if is_dark else rng.uniform(0.28, 0.68)
        level = rng.uniform(0.18, 0.28) * low_scale
        return (
            f"~abyss.value(freq: {fmt(freq)}, metal: {fmt(metal)}, "
            f"depth: {fmt(depth)}, level: {fmt(level)});"
        )

    if layer == "pulse":
        freq = root
        rate = rng.uniform(0.03, 0.10) if is_dark else rng.uniform(0.05, 0.15)
        depth = rng.uniform(0.32, 0.66) if is_dark else rng.uniform(0.26, 0.56)
        level = rng.uniform(0.17, 0.26) * low_scale
        return (
            f"~pulse.value(freq: {fmt(freq)}, rate: {fmt(rate)}, "
            f"depth: {fmt(depth)}, level: {fmt(level)});"
        )

    if layer == "nebula":
        if is_dark and root >= 68.0 and (root * min_shift_ratio) >= 48.0 and rng.random() < 0.55:
            freq = root
        else:
            freq = root * 2.0
        drift = rng.uniform(0.26, 0.68) if is_dark else rng.uniform(0.24, 0.62)
        brightness = rng.uniform(0.08, 0.32) if is_dark else rng.uniform(0.30, 0.68)
        level = rng.uniform(0.16, 0.25) * mid_scale
        return (
            f"~nebula.value(freq: {fmt(freq)}, drift: {fmt(drift)}, "
            f"brightness: {fmt(brightness)}, level: {fmt(level)});"
        )

    if layer == "choir":
        if is_dark and root >= 82.0 and (root * min_shift_ratio) >= 58.0 and rng.random() < 0.50:
            freq = root
        elif (root * 2.0 * min_shift_ratio) < 58.0:
            freq = root * 4.0
        else:
            freq = root * 2.0
        vowel = rng.uniform(0.06, 0.34) if is_dark else rng.uniform(0.26, 0.80)
        drift = rng.uniform(0.24, 0.62) if is_dark else rng.uniform(0.22, 0.58)
        level = rng.uniform(0.16, 0.25) * mid_scale
        return (
            f"~choir.value(freq: {fmt(freq)}, vowel: {fmt(vowel)}, "
            f"drift: {fmt(drift)}, level: {fmt(level)});"
        )

    if layer == "solarWind":
        tone = rng.uniform(0.08, 0.32) if is_dark else rng.uniform(0.32, 0.78)
        gust = rng.uniform(0.14, 0.48) if is_dark else rng.uniform(0.18, 0.54)
        level = rng.uniform(0.10, 0.17) * upper_scale
        return f"~solarWind.value(tone: {fmt(tone)}, gust: {fmt(gust)}, level: {fmt(level)});"

    if layer == "comet":
        if is_dark and (root * 2.0 * min_shift_ratio) >= 58.0:
            mults: tuple[float, ...] = (2.0,)
        else:
            mults = (2.0, 4.0) if (root * 2.0 * min_shift_ratio) >= 60.0 else (4.0,)
        freq = root * rng.choice(mults)
        speed = rng.uniform(0.04, 0.18) if is_dark else rng.uniform(0.06, 0.30)
        tail = rng.uniform(0.55, 0.92) if is_dark else rng.uniform(0.42, 0.86)
        level = rng.uniform(0.10, 0.17) * upper_scale
        return (
            f"~comet.value(freq: {fmt(freq)}, speed: {fmt(speed)}, "
            f"tail: {fmt(tail)}, level: {fmt(level)});"
        )

    if layer == "shimmer":
        mults = (4.0, 8.0) if root <= 83.0 else (4.0,)
        freq = root * rng.choice(mults)
        density = rng.uniform(0.26, 0.64)
        level = rng.uniform(0.11, 0.18) * upper_scale
        return f"~shimmer.value(freq: {fmt(freq)}, density: {fmt(density)}, level: {fmt(level)});"

    if layer == "ice":
        if is_dark and (root * 4.0 * min_shift_ratio) >= 115.0:
            mults = (4.0,)
        elif (root * 4.0 * min_shift_ratio) < 115.0:
            mults = (8.0,)
        else:
            mults = (4.0, 8.0) if root <= 88.0 else (4.0,)
        freq = root * rng.choice(mults)
        frost = rng.uniform(0.08, 0.28) if is_dark else rng.uniform(0.22, 0.60)
        drift = rng.uniform(0.20, 0.56)
        level = rng.uniform(0.10, 0.17) * upper_scale
        return (
            f"~ice.value(freq: {fmt(freq)}, frost: {fmt(frost)}, "
            f"drift: {fmt(drift)}, level: {fmt(level)});"
        )

    # pulsar
    if is_dark and (root * 4.0 * min_shift_ratio) >= 115.0:
        mults = (4.0,)
    elif (root * 4.0 * min_shift_ratio) < 115.0:
        mults = (8.0,)
    else:
        mults = (4.0, 8.0) if root <= 92.0 else (4.0,)
    freq = root * rng.choice(mults)
    rate = rng.uniform(0.07, 0.26) if is_dark else rng.uniform(0.16, 0.58)
    decay = rng.uniform(0.55, 0.92) if is_dark else rng.uniform(0.34, 0.82)
    level = rng.uniform(0.11, 0.18) * upper_scale
    return (
        f"~pulsar.value(freq: {fmt(freq)}, rate: {fmt(rate)}, "
        f"decay: {fmt(decay)}, level: {fmt(level)});"
    )


def generate_patch(
    seed: str,
    mood: str | None = None,
    chord_variant: int = 0,
    motif_variant: int = 0,
) -> str:
    rng = random.Random(str(seed))

    mood_name = pick_mood(rng, mood)
    scale_name = pick_scale(rng, mood_name)
    scale = SCALES[scale_name]
    is_dark = mood_name in ("dark", "monolith")

    # Couple BPM, root register, reverb, movement density, voices & arcs to mood archetype
    if mood_name == "dark":
        root_midi = rng.randint(31, 41)  # G1=49.0 Hz .. F2=87.3 Hz
        bpm = rng.randint(38, 58)
        size = rng.uniform(0.88, 0.97)
        damp = rng.uniform(0.46, 0.74)
        mix = rng.uniform(0.68, 0.84)
        width = rng.uniform(0.88, 1.16)
        roll = rng.random()
        # 36% pure subterranean dronescape, 32% slow dark chords, 16% lonely motif, 16% both
        include_chords = 0.36 <= roll < 0.84
        include_motif = roll >= 0.68
        style_pref = "motif"
        arc_pool: tuple[str, ...] = (
            ("obsidian_stillness", "dark_undertow", "creeping_halfstep", "phrygian_shadow")
            if scale_name == "phrygian"
            else ("obsidian_stillness", "dark_undertow", "creeping_halfstep")
        )
        energy_pool = ("abyssal_tide", "shadow_drift", "deep_emergence")
        follow_bass_prob = 0.65
        chord_voice_pool: tuple[str, ...] = ("brass", "swell", "organ")
        chord_reg_pool: tuple[str, ...] = ("low_warm", "low_warm", "mid_open")
        cadence_pool: tuple[str, ...] = ("slow_bloom", "slow_bloom", "medium_drift")
    elif mood_name == "monolith":
        root_midi = rng.randint(32, 43)  # G#1=51.9 Hz .. G2=98.0 Hz
        bpm = rng.randint(44, 62)
        size = rng.uniform(0.88, 0.96)
        damp = rng.uniform(0.34, 0.62)
        mix = rng.uniform(0.68, 0.82)
        width = rng.uniform(0.94, 1.22)
        roll = rng.random()
        # 34% pure monumental drone, 36% slow chords, 16% sparse motif, 14% both
        include_chords = 0.34 <= roll < 0.84
        include_motif = roll >= 0.70
        style_pref = "motif"
        arc_pool = ("obsidian_stillness", "dark_undertow", "steady_horizon", "drop_fourth")
        energy_pool = ("abyssal_tide", "deep_emergence", "tidal_swell")
        follow_bass_prob = 0.64
        chord_voice_pool = ("brass", "swell", "organ", "keys")
        chord_reg_pool = ("low_warm", "low_warm", "mid_open")
        cadence_pool = ("slow_bloom", "medium_drift")
    elif mood_name == "orbital":
        root_midi = rng.randint(36, 45)
        bpm = rng.randint(66, 94)
        size = rng.uniform(0.76, 0.87)
        damp = rng.uniform(0.26, 0.46)
        mix = rng.uniform(0.50, 0.65)
        width = rng.uniform(0.94, 1.18)
        roll = rng.random()
        include_chords = roll < 0.72
        include_motif = True
        style_pref = "arp"
        arc_pool = ("drop_fourth", "fifth_descent", "subdominant_wave", "octave_depth")
        energy_pool = ("orbital_wave", "bloom_valley", "horizon_tide")
        follow_bass_prob = 0.85
        chord_voice_pool = ("keys", "brass", "swell", "organ", "glass")
        chord_reg_pool = ("mid_open", "mid_open", "low_warm", "high_airy")
        cadence_pool = ("short_flow", "short_flow", "medium_drift")
    elif mood_name == "cathedral":
        root_midi = rng.randint(36, 45)
        bpm = rng.randint(56, 76)
        size = rng.uniform(0.85, 0.94)
        damp = rng.uniform(0.18, 0.36)
        mix = rng.uniform(0.64, 0.76)
        width = rng.uniform(1.00, 1.26)
        roll = rng.random()
        include_chords = roll < 0.92
        include_motif = roll < 0.66 or roll >= 0.92
        style_pref = "motif"
        arc_pool = ("drop_fourth", "fifth_descent", "subdominant_wave", "stepwise_drift")
        energy_pool = ("cathedral_breath", "bloom_valley", "tidal_swell")
        follow_bass_prob = 0.88
        chord_voice_pool = ("organ", "brass", "swell", "glass", "keys")
        chord_reg_pool = ("mid_open", "low_warm", "high_airy")
        cadence_pool = ("medium_drift", "slow_bloom", "short_flow")
    elif mood_name == "starlight":
        root_midi = rng.randint(36, 45)
        bpm = rng.randint(60, 84)
        size = rng.uniform(0.84, 0.93)
        damp = rng.uniform(0.16, 0.30)
        mix = rng.uniform(0.62, 0.75)
        width = rng.uniform(1.02, 1.28)
        roll = rng.random()
        include_chords = roll < 0.82
        include_motif = roll < 0.64 or roll >= 0.82
        style_pref = "arp" if rng.random() < 0.32 else "motif"
        arc_pool = ("octave_depth", "drop_fourth", "steady_horizon", "stepwise_drift")
        energy_pool = ("bloom_valley", "horizon_tide", "tidal_swell")
        follow_bass_prob = 0.82
        chord_voice_pool = ("glass", "keys", "swell", "organ", "brass")
        chord_reg_pool = ("high_airy", "high_airy", "mid_open")
        cadence_pool = ("short_flow", "medium_drift", "slow_bloom")
    else:  # drift
        root_midi = rng.randint(35, 45)
        bpm = rng.randint(50, 70)
        size = rng.uniform(0.86, 0.94)
        damp = rng.uniform(0.20, 0.44)
        mix = rng.uniform(0.66, 0.78)
        width = rng.uniform(0.98, 1.24)
        roll = rng.random()
        # 12% pure drone, 28% chords only, 14% motif only, 46% chords + motif
        include_chords = 0.12 <= roll < 0.86
        include_motif = roll >= 0.40
        style_pref = "motif"
        arc_pool = ("steady_horizon", "octave_depth", "drop_fourth", "stepwise_drift")
        energy_pool = ("tidal_swell", "deep_emergence", "horizon_tide")
        follow_bass_prob = 0.78
        chord_voice_pool = CHORD_VOICES
        chord_reg_pool = ("low_warm", "mid_open", "high_airy")
        cadence_pool = ("short_flow", "medium_drift", "slow_bloom")

    root = midi_to_hz(root_midi)
    root_name = NOTE_NAMES[root_midi % 12]
    # Keep chord/motif register anchors in playable octave 2+ even when sub-bass root_midi is G1..A#1
    tonal_root_midi = root_midi + 12 if root_midi < 35 else root_midi

    chord_voice = rng.choice(chord_voice_pool)
    chord_register = rng.choice(chord_reg_pool)
    cadence_style = rng.choice(cadence_pool)

    arc_name = rng.choice(arc_pool)
    semis, motif_octs = BLOCK_ARCS[arc_name]
    min_semi = min(semis)
    min_motif_oct = min(motif_octs)

    energy_name = rng.choice(energy_pool)
    energy_vals, arc_glide = ARC_SHAPES[energy_name]
    energy_str = "[" + ", ".join(fmt(e) for e in energy_vals) + "]"

    # Always shift drone layers when blocks transpose semitones so drones & chords never clash across keys
    shift_layers = "true" if any(s != 0 for s in semis) else "false"

    chosen, companion_layers = pick_balanced_layers(rng, mood_name, scale_name)

    active_weight = len(chosen) + (0.80 if include_chords else 0.0) + (0.40 if include_motif else 0.0)
    level_scale = min(1.0, 3.8 / max(2.0, active_weight))

    layer_lines = [
        format_layer_line(
            rng, layer, root, level_scale, include_chords, min_semi, chord_register, mood_name
        )
        for layer in chosen
    ]
    for comp in companion_layers:
        layer_lines.append(
            "// "
            + format_layer_line(
                rng, comp, root, level_scale, include_chords, min_semi, chord_register, mood_name
            )
        )

    prog_name, prog_str, cdurs_str, chord_cycle_beats, c_attack, c_release = build_chords(
        rng, tonal_root_midi, scale_name, scale, bpm, min_semi, chord_register, cadence_style, chord_voice
    )
    c_level = rng.uniform(0.065, 0.092) * max(0.86, level_scale)
    c_tone = rng.uniform(0.16, 0.42) if is_dark else rng.uniform(0.36, 0.66)
    follow_bass = "true" if rng.random() < follow_bass_prob else "false"
    chords_block = [
        "~chords.value(",
        f"    progression: {prog_str},",
        f"    durs: {cdurs_str},",
        (
            f"    level: {fmt(c_level)}, tone: {fmt(c_tone)}, "
            f"attack: {fmt(c_attack, 2 if c_attack < 0.1 else 1)}, "
            f"release: {fmt(c_release, 1)}, followBass: {follow_bass}, voice: \\{chord_voice}"
        ),
        ");",
    ]

    pat_name, notes_str, mdurs_str, motif_voice, m_release, m_style, motif_oct_shift = build_motif(
        rng,
        tonal_root_midi,
        scale_name,
        scale,
        bpm,
        style_pref,
        chord_voice,
        mood_name,
        min_motif_oct,
    )
    m_tone = rng.uniform(0.14, 0.40) if is_dark else rng.uniform(0.34, 0.68)
    raw_v = motif_voice.lstrip("\\")
    if raw_v in ("swell", "glass", "brass", "organ"):
        m_level = rng.uniform(0.085, 0.120)
    elif raw_v in ("pluck", "keys"):
        m_level = rng.uniform(0.095, 0.135) if m_style == "arp" else rng.uniform(0.105, 0.145)
    else:  # bell, marimba, flute
        m_level = rng.uniform(0.105, 0.145) if m_style == "arp" else rng.uniform(0.120, 0.165)
    m_level *= max(0.88, level_scale)
    m_pan = rng.uniform(0.38, 0.74)
    follow_chords = "true" if rng.random() < 0.85 else "false"
    motif_block = [
        "~motif.value(",
        f"    notes: {notes_str},",
        f"    durs: {mdurs_str},",
        (
            f"    voice: {motif_voice}, release: {fmt(m_release, 1)}, level: {fmt(m_level)}, "
            f"tone: {fmt(m_tone)}, panSpread: {fmt(m_pan)}, followChords: {follow_chords}"
        ),
        ");",
    ]

    # Independent deterministic cycling of chords ([c]) and motif/arp ([a])
    # without altering the seed's key, tempo, mood, reverb, blocks, arc, or texture layers.
    base_prog_names = [p[0] for p in PROGRESSIONS_BY_SCALE[scale_name]]
    base_prog_idx = base_prog_names.index(prog_name)
    avail_motif_names = [
        p[0] for p in (tuple(p for p in MOTIF_PATTERNS if not p[3]) if scale_name == "phrygian" else MOTIF_PATTERNS)
    ]
    arp_names_list = [p[0] for p in ARP_PATTERNS]
    base_pat_idx = (
        arp_names_list.index(pat_name)
        if pat_name in arp_names_list
        else avail_motif_names.index(pat_name)
    )

    if chord_variant > 0:
        c_rng = random.Random(f"{seed}:chords:{chord_variant}")
        include_chords = True
        cur_m_voice = motif_voice.lstrip("\\")
        c_voice_pool = tuple(
            v for v in chord_voice_pool if not (include_motif and v == cur_m_voice)
        ) or chord_voice_pool
        chord_voice = c_rng.choice(c_voice_pool)
        chord_register = c_rng.choice(chord_reg_pool)
        cadence_style = c_rng.choice(cadence_pool)
        prog_idx = (base_prog_idx + chord_variant) % len(base_prog_names)
        prog_name, prog_str, cdurs_str, chord_cycle_beats, c_attack, c_release = build_chords(
            c_rng,
            tonal_root_midi,
            scale_name,
            scale,
            bpm,
            min_semi,
            chord_register,
            cadence_style,
            chord_voice,
            prog_index=prog_idx,
        )
        c_level = c_rng.uniform(0.065, 0.092) * max(0.86, level_scale)
        c_tone = c_rng.uniform(0.16, 0.42) if is_dark else c_rng.uniform(0.36, 0.66)
        follow_bass = "true" if c_rng.random() < follow_bass_prob else "false"
        chords_block = [
            "~chords.value(",
            f"    progression: {prog_str},",
            f"    durs: {cdurs_str},",
            (
                f"    level: {fmt(c_level)}, tone: {fmt(c_tone)}, "
                f"attack: {fmt(c_attack, 2 if c_attack < 0.1 else 1)}, "
                f"release: {fmt(c_release, 1)}, followBass: {follow_bass}, voice: \\{chord_voice}"
            ),
            ");",
        ]

    if motif_variant > 0:
        m_rng = random.Random(f"{seed}:motif:{motif_variant}")
        include_motif = True
        if mood_name == "orbital":
            m_style_pref = "arp" if m_rng.random() < 0.80 else "motif"
        elif mood_name in ("dark", "monolith"):
            m_style_pref = "motif" if m_rng.random() < 0.75 else "arp"
        else:
            m_style_pref = "motif" if m_rng.random() < 0.55 else "arp"
        pat_idx = base_pat_idx + motif_variant
        pat_name, notes_str, mdurs_str, motif_voice, m_release, m_style, motif_oct_shift = build_motif(
            m_rng,
            tonal_root_midi,
            scale_name,
            scale,
            bpm,
            m_style_pref,
            chord_voice,
            mood_name,
            min_motif_oct,
            pat_index=pat_idx,
        )
        m_tone = m_rng.uniform(0.14, 0.40) if is_dark else m_rng.uniform(0.34, 0.68)
        raw_v = motif_voice.lstrip("\\")
        if raw_v in ("swell", "glass", "brass", "organ"):
            m_level = m_rng.uniform(0.085, 0.120)
        elif raw_v in ("pluck", "keys"):
            m_level = m_rng.uniform(0.095, 0.135) if m_style == "arp" else m_rng.uniform(0.105, 0.145)
        else:  # bell, marimba, flute
            m_level = m_rng.uniform(0.105, 0.145) if m_style == "arp" else m_rng.uniform(0.120, 0.165)
        m_level *= max(0.88, level_scale)
        m_pan = m_rng.uniform(0.38, 0.74)
        follow_chords = "true" if m_rng.random() < 0.85 else "false"
        motif_block = [
            "~motif.value(",
            f"    notes: {notes_str},",
            f"    durs: {mdurs_str},",
            (
                f"    voice: {motif_voice}, release: {fmt(m_release, 1)}, level: {fmt(m_level)}, "
                f"tone: {fmt(m_tone)}, panSpread: {fmt(m_pan)}, followChords: {follow_chords}"
            ),
            ");",
        ]

    seq_lines: list[str] = []
    meta_parts = [
        f"seed: {seed}",
        f"mood: {mood_name}",
        f"key: {root_name} {scale_name}",
        f"bpm: {bpm}",
    ]
    detail_parts: list[str] = []

    if include_chords:
        detail_parts.append(f"chords: {prog_name} (\\{chord_voice}, {chord_register}, {cadence_style})")
        seq_lines.extend(chords_block)
    else:
        detail_parts.append(f"chords: off ({prog_name} ready below)")
        seq_lines.extend("// " + line for line in chords_block)

    if include_motif:
        oct_tag = ", baritone" if motif_oct_shift == 1 else ""
        detail_parts.append(f"pattern: {pat_name} ({motif_voice}{oct_tag})")
        seq_lines.extend(motif_block)
    else:
        detail_parts.append(f"pattern: off ({pat_name} ready below)")
        seq_lines.extend("// " + line for line in motif_block)

    detail_parts.append(f"blocks: {arc_name}")
    detail_parts.append(f"arc: {energy_name}")

    if include_chords:
        block_beats = chord_cycle_beats
        while (block_beats * 60.0 / bpm) < 16.0:
            block_beats += chord_cycle_beats
    else:
        block_beats = 24
        while (block_beats * 60.0 / bpm) < 16.0:
            block_beats += 8

    semis_str = "[" + ", ".join(str(x) for x in semis) + "]"
    octs_str = "[" + ", ".join(str(x) for x in motif_octs) + "]"

    scale_ref = " ".join(
        f"{scale_note(tonal_root_midi, scale, deg, octave_shift=motif_oct_shift)}({NOTE_NAMES[scale_note(tonal_root_midi, scale, deg, octave_shift=motif_oct_shift) % 12]})"
        for deg in range(len(scale))
    )

    var_flags = ""
    if chord_variant > 0:
        var_flags += f" --chord-variant {chord_variant}"
    if motif_variant > 0:
        var_flags += f" --motif-variant {motif_variant}"

    header = [
        "// Random Space Preset — " + " | ".join(meta_parts),
        f"// Mood: {MOOD_DESCRIPTIONS[mood_name]}",
        "// Structure — " + " | ".join(detail_parts),
        f"// Scale MIDI ({root_name} {scale_name}): {scale_ref} | root: {fmt(root)} Hz",
        f"// Replay: ./random.sh {seed}{var_flags}   | Save: ./random.sh {seed}{var_flags} --save   | Edit: ./random.sh {seed}{var_flags} --edit",
        "",
        (
            f"~space.value("
            f"size: {fmt(size)}, damp: {fmt(damp)}, "
            f"mix: {fmt(mix)}, width: {fmt(width)});"
        ),
        f"~bpm.value({bpm});",
        (
            f"~blocks.value(semis: {semis_str}, motifOcts: {octs_str}, "
            f"blockBeats: {block_beats}, shiftLayers: {shift_layers});"
        ),
        f"~arc.value(energy: {energy_str}, glide: {fmt(arc_glide, 1)});",
        "",
        "// --- Texture Layers (knobs 0.0..1.0; toggle // to mute/unmute) ---",
    ]

    body = layer_lines + ["", "// --- Harmony & Motif ---"] + seq_lines + [""]
    return "\n".join(header + body)


def main() -> int:
    mood_help = "\n".join(f"  {m:10s} {MOOD_DESCRIPTIONS[m]}" for m in ("auto",) + MOOD_NAMES)
    parser = argparse.ArgumentParser(
        description="Generate a seeded, band-balanced random space preset (.scd).",
        epilog=f"Mood archetypes:\n{mood_help}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--seed", default=None, help="Seed (string or integer). Omit for random."
    )
    parser.add_argument(
        "--mood",
        default="auto",
        choices=("auto",) + MOOD_NAMES,
        help="Optional cosmic mood archetype (default: auto from seed).",
    )
    parser.add_argument(
        "--chord-variant",
        type=int,
        default=0,
        help="Optional chord progression/voice variant index (0 = seed default).",
    )
    parser.add_argument(
        "--motif-variant",
        type=int,
        default=0,
        help="Optional motif/arp pattern/voice variant index (0 = seed default).",
    )
    args = parser.parse_args()

    seed = (
        args.seed
        if args.seed is not None
        else str(secrets.randbelow(900000) + 100000)
    )
    sys.stdout.write(
        generate_patch(
            seed,
            mood=args.mood,
            chord_variant=max(0, args.chord_variant),
            motif_variant=max(0, args.motif_variant),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
