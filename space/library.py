#!/usr/bin/env python3
"""Unified pure-data library for Audio-as-Code.

Single source of truth shared by generate_random.py, tui_state.py, and tui.py:
- Texture layers, frequency bands, and display labels
- Musical scales, chord progressions, voicings, and pentatonic maps
- Arpeggio and motif patterns
- Macro block arcs (Key Shifts) and energy arcs (Dynamics) with human labels
- Mood archetypes, voice palettes, registers, and cadences
"""

from __future__ import annotations

# --- Texture Layers & Frequency Bands ---

LOW_BAND: tuple[str, ...] = ("void", "abyss", "pulse")
MID_BAND: tuple[str, ...] = ("nebula", "choir")
AIR_BAND: tuple[str, ...] = ("solarWind", "comet")
HIGH_BAND: tuple[str, ...] = ("shimmer", "ice", "pulsar")

ALL_LAYERS: tuple[tuple[str, str], ...] = (
    ("void", "LOW"),
    ("abyss", "LOW"),
    ("pulse", "LOW"),
    ("nebula", "MID"),
    ("choir", "MID"),
    ("solarWind", "AIR"),
    ("comet", "AIR"),
    ("shimmer", "HI"),
    ("ice", "HI"),
    ("pulsar", "HI"),
)
LAYER_BAND_MAP: dict[str, str] = dict(ALL_LAYERS)
LAYER_NAMES: tuple[str, ...] = tuple(name for name, _ in ALL_LAYERS)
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

# 5 modes spanning dark subterranean phrygian/minor through luminous lydian
SCALES: dict[str, list[int]] = {
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "natural_minor": [0, 2, 3, 5, 7, 8, 10],
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "mixolydian": [0, 2, 4, 5, 7, 9, 10],
    "lydian": [0, 2, 4, 6, 7, 9, 11],
}

MAJOR_SCALES: tuple[str, ...] = ("mixolydian", "lydian")
MINOR_SCALES: tuple[str, ...] = ("dorian", "natural_minor", "phrygian")
SCALE_LABELS: dict[str, str] = {
    "dorian": "Dorian",
    "natural_minor": "Natural Minor",
    "phrygian": "Phrygian",
    "mixolydian": "Mixolydian",
    "lydian": "Lydian",
}

# --- Chord Progressions & Voicings ---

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
        ("dorian_i_VII_pendulum", (0, 6)),
        ("dorian_i_III_IV_i", (0, 2, 3, 0)),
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
        ("minor_i_VII_pendulum", (0, 6)),
        ("minor_i_iv_v_i", (0, 3, 4, 0)),
    ),
    "phrygian": (
        ("phryg_i_bII_i_bVII", (0, 1, 0, 6)),
        ("phryg_i_bII_iv_i", (0, 1, 3, 0)),
        ("phryg_i_bVI_bII_i", (0, 5, 1, 0)),
        ("phryg_i_bVII_bVI_bII", (0, 6, 5, 1)),
        ("phryg_i_iv_bII", (0, 3, 1)),
        ("phryg_i_bVI_bVII", (0, 5, 6)),
        ("phryg_i_bII_pendulum", (0, 1)),
        ("phryg_i_bVII_pendulum", (0, 6)),
        ("phryg_i_bIII_bII_i", (0, 2, 1, 0)),
    ),
    "mixolydian": (
        ("mixo_I_VII_IV_I", (0, 6, 3, 0)),
        ("mixo_I_v_IV_VII", (0, 4, 3, 6)),
        ("mixo_I_IV_vi_VII", (0, 3, 5, 6)),
        ("mixo_I_ii_IV_I", (0, 1, 3, 0)),
        ("mixo_I_VII_IV", (0, 6, 3)),
        ("mixo_I_VII_pendulum", (0, 6)),
        ("mixo_I_v_vi_IV", (0, 4, 5, 3)),
        ("mixo_I_IV_I_ii", (0, 3, 0, 1)),
        ("mixo_I_IV_pendulum", (0, 3)),
    ),
    "lydian": (
        ("lyd_I_II_I_V", (0, 1, 0, 4)),
        ("lyd_I_II_vi_V", (0, 1, 5, 4)),
        ("lyd_I_V_II_vi", (0, 4, 1, 5)),
        ("lyd_I_iii_II_I", (0, 2, 1, 0)),
        ("lyd_I_II_V", (0, 1, 4)),
        ("lyd_I_II_pendulum", (0, 1)),
        ("lyd_I_vi_II_V", (0, 5, 1, 4)),
        ("lyd_I_II_iii_V", (0, 1, 2, 4)),
        ("lyd_I_V_pendulum", (0, 4)),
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
    ("triad_breath", (0, 3, 5, None), (0.75, 1.0)),
    ("orbit_eleven", (0, 2, 5, 3, None, 1, 4, 6, 4, 2, None), (0.5, 0.75)),
    ("pedal_drone_arp", (0, 5, 0, 6, 0, 4, None), (0.75, 1.0)),
    ("hollow_tenths", (0, 6, 2, 7, 4, None), (0.75, 1.0)),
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
    (
        "single_star",
        (5, None, 3, None, 0, None),
        ((3.5, 4.0, 3.0, 4.0, 4.5, 4.5),),
        False,
    ),
    (
        "echo_third",
        (0, 2, None, 0, 2, None),
        ((2.5, 3.5, 4.0, 2.0, 4.0, 4.5),),
        False,
    ),
    (
        "slow_descent",
        (7, None, 6, 5, None, 3, 2, None, 0, None),
        ((2.5, 2.0, 2.0, 2.5, 2.5, 2.0, 2.5, 2.5, 4.0, 3.5),),
        False,
    ),
    (
        "open_fifth_rise",
        (0, 1, 4, None, 7, 4, 1, None),
        ((2.0, 2.0, 3.0, 2.5, 2.0, 2.5, 2.0, 3.5),),
        True,
    ),
)

# --- Macro Block Pitch Arcs (Key Shifts) & Energy Arcs (Dynamics) ---

# Never stack negative semitone shift + -12 octave drop simultaneously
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
    # Upward / bright lift & alternating pendulum arcs
    "rising_fourth": ((0, 0, 5, 0), (0, 0, 0, 0)),
    "whole_step_lift": ((0, 0, 2, 4), (0, 0, 0, 0)),
    "chromatic_lift": ((0, 1, 2, 0), (0, 0, 0, 0)),
    "fifth_ascent": ((0, 0, 7, 5), (0, 0, 0, 0)),
    "starlight_octaves": ((0, 0, 0, 0), (0, 12, 0, 0)),
    "pendulum_fourth": ((0, -5, 0, -5), (0, 0, 0, 0)),
    "pendulum_minor_third": ((0, -3, 0, -3), (0, 0, 0, 0)),
    "high_low_contrast": ((0, 0, 5, 0), (-12, 0, 0, 0)),
}

BLOCK_ARC_LABELS: dict[str, str] = {
    "obsidian_stillness": "Still (no shift)",
    "steady_horizon": "Steady (motif oct only)",
    "octave_depth": "Octave Depth (motif -1 oct only)",
    "drop_fourth": "Drop 4th (all: 0, 0, -5, 0)",
    "fifth_descent": "5th Descent (all: 0, 0, -7, -5)",
    "stepwise_drift": "Stepwise Drift (all: 0, -2, -5, 0)",
    "subdominant_wave": "Subdominant Wave (all: 0, -5, 0, -7)",
    "dark_undertow": "Dark Undertow (all: 0, 0, -5, -2)",
    "creeping_halfstep": "Creeping Halfstep (all: 0, -1, -2, 0)",
    "phrygian_shadow": "Phrygian Shadow (all: 0, +1, 0, -2)",
    "rising_fourth": "Rising 4th (all: 0, 0, +5, 0)",
    "whole_step_lift": "Whole Step Lift (all: 0, 0, +2, +4)",
    "chromatic_lift": "Chromatic Lift (all: 0, +1, +2, 0)",
    "fifth_ascent": "5th Ascent (all: 0, 0, +7, +5)",
    "starlight_octaves": "Starlight Octaves (motif +1 oct only)",
    "pendulum_fourth": "Pendulum 4th (all: 0, -5, 0, -5)",
    "pendulum_minor_third": "Pendulum b3 (all: 0, -3, 0, -3)",
    "high_low_contrast": "High/Low Contrast (-1 oct -> +5)",
}

KEY_SHIFT_TARGETS: tuple[str, ...] = ("both", "motif", "chords")
KEY_SHIFT_TARGET_LABELS: dict[str, str] = {
    "both": "Motifs & Chords",
    "motif": "Motifs Only",
    "chords": "Chords Only",
}

# Macro arrangement energy arcs (~arc)
ARC_SHAPES: dict[str, tuple[tuple[float, ...], float]] = {
    "bloom_valley": ((0.74, 1.00, 0.42, 0.84), 6.0),
    "tidal_swell": ((0.68, 0.96, 1.00, 0.44), 6.5),
    "cathedral_breath": ((0.78, 0.44, 0.88, 1.00), 7.0),
    "orbital_wave": ((0.76, 1.00, 0.60, 0.92), 5.0),
    "deep_emergence": ((0.52, 0.80, 1.00, 0.44), 8.0),
    "horizon_tide": ((0.70, 0.88, 0.44, 1.00), 6.5),
    "abyssal_tide": ((0.58, 0.84, 0.36, 0.94), 9.0),
    "shadow_drift": ((0.64, 0.38, 0.78, 0.96), 8.5),
    "still_horizon": ((0.80, 0.80, 0.80, 0.80), 6.0),
    "slow_exhale": ((0.86, 0.62, 0.44, 0.66), 12.0),
    "inhale_exhale": ((0.56, 0.96, 0.56, 0.96), 8.0),
    "radiant_plateau": ((0.76, 0.92, 1.00, 0.88), 5.5),
    "quick_pulse_arc": ((0.66, 1.00, 0.52, 0.92), 3.0),
    "long_odyssey": ((0.60, 0.78, 1.00, 0.64, 0.40, 0.72, 0.94, 0.56), 10.0),
}

ENERGY_ARC_LABELS: dict[str, str] = {
    "bloom_valley": "Bloom Valley (swell -> quiet -> rise)",
    "tidal_swell": "Tidal Swell (rise -> peak -> fade)",
    "cathedral_breath": "Cathedral Breath (dip -> grand rise)",
    "orbital_wave": "Orbital Wave (gentle pulsing waves)",
    "deep_emergence": "Deep Emergence (slow build -> fade)",
    "horizon_tide": "Horizon Tide (rise -> dip -> peak)",
    "abyssal_tide": "Abyssal Tide (deep quiet -> surge)",
    "shadow_drift": "Shadow Drift (hush -> slow swell)",
    "still_horizon": "Still Horizon (flat, no swell)",
    "slow_exhale": "Slow Exhale (long fade -> soft return)",
    "inhale_exhale": "Inhale Exhale (gentle 2-step tide)",
    "radiant_plateau": "Radiant Plateau (sustained bright lift)",
    "quick_pulse_arc": "Quick Pulse (faster breathing swells)",
    "long_odyssey": "Long Odyssey (8-block cinematic arc)",
}

# --- Moods, Voices, Registers & Cadences ---

MOOD_WEIGHTS: tuple[tuple[str, float], ...] = (
    ("drift", 0.18),
    ("cathedral", 0.17),
    ("orbital", 0.20),
    ("starlight", 0.16),
    ("monolith", 0.14),
    ("dark", 0.15),
)

MOOD_NAMES: tuple[str, ...] = tuple(m for m, _ in MOOD_WEIGHTS)

MOOD_DESCRIPTIONS: dict[str, str] = {
    "auto": "Pick a mood automatically from the seed",
    "drift": "Slow meditative cosmic drift (50-70 BPM, lush space, deep pads & sparse motifs)",
    "cathedral": "Celestial choir & organ/brass harmonies (56-76 BPM, wide resonant halls)",
    "orbital": "Rhythmic cosmic sequencer flow (66-94 BPM, crisp space, arps & flowing chords)",
    "starlight": "Weightless crystalline sparkle (60-84 BPM, bright modal tilt, high shimmer & chimes)",
    "monolith": "Monumental dark-cinematic space drone (44-62 BPM, low harmonies & slow swells)",
    "dark": "Brooding subterranean dark ambient (38-58 BPM, sub-bass gravity, damped caverns & Phrygian shadows)",
}

CHORD_VOICES: tuple[str, ...] = ("swell", "keys", "brass", "organ", "glass")
ALL_MOTIF_VOICES: tuple[str, ...] = ("bell", "pluck", "marimba", "keys", "flute", "swell", "glass", "brass", "organ")
ARP_MOTIF_VOICES: tuple[str, ...] = ("bell", "pluck", "marimba", "keys")
SLOW_MOTIF_VOICES: tuple[str, ...] = ("bell", "pluck", "marimba", "keys", "flute", "swell", "glass")
DARK_MOTIF_VOICES: tuple[str, ...] = ("bell", "marimba", "keys", "swell", "glass", "brass", "organ")

CHORD_REGISTERS: tuple[str, ...] = ("low_warm", "mid_open", "high_airy")
REGISTER_LABELS: dict[str, str] = {
    "low_warm": "Low",
    "mid_open": "Mid",
    "high_airy": "High",
}

CHORD_CADENCES: tuple[str, ...] = ("short_flow", "medium_drift", "slow_bloom")
CADENCE_LABELS: dict[str, str] = {
    "short_flow": "Fast",
    "medium_drift": "Medium",
    "slow_bloom": "Slow",
}
