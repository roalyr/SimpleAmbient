#!/usr/bin/env python3
"""Unified pure-data library for Audio-as-Code.

Single source of truth shared by generate_random.py, tui_state.py, and tui.py:
- Mood archetypes and suitability tags on every library component
- Texture layers, frequency bands, and display labels
- Musical scales, chord progressions, voicings, and pentatonic maps
- Arpeggio and motif patterns
- Macro block arcs (Key Shifts) and energy arcs (Dynamics) with human labels
- Voice palettes, registers, and cadences
"""

from __future__ import annotations

# --- Mood Archetypes ---

MOOD_WEIGHTS: tuple[tuple[str, float], ...] = (
    ("drift", 0.18),
    ("cathedral", 0.17),
    ("orbital", 0.20),
    ("starlight", 0.16),
    ("monolith", 0.14),
    ("dark", 0.15),
)

MOOD_NAMES: tuple[str, ...] = tuple(m for m, _ in MOOD_WEIGHTS)
ALL_MOODS: tuple[str, ...] = MOOD_NAMES

MOOD_DESCRIPTIONS: dict[str, str] = {
    "auto": "Pick a mood automatically from the seed",
    "drift": "Slow meditative cosmic drift (50-70 BPM, lush space, deep pads & sparse motifs)",
    "cathedral": "Celestial choir & organ/brass harmonies (56-76 BPM, wide resonant halls)",
    "orbital": "Rhythmic cosmic sequencer flow (66-94 BPM, crisp space, arps & flowing chords)",
    "starlight": "Weightless crystalline sparkle (60-84 BPM, bright modal tilt, high shimmer & chimes)",
    "monolith": "Monumental dark-cinematic space drone (44-62 BPM, low harmonies & slow swells)",
    "dark": "Brooding subterranean dark ambient (38-58 BPM, sub-bass gravity, damped caverns & Phrygian shadows)",
}

# --- Texture Layers & Frequency Bands ---

# (name, band, suitable_moods)
ALL_LAYERS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("void", "LOW", ALL_MOODS),
    ("abyss", "LOW", ("dark", "monolith", "drift", "orbital", "cathedral")),
    ("pulse", "LOW", ("orbital", "drift", "starlight", "dark")),
    ("nebula", "MID", ALL_MOODS),
    ("choir", "MID", ALL_MOODS),
    ("solarWind", "AIR", ALL_MOODS),
    ("comet", "AIR", ALL_MOODS),
    ("shimmer", "HI", ("starlight", "cathedral", "drift", "orbital", "monolith")),
    ("ice", "HI", ALL_MOODS),
    ("pulsar", "HI", ALL_MOODS),
)
LAYER_BAND_MAP: dict[str, str] = {name: band for name, band, _moods in ALL_LAYERS}
LAYER_MOODS: dict[str, tuple[str, ...]] = {name: moods for name, _band, moods in ALL_LAYERS}
LAYER_NAMES: tuple[str, ...] = tuple(name for name, _band, _moods in ALL_LAYERS)
LOW_BAND: tuple[str, ...] = tuple(name for name, band, _moods in ALL_LAYERS if band == "LOW")
MID_BAND: tuple[str, ...] = tuple(name for name, band, _moods in ALL_LAYERS if band == "MID")
AIR_BAND: tuple[str, ...] = tuple(name for name, band, _moods in ALL_LAYERS if band == "AIR")
HIGH_BAND: tuple[str, ...] = tuple(name for name, band, _moods in ALL_LAYERS if band == "HI")
LAYER_LABELS: dict[str, str] = {
    "void": "Void",
    "abyss": "Abyss",
    "pulse": "Pulse",
    "nebula": "Nebula",
    "choir": "Choir",
    "solarWind": "Solar Wind",
    "comet": "Comet",
    "shimmer": "Shimmer",
    "ice": "Ice",
    "pulsar": "Pulsar",
}

# --- Pitch Names & Scales ---

NOTE_NAMES: tuple[str, ...] = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")

# 5 modes spanning dark subterranean phrygian/minor through luminous lydian:
# name -> (intervals, label, suitable_moods)
SCALE_DEFS: dict[str, tuple[list[int], str, tuple[str, ...]]] = {
    "dorian": ([0, 2, 3, 5, 7, 9, 10], "Dorian", ("monolith", "drift", "orbital", "cathedral", "starlight")),
    "natural_minor": ([0, 2, 3, 5, 7, 8, 10], "Natural Minor", ALL_MOODS),
    "phrygian": ([0, 1, 3, 5, 7, 8, 10], "Phrygian", ("dark", "monolith", "drift", "orbital", "cathedral")),
    "mixolydian": ([0, 2, 4, 5, 7, 9, 10], "Mixolydian", ("drift", "orbital", "cathedral", "starlight")),
    "lydian": ([0, 2, 4, 6, 7, 9, 11], "Lydian", ("drift", "orbital", "cathedral", "starlight")),
}
SCALES: dict[str, list[int]] = {name: intervals for name, (intervals, _label, _moods) in SCALE_DEFS.items()}
SCALE_LABELS: dict[str, str] = {name: label for name, (_intervals, label, _moods) in SCALE_DEFS.items()}
SCALE_MOODS: dict[str, tuple[str, ...]] = {name: moods for name, (_intervals, _label, moods) in SCALE_DEFS.items()}

MAJOR_SCALES: tuple[str, ...] = ("mixolydian", "lydian")
MINOR_SCALES: tuple[str, ...] = ("dorian", "natural_minor", "phrygian")

# --- Chord Progressions & Voicings ---

# Mode-specific consonant 2-, 3-, and 4-chord progressions (zero diminished triads):
# (name, degrees, suitable_moods)
# - dorian: omits dim deg 5 (vi-dim)
# - natural_minor: omits dim deg 1 (ii-dim)
# - phrygian: omits dim deg 4 (v-dim); highlights dark bII (deg 1) & bVI (deg 5)
# - mixolydian: omits dim deg 2 (iii-dim)
# - lydian: omits dim deg 3 (#iv-dim)
PROGRESSIONS_BY_SCALE: dict[str, tuple[tuple[str, tuple[int, ...], tuple[str, ...]], ...]] = {
    "dorian": (
        ("dorian_i_IV_i_VII", (0, 3, 0, 6), ("drift", "orbital", "cathedral", "starlight", "monolith")),
        ("dorian_i_VII_IV_i", (0, 6, 3, 0), ("drift", "orbital", "cathedral", "starlight", "monolith")),
        ("dorian_i_ii_IV_VII", (0, 1, 3, 6), ("orbital", "cathedral", "starlight", "drift")),
        ("dorian_i_v_IV_VII", (0, 4, 3, 6), ("drift", "orbital", "cathedral", "monolith")),
        ("dorian_i_III_VII_IV", (0, 2, 6, 3), ("cathedral", "starlight", "orbital", "drift")),
        ("dorian_IV_i_VII_v", (3, 0, 6, 4), ("drift", "cathedral", "monolith")),
        ("dorian_i_IV_VII", (0, 3, 6), ("drift", "orbital", "cathedral", "starlight", "monolith")),
        ("dorian_i_IV_pendulum", (0, 3), ("drift", "monolith", "orbital", "starlight")),
        ("dorian_i_VII_pendulum", (0, 6), ("drift", "monolith", "cathedral")),
        ("dorian_i_III_IV_i", (0, 2, 3, 0), ("cathedral", "starlight", "drift", "orbital")),
    ),
    "natural_minor": (
        ("minor_i_v_VI_iv", (0, 4, 5, 3), ALL_MOODS),
        ("minor_i_iv_VI_VII", (0, 3, 5, 6), ("drift", "orbital", "cathedral", "starlight", "monolith")),
        ("minor_VI_VII_i_v", (5, 6, 0, 4), ("cathedral", "orbital", "drift", "starlight", "monolith")),
        ("minor_i_III_iv_v", (0, 2, 3, 4), ("drift", "monolith", "dark", "cathedral")),
        ("minor_i_VII_VI_VII", (0, 6, 5, 6), ALL_MOODS),
        ("minor_i_VI_III_VII", (0, 5, 2, 6), ("cathedral", "starlight", "orbital", "drift")),
        ("minor_i_VI_VII", (0, 5, 6), ALL_MOODS),
        ("minor_i_VI_pendulum", (0, 5), ("dark", "monolith", "drift", "cathedral")),
        ("minor_i_VII_pendulum", (0, 6), ("dark", "monolith", "drift", "orbital")),
        ("minor_i_iv_v_i", (0, 3, 4, 0), ("dark", "monolith", "drift", "cathedral")),
    ),
    "phrygian": (
        ("phryg_i_bII_i_bVII", (0, 1, 0, 6), ("dark", "monolith", "drift", "orbital", "cathedral")),
        ("phryg_i_bII_iv_i", (0, 1, 3, 0), ("dark", "monolith", "drift", "cathedral")),
        ("phryg_i_bVI_bII_i", (0, 5, 1, 0), ("dark", "monolith", "cathedral", "drift")),
        ("phryg_i_bVII_bVI_bII", (0, 6, 5, 1), ("dark", "monolith", "orbital", "cathedral")),
        ("phryg_i_iv_bII", (0, 3, 1), ("dark", "monolith", "drift")),
        ("phryg_i_bVI_bVII", (0, 5, 6), ("dark", "monolith", "orbital", "drift", "cathedral")),
        ("phryg_i_bII_pendulum", (0, 1), ("dark", "monolith", "drift")),
        ("phryg_i_bVII_pendulum", (0, 6), ("dark", "monolith", "drift", "orbital")),
        ("phryg_i_bIII_bII_i", (0, 2, 1, 0), ("dark", "monolith", "cathedral", "drift")),
    ),
    "mixolydian": (
        ("mixo_I_VII_IV_I", (0, 6, 3, 0), ("drift", "orbital", "cathedral", "starlight")),
        ("mixo_I_v_IV_VII", (0, 4, 3, 6), ("drift", "orbital", "cathedral")),
        ("mixo_I_IV_vi_VII", (0, 3, 5, 6), ("orbital", "cathedral", "starlight", "drift")),
        ("mixo_I_ii_IV_I", (0, 1, 3, 0), ("drift", "starlight", "orbital")),
        ("mixo_I_VII_IV", (0, 6, 3), ("drift", "orbital", "cathedral", "starlight")),
        ("mixo_I_VII_pendulum", (0, 6), ("drift", "starlight", "orbital")),
        ("mixo_I_v_vi_IV", (0, 4, 5, 3), ("cathedral", "drift", "orbital", "starlight")),
        ("mixo_I_IV_I_ii", (0, 3, 0, 1), ("drift", "starlight", "orbital")),
        ("mixo_I_IV_pendulum", (0, 3), ("drift", "starlight", "cathedral")),
    ),
    "lydian": (
        ("lyd_I_II_I_V", (0, 1, 0, 4), ("drift", "orbital", "cathedral", "starlight")),
        ("lyd_I_II_vi_V", (0, 1, 5, 4), ("cathedral", "starlight", "orbital", "drift")),
        ("lyd_I_V_II_vi", (0, 4, 1, 5), ("cathedral", "starlight", "orbital", "drift")),
        ("lyd_I_iii_II_I", (0, 2, 1, 0), ("cathedral", "starlight", "drift")),
        ("lyd_I_II_V", (0, 1, 4), ("drift", "orbital", "cathedral", "starlight")),
        ("lyd_I_II_pendulum", (0, 1), ("drift", "starlight", "cathedral")),
        ("lyd_I_vi_II_V", (0, 5, 1, 4), ("cathedral", "starlight", "orbital", "drift")),
        ("lyd_I_II_iii_V", (0, 1, 2, 4), ("starlight", "cathedral", "orbital")),
        ("lyd_I_V_pendulum", (0, 4), ("drift", "starlight", "cathedral")),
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
PENTATONIC_MINOR: tuple[int, ...] = (0, 2, 3, 4, 6, 7, 9, 10)
PENTATONIC_MAJOR: tuple[int, ...] = (0, 1, 2, 4, 5, 7, 8, 9)

# --- Arpeggio & Motif Patterns ---

# Arpeggios store abstract pentatonic slot indices (0..7) and always include a breathing Rest().
# (name, slots, dur_opts, suitable_moods)
ARP_PATTERNS: tuple[
    tuple[str, tuple[int | None, ...], tuple[float | tuple[float, ...], ...], tuple[str, ...]], ...
] = (
    ("rising_arp", (0, 1, 3, 5, 3, 1, 0, None), (0.5, 0.75, 1.0), ALL_MOODS),
    ("berlin_pulse", (0, 3, 1, 3, 0, 2, 4, None), (0.5, 0.75), ("orbital", "drift", "monolith")),
    ("stardust_cascade", (5, 3, 1, 0, None, 4, 3, 1, 0, None), (0.5, 0.75, 1.0), ("starlight", "orbital", "drift", "cathedral")),
    ("orbital_cycle", (0, 3, 5, 3, 1, 4, 3, None), (0.75, 1.0), ("orbital", "drift", "starlight", "cathedral")),
    ("glass_pendulum", (0, 1, 3, 1, 0, 2, 3, None), (0.5, 0.75, 1.0), ("starlight", "orbital", "drift", "monolith")),
    ("comet_spiral", (0, 3, 5, 6, 5, 3, 2, None), (0.5, 0.75, 1.0), ("starlight", "orbital", "drift")),
    ("binary_orbit", (0, 4, 0, 5, 0, 3, 1, None), (0.5, 0.75), ("orbital", "drift")),
    ("eclipse_stair", (6, 5, 3, 4, 3, 1, 2, 0, None), (0.5, 0.75, 1.0), ("dark", "monolith", "orbital", "drift")),
    ("quasar_skip", (0, 3, None, 5, 4, 1, None, 3, 0, None), (0.5, 0.75), ("orbital", "starlight", "drift")),
    ("solar_loom", (0, 2, 4, 1, 3, 5, 2, 4, 6, None), (0.5, 0.75), ("orbital", "starlight", "cathedral")),
    ("lunar_ripple", (3, 5, 6, 7, 5, 4, 3, None), (0.75, 1.0), ("starlight", "drift", "cathedral", "orbital")),
    (
        "tachyon_echo",
        (0, 3, 5, None, 4, 1, 3, None),
        ((0.75, 0.75, 1.0, 0.5, 0.75, 0.75, 1.0, 0.5),),
        ("orbital", "starlight", "drift"),
    ),
    ("nebula_weave", (0, 1, 4, 3, 5, 2, None), (0.5, 0.75, 1.0), ("drift", "orbital", "starlight", "cathedral")),
    ("velvet_cascade", (5, 4, 3, None, 4, 3, 1, None, 3, 1, 0, None), (0.5, 0.75), ("starlight", "cathedral", "drift", "orbital")),
    ("pulsar_pendulum", (5, 0, 5, 1, 5, 3, 4, None), (0.5, 0.75), ("orbital", "dark", "monolith")),
    ("phase_five", (0, 3, 5, 2, None), (0.5, 0.75, 1.0), ("orbital", "drift", "dark", "monolith")),
    (
        "astral_waltz",
        (0, 2, 3, 5, 3, 2, None),
        ((0.5, 0.5, 1.0, 0.5, 0.5, 1.0, 1.0),),
        ("starlight", "cathedral", "drift", "orbital"),
    ),
    ("horizon_mirror", (0, 2, 5, 7, 5, 2, 0, None), (0.5, 0.75, 1.0), ("starlight", "cathedral", "orbital", "drift")),
    (
        "cosmic_clave",
        (0, 3, 4, 0, 5, 3, 1, None),
        ((0.75, 0.75, 0.5, 0.75, 0.75, 0.5, 1.0, 1.0),),
        ("orbital", "drift"),
    ),
    ("drift_ladder", (0, 2, 1, 3, None, 2, 4, 3, 5, None), (0.5, 0.75), ("drift", "orbital", "starlight")),
    ("zenith_fall", (7, 6, 5, 3, None, 5, 3, 1, 0, None), (0.5, 0.75, 1.0), ("starlight", "cathedral", "orbital", "drift", "monolith")),
    (
        "event_horizon",
        (0, 3, 5, 1, 4, 6, None),
        ((1.0, 0.5, 0.5, 1.0, 0.5, 0.5, 1.0),),
        ("dark", "monolith", "orbital", "drift"),
    ),
    ("quartal_bloom", (0, 2, 5, 1, 3, 6, 4, None), (0.75, 1.0), ("cathedral", "starlight", "orbital", "drift")),
    ("silver_thread", (2, 4, 5, 4, None, 3, 5, 6, 5, None), (0.5, 0.75), ("starlight", "drift", "orbital")),
    (
        "meteor_trail",
        (6, 5, 3, 1, 0, None),
        ((0.5, 0.5, 0.75, 1.0, 1.25, 1.0),),
        ("starlight", "orbital", "drift"),
    ),
    ("solstice_loop", (0, 1, 4, 3, 1, None), (0.5, 0.75, 1.0), ALL_MOODS),
    ("triad_breath", (0, 3, 5, None), (0.75, 1.0), ("drift", "cathedral", "monolith", "dark", "starlight")),
    ("orbit_eleven", (0, 2, 5, 3, None, 1, 4, 6, 4, 2, None), (0.5, 0.75), ("orbital", "starlight", "drift")),
    ("pedal_drone_arp", (0, 5, 0, 6, 0, 4, None), (0.75, 1.0), ("dark", "monolith", "orbital", "drift")),
    ("hollow_tenths", (0, 6, 2, 7, 4, None), (0.75, 1.0), ("dark", "monolith", "cathedral", "starlight", "drift")),
)

# Contemplative & dark motifs store pentatonic slot indices (0..7), except [1, 2, 5] patterns
# ("suspended_dawn", "floating_ninth", "open_fifth_rise") which use direct scale degrees in non-Phrygian modes.
# (name, slots, dur_seq_opts, direct_degrees, suitable_moods)
MOTIF_PATTERNS: tuple[
    tuple[str, tuple[int | None, ...], tuple[tuple[float, ...], ...], bool, tuple[str, ...]], ...
] = (
    (
        "call_and_response",
        (0, 1, 3, None, 4, 3, 1, None),
        (
            (1.5, 1.5, 2.5, 2.5, 1.5, 1.5, 2.5, 2.5),
            (2.0, 2.0, 3.0, 3.0, 2.0, 2.0, 3.0, 3.0),
        ),
        False,
        ALL_MOODS,
    ),
    (
        "wide_fifths",
        (0, 3, 5, None, 4, 3, 0, None),
        (
            (1.5, 2.0, 2.5, 2.0, 1.5, 2.0, 2.5, 2.0),
            (2.0, 2.5, 3.0, 2.5, 2.0, 2.5, 3.0, 2.5),
        ),
        False,
        ALL_MOODS,
    ),
    (
        "horizon_echo",
        (3, 5, None, 4, 3, 1, None, 0, None),
        ((1.5, 2.5, 2.0, 1.5, 1.5, 2.5, 2.0, 3.0, 3.5),),
        False,
        ("drift", "cathedral", "starlight", "monolith", "orbital"),
    ),
    (
        "starlight_lantern",
        (5, 3, None, 1, 3, 0, None),
        ((2.0, 2.5, 2.5, 1.5, 2.0, 3.0, 2.5),),
        False,
        ("starlight", "drift", "cathedral", "orbital"),
    ),
    (
        "suspended_dawn",
        (0, 1, 4, None, 4, 1, 0, None),
        ((1.5, 1.5, 3.0, 2.0, 1.5, 1.5, 3.0, 2.0),),
        True,
        ("drift", "cathedral", "starlight", "orbital"),
    ),
    (
        "distant_beacon",
        (0, 3, None, 5, None, 3, None),
        ((2.0, 3.0, 4.0, 2.5, 3.5, 3.0, 4.0),),
        False,
        ("dark", "monolith", "drift", "cathedral"),
    ),
    (
        "celestial_arch",
        (0, 2, 3, 5, 6, None, 5, 3, 1, None),
        ((1.5, 1.5, 2.0, 2.0, 3.0, 2.5, 1.5, 2.0, 3.0, 3.0),),
        False,
        ("cathedral", "starlight", "drift", "orbital"),
    ),
    (
        "drifting_chimes",
        (5, None, 6, 4, None, 3, 1, None, 0, None),
        ((2.5, 2.0, 1.5, 2.5, 3.0, 1.5, 2.5, 2.0, 3.5, 3.0),),
        False,
        ("starlight", "drift", "cathedral"),
    ),
    (
        "cathedral_bell",
        (5, None, 4, None, 3, None, 0, None),
        (
            (3.0, 2.0, 3.0, 2.0, 3.0, 2.0, 4.0, 3.0),
            (2.5, 1.5, 2.5, 1.5, 2.5, 1.5, 3.5, 2.5),
        ),
        False,
        ("cathedral", "monolith", "dark", "drift"),
    ),
    (
        "aurora_ribbon",
        (4, 3, None, 5, 3, None, 1, 0, None),
        ((1.5, 2.5, 2.0, 1.5, 2.5, 2.0, 1.5, 3.0, 3.5),),
        False,
        ("starlight", "drift", "cathedral", "orbital"),
    ),
    (
        "deep_sonar",
        (0, None, 3, None, 2, 0, None),
        ((2.5, 3.5, 2.5, 3.0, 1.5, 3.0, 4.0),),
        False,
        ("dark", "monolith", "drift"),
    ),
    (
        "crystalline_drop",
        (7, 5, None, 6, 4, None, 5, 3, None),
        ((1.5, 2.5, 2.5, 1.5, 2.5, 2.5, 1.5, 3.0, 3.0),),
        False,
        ("starlight", "drift", "orbital"),
    ),
    (
        "floating_ninth",
        (0, 4, 7, None, 1, 4, None, 0, None),
        ((2.0, 2.0, 3.0, 2.5, 1.5, 2.5, 2.0, 3.0, 3.5),),
        True,
        ("starlight", "drift", "cathedral"),
    ),
    (
        "tidal_sigh",
        (1, 3, 4, None, 3, 1, 0, None),
        ((2.0, 1.5, 3.0, 2.5, 1.5, 2.0, 3.5, 3.0),),
        False,
        ("drift", "monolith", "dark", "cathedral"),
    ),
    (
        "midnight_constellation",
        (0, 5, None, 2, 6, None, 3, 1, None, 0, None),
        ((1.5, 2.5, 2.5, 1.5, 2.5, 2.5, 1.5, 2.0, 2.0, 3.0, 3.0),),
        False,
        ("starlight", "drift", "monolith", "cathedral"),
    ),
    (
        "single_star",
        (5, None, 3, None, 0, None),
        ((3.5, 4.0, 3.0, 4.0, 4.5, 4.5),),
        False,
        ("dark", "monolith", "drift", "starlight"),
    ),
    (
        "echo_third",
        (0, 2, None, 0, 2, None),
        ((2.5, 3.5, 4.0, 2.0, 4.0, 4.5),),
        False,
        ("dark", "monolith", "drift", "cathedral"),
    ),
    (
        "slow_descent",
        (7, None, 6, 5, None, 3, 2, None, 0, None),
        ((2.5, 2.0, 2.0, 2.5, 2.5, 2.0, 2.5, 2.5, 4.0, 3.5),),
        False,
        ("dark", "monolith", "drift", "cathedral"),
    ),
    (
        "open_fifth_rise",
        (0, 1, 4, None, 7, 4, 1, None),
        ((2.0, 2.0, 3.0, 2.5, 2.0, 2.5, 2.0, 3.5),),
        True,
        ("cathedral", "starlight", "drift", "orbital"),
    ),
)

# --- Macro Block Pitch Arcs (Key Shifts) & Energy Arcs (Dynamics) ---

# Ordered semitone shift arcs (motifOcts kept at 0 so Shift Target owns motif/chord targeting):
# name -> (semis, motif_octs, suitable_moods)
BLOCK_ARCS: dict[str, tuple[tuple[int, ...], tuple[int, ...], tuple[str, ...]]] = {
    # Still
    "obsidian_stillness": ((0, 0, 0, 0), (0, 0, 0, 0), ("dark", "monolith", "starlight", "drift")),
    # Descending (narrow -> wide)
    "creeping_halfstep": ((0, -1, -2, 0), (0, 0, 0, 0), ("dark",)),
    "phrygian_shadow": ((0, 1, 0, -2), (0, 0, 0, 0), ("dark",)),
    "drop_fourth": ((0, 0, -5, 0), (0, 0, 0, 0), ("monolith", "orbital", "cathedral", "starlight", "drift")),
    "dark_undertow": ((0, 0, -5, -2), (0, 0, 0, 0), ("dark", "monolith")),
    "stepwise_drift": ((0, -2, -5, 0), (0, 0, 0, 0), ("cathedral", "starlight", "drift")),
    "fifth_descent": ((0, 0, -7, -5), (0, 0, 0, 0), ("orbital", "cathedral")),
    "subdominant_wave": ((0, -5, 0, -7), (0, 0, 0, 0), ("orbital", "cathedral")),
    # Pendulum (narrow -> wide)
    "pendulum_minor_third": ((0, -3, 0, -3), (0, 0, 0, 0), ("dark", "monolith")),
    "pendulum_fourth": ((0, -5, 0, -5), (0, 0, 0, 0), ("monolith", "orbital", "drift")),
    # Ascending (narrow -> wide)
    "chromatic_lift": ((0, 1, 2, 0), (0, 0, 0, 0), ("starlight", "drift")),
    "whole_step_lift": ((0, 0, 2, 4), (0, 0, 0, 0), ("cathedral", "starlight", "drift")),
    "rising_fourth": ((0, 0, 5, 0), (0, 0, 0, 0), ("orbital", "cathedral", "starlight", "drift")),
    "fifth_ascent": ((0, 0, 7, 5), (0, 0, 0, 0), ("orbital", "cathedral", "starlight")),
}

BLOCK_ARC_LABELS: dict[str, str] = {
    "obsidian_stillness": "Still (0, 0, 0, 0)",
    "creeping_halfstep": "Creeping Halfstep (0, -1, -2, 0)",
    "phrygian_shadow": "Phrygian Shadow (0, +1, 0, -2)",
    "drop_fourth": "Drop 4th (0, 0, -5, 0)",
    "dark_undertow": "Dark Undertow (0, 0, -5, -2)",
    "stepwise_drift": "Stepwise Drift (0, -2, -5, 0)",
    "fifth_descent": "5th Descent (0, 0, -7, -5)",
    "subdominant_wave": "Subdominant Wave (0, -5, 0, -7)",
    "pendulum_minor_third": "Pendulum b3 (0, -3, 0, -3)",
    "pendulum_fourth": "Pendulum 4th (0, -5, 0, -5)",
    "chromatic_lift": "Chromatic Lift (0, +1, +2, 0)",
    "whole_step_lift": "Whole Step Lift (0, 0, +2, +4)",
    "rising_fourth": "Rising 4th (0, 0, +5, 0)",
    "fifth_ascent": "5th Ascent (0, 0, +7, +5)",
}

KEY_SHIFT_TARGETS: tuple[str, ...] = ("both", "motif", "chords")
KEY_SHIFT_TARGET_LABELS: dict[str, str] = {
    "both": "Motifs & Chords",
    "motif": "Motifs Only",
    "chords": "Chords Only",
}

# Macro arrangement energy arcs (~arc):
# name -> (energy_vals, glide, suitable_moods)
ARC_SHAPES: dict[str, tuple[tuple[float, ...], float, tuple[str, ...]]] = {
    "bloom_valley": ((0.74, 1.00, 0.42, 0.84), 6.0, ("orbital", "cathedral", "starlight")),
    "tidal_swell": ((0.68, 0.96, 1.00, 0.44), 6.5, ("monolith", "cathedral", "starlight", "drift")),
    "cathedral_breath": ((0.78, 0.44, 0.88, 1.00), 7.0, ("cathedral",)),
    "orbital_wave": ((0.76, 1.00, 0.60, 0.92), 5.0, ("orbital",)),
    "deep_emergence": ((0.52, 0.80, 1.00, 0.44), 8.0, ("dark", "monolith", "drift")),
    "horizon_tide": ((0.70, 0.88, 0.44, 1.00), 6.5, ("orbital", "starlight", "drift")),
    "abyssal_tide": ((0.58, 0.84, 0.36, 0.94), 9.0, ("dark", "monolith")),
    "shadow_drift": ((0.64, 0.38, 0.78, 0.96), 8.5, ("dark",)),
    "still_horizon": ((0.80, 0.80, 0.80, 0.80), 6.0, ("dark", "drift")),
    "slow_exhale": ((0.86, 0.62, 0.44, 0.66), 12.0, ("dark", "monolith", "drift")),
    "inhale_exhale": ((0.56, 0.96, 0.56, 0.96), 8.0, ("cathedral", "starlight")),
    "radiant_plateau": ((0.76, 0.92, 1.00, 0.88), 5.5, ("orbital", "starlight")),
    "quick_pulse_arc": ((0.66, 1.00, 0.52, 0.92), 3.0, ("orbital",)),
    "long_odyssey": ((0.60, 0.78, 1.00, 0.64, 0.40, 0.72, 0.94, 0.56), 10.0, ("monolith", "cathedral", "drift")),
}

_ENERGY_ARC_TITLES: dict[str, str] = {
    "quick_pulse_arc": "Quick Pulse",
}
ENERGY_ARC_LABELS: dict[str, str] = {
    name: (
        f"{_ENERGY_ARC_TITLES.get(name, name.replace('_', ' ').title())} "
        f"({', '.join(str(int(round(v * 100))) for v in vals)}%)"
    )
    for name, (vals, _glide, _moods) in ARC_SHAPES.items()
}

DYNAMICS_SMOOTHNESS: tuple[str, ...] = ("standard", "smooth", "ultra")
DYNAMICS_SMOOTHNESS_LABELS: dict[str, str] = {
    "standard": "Standard (1.0x)",
    "smooth": "Smooth (2.2x)",
    "ultra": "Ultra Smooth (4.0x)",
}
DYNAMICS_SMOOTHNESS_MULT: dict[str, float] = {
    "standard": 1.0,
    "smooth": 2.2,
    "ultra": 4.0,
}

# --- Voices, Registers & Cadences ---

CHORD_VOICE_MOODS: dict[str, tuple[str, ...]] = {
    "swell": ALL_MOODS,
    "keys": ("monolith", "orbital", "cathedral", "starlight", "drift"),
    "brass": ALL_MOODS,
    "organ": ALL_MOODS,
    "glass": ("orbital", "cathedral", "starlight", "drift"),
}
CHORD_VOICES: tuple[str, ...] = tuple(CHORD_VOICE_MOODS.keys())

# voice -> (suitable_styles, suitable_moods)
MOTIF_VOICE_TAGS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "bell": (("arp", "motif"), ALL_MOODS),
    "pluck": (("arp", "motif"), ("orbital", "cathedral", "starlight", "drift")),
    "marimba": (("arp", "motif"), ALL_MOODS),
    "keys": (("arp", "motif"), ALL_MOODS),
    "flute": (("motif",), ("cathedral", "starlight", "drift", "orbital")),
    "swell": (("motif",), ALL_MOODS),
    "glass": (("motif",), ALL_MOODS),
    "brass": (("motif",), ("dark", "monolith", "cathedral")),
    "organ": (("motif",), ("dark", "monolith", "cathedral")),
}
ALL_MOTIF_VOICES: tuple[str, ...] = tuple(MOTIF_VOICE_TAGS.keys())
ARP_MOTIF_VOICES: tuple[str, ...] = tuple(
    v for v, (styles, _moods) in MOTIF_VOICE_TAGS.items() if "arp" in styles
)
SLOW_MOTIF_VOICES: tuple[str, ...] = tuple(
    v for v, (styles, moods) in MOTIF_VOICE_TAGS.items() if "motif" in styles and "drift" in moods
)
DARK_MOTIF_VOICES: tuple[str, ...] = tuple(
    v for v, (styles, moods) in MOTIF_VOICE_TAGS.items() if "motif" in styles and "dark" in moods
)

REGISTER_MOODS: dict[str, tuple[str, ...]] = {
    "low_warm": ALL_MOODS,
    "mid_open": ALL_MOODS,
    "high_airy": ("orbital", "cathedral", "starlight", "drift"),
}
CHORD_REGISTERS: tuple[str, ...] = tuple(REGISTER_MOODS.keys())
REGISTER_LABELS: dict[str, str] = {
    "low_warm": "Low",
    "mid_open": "Mid",
    "high_airy": "High",
}

CADENCE_MOODS: dict[str, tuple[str, ...]] = {
    "short_flow": ("orbital", "cathedral", "starlight", "drift"),
    "medium_drift": ALL_MOODS,
    "slow_bloom": ALL_MOODS,
}
CHORD_CADENCES: tuple[str, ...] = tuple(CADENCE_MOODS.keys())
CADENCE_LABELS: dict[str, str] = {
    "short_flow": "Fast",
    "medium_drift": "Medium",
    "slow_bloom": "Slow",
}


# --- Mood-Tag Query Helpers ---

def layers_for_mood(band: str, mood: str, exclude: tuple[str, ...] = ()) -> tuple[str, ...]:
    band_all = tuple(name for name, b, _m in ALL_LAYERS if b == band and name not in exclude)
    matched = tuple(name for name, b, moods in ALL_LAYERS if b == band and mood in moods and name not in exclude)
    return matched or band_all


def scales_for_mood(mood: str) -> tuple[str, ...]:
    matched = tuple(name for name, moods in SCALE_MOODS.items() if mood in moods)
    return matched or tuple(SCALE_MOODS.keys())


def progressions_for_mood(
    scale_name: str, mood: str
) -> tuple[tuple[str, tuple[int, ...], tuple[str, ...]], ...]:
    progs = PROGRESSIONS_BY_SCALE[scale_name]
    matched = tuple(p for p in progs if mood in p[2])
    return matched or progs


def arp_patterns_for_mood(
    mood: str,
) -> tuple[tuple[str, tuple[int | None, ...], tuple[float | tuple[float, ...], ...], tuple[str, ...]], ...]:
    matched = tuple(p for p in ARP_PATTERNS if mood in p[3])
    return matched or ARP_PATTERNS


def motif_patterns_for_mood(
    mood: str, scale_name: str = ""
) -> tuple[tuple[str, tuple[int | None, ...], tuple[tuple[float, ...], ...], bool, tuple[str, ...]], ...]:
    # In phrygian, direct_degrees (0, 1, 4) would form a tritone (b2 vs 5th), so filter them out
    base = tuple(p for p in MOTIF_PATTERNS if not p[3]) if scale_name == "phrygian" else MOTIF_PATTERNS
    matched = tuple(p for p in base if mood in p[4])
    return matched or base


def block_arcs_for_mood(mood: str, scale_name: str = "") -> tuple[str, ...]:
    base = tuple(
        name for name in BLOCK_ARCS if not (scale_name and scale_name != "phrygian" and name == "phrygian_shadow")
    )
    matched = tuple(name for name in base if mood in BLOCK_ARCS[name][2])
    return matched or base


def energy_arcs_for_mood(mood: str) -> tuple[str, ...]:
    matched = tuple(name for name, (_vals, _glide, moods) in ARC_SHAPES.items() if mood in moods)
    return matched or tuple(ARC_SHAPES.keys())


def chord_voices_for_mood(mood: str) -> tuple[str, ...]:
    matched = tuple(name for name, moods in CHORD_VOICE_MOODS.items() if mood in moods)
    return matched or CHORD_VOICES


def motif_voices_for_mood(
    mood: str, style: str, exclude: tuple[str, ...] = ()
) -> tuple[str, ...]:
    style_all = tuple(
        v for v, (styles, _moods) in MOTIF_VOICE_TAGS.items() if style in styles and v not in exclude
    )
    matched = tuple(
        v
        for v, (styles, moods) in MOTIF_VOICE_TAGS.items()
        if style in styles and mood in moods and v not in exclude
    )
    return matched or style_all or ("bell", "marimba", "keys")


def registers_for_mood(mood: str) -> tuple[str, ...]:
    matched = tuple(name for name, moods in REGISTER_MOODS.items() if mood in moods)
    return matched or CHORD_REGISTERS


def cadences_for_mood(mood: str) -> tuple[str, ...]:
    matched = tuple(name for name, moods in CADENCE_MOODS.items() if mood in moods)
    return matched or CHORD_CADENCES
