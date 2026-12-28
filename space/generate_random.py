#!/usr/bin/env python3
"""Deterministic seeded random preset generator for space/engine.scd.

Coherence & sound-quality guardrails:
- Coherent mood archetypes coupling tempo, reverb space/damping, and note density
- Macro arrangement & timbral breathing (~arc) for living multi-minute evolution
- Chord-following bass (followBass) and chord-aware motif voice leading (followChords)
- Strict frequency-band balance (at most 1 active layer per band)
- Pure tonic-anchored harmonic frequencies with zero out-of-key Hz clamping
- Mode-aware chord progressions (eliminates Dorian vi-dim tritones & Aeolian ii-dim)
- Validated 3-note open chord voicings with smooth voice leading (no b2/b9/tritone clusters)
- BPM-scaled chord envelopes (prevents 3-chord mud pileups at faster tempos)
- Anhemitonic pentatonic-safe arpeggios & breathing motifs with phrase rests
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

# Open, contemplative minor modes
SCALES: dict[str, list[int]] = {
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "natural_minor": [0, 2, 3, 5, 7, 8, 10],
}

# Mode-specific consonant progressions:
# - Dorian avoids degree 5 (vi-dim tritone against Eb) and highlights major IV (deg 3) & minor ii (deg 1).
# - Natural minor avoids degree 1 (ii-dim tritone) and highlights bVI (deg 5), iv (deg 3), VII (deg 6).
PROGRESSIONS_BY_SCALE: dict[str, tuple[tuple[str, tuple[int, ...]], ...]] = {
    "dorian": (
        ("dorian_i_IV_i_VII", (0, 3, 0, 6)),
        ("dorian_i_VII_IV_i", (0, 6, 3, 0)),
        ("dorian_i_ii_IV_VII", (0, 1, 3, 6)),
        ("dorian_i_v_IV_VII", (0, 4, 3, 6)),
        ("dorian_i_III_VII_IV", (0, 2, 6, 3)),
        ("dorian_IV_i_VII_v", (3, 0, 6, 4)),
    ),
    "natural_minor": (
        ("minor_i_v_VI_iv", (0, 4, 5, 3)),
        ("minor_i_iv_VI_VII", (0, 3, 5, 6)),
        ("minor_VI_VII_i_v", (5, 6, 0, 4)),
        ("minor_i_III_iv_v", (0, 2, 3, 4)),
        ("minor_i_VII_VI_VII", (0, 6, 5, 6)),
        ("minor_i_VI_III_VII", (0, 5, 2, 6)),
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

# Arpeggios use anhemitonic minor pentatonic degrees {0, 2, 3, 4, 6, 7} (zero semitones/tritones
# against any diatonic chord or fifth drone) and always include at least one breathing Rest().
ARP_PATTERNS: tuple[tuple[str, tuple[int | None, ...], tuple[float, ...]], ...] = (
    ("rising_arp", (0, 2, 4, 7, 4, 2, 0, None), (0.5, 0.75, 1.0)),
    ("berlin_pulse", (0, 4, 2, 4, 0, 3, 6, None), (0.5, 0.75)),
    ("stardust_cascade", (7, 4, 2, 0, None, 6, 4, 2, 0, None), (0.5, 0.75, 1.0)),
    ("orbital_cycle", (0, 4, 7, 4, 2, 6, 4, None), (0.75, 1.0)),
    ("glass_pendulum", (0, 2, 4, 2, 0, 3, 4, None), (0.5, 0.75, 1.0)),
)

# Contemplative motifs use asymmetric phrase durations and generous rests for space.
MOTIF_PATTERNS: tuple[
    tuple[str, tuple[int | None, ...], tuple[tuple[float, ...], ...]], ...
] = (
    (
        "call_and_response",
        (0, 2, 4, None, 6, 4, 2, None),
        (
            (1.5, 1.5, 2.5, 2.5, 1.5, 1.5, 2.5, 2.5),
            (2.0, 2.0, 3.0, 3.0, 2.0, 2.0, 3.0, 3.0),
        ),
    ),
    (
        "wide_fifths",
        (0, 4, 7, None, 6, 4, 0, None),
        (
            (1.5, 2.0, 2.5, 2.0, 1.5, 2.0, 2.5, 2.0),
            (2.0, 2.5, 3.0, 2.5, 2.0, 2.5, 3.0, 2.5),
        ),
    ),
    (
        "horizon_echo",
        (4, 7, None, 6, 4, 2, None, 0, None),
        ((1.5, 2.5, 2.0, 1.5, 1.5, 2.5, 2.0, 3.0, 3.5),),
    ),
    (
        "starlight_lantern",
        (7, 4, None, 2, 4, 0, None),
        ((2.0, 2.5, 2.5, 1.5, 2.0, 3.0, 2.5),),
    ),
    (
        "suspended_dawn",
        (0, 1, 4, None, 4, 1, 0, None),
        ((1.5, 1.5, 3.0, 2.0, 1.5, 1.5, 3.0, 2.0),),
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
}

# Macro arrangement energy arcs (~arc):
# Block 1 generally starts invitingly clear (0.68-0.78) for immediate auditioning,
# swells to full bloom (1.00), dips into a hushed space valley (0.42-0.45), and rebuilds.
ARC_SHAPES: dict[str, tuple[tuple[float, float, float, float], float]] = {
    "bloom_valley": ((0.74, 1.00, 0.42, 0.84), 6.0),
    "tidal_swell": ((0.68, 0.96, 1.00, 0.44), 6.5),
    "cathedral_breath": ((0.78, 0.44, 0.88, 1.00), 7.0),
    "orbital_wave": ((0.76, 1.00, 0.60, 0.92), 5.0),
    "deep_emergence": ((0.52, 0.80, 1.00, 0.44), 8.0),
    "horizon_tide": ((0.70, 0.88, 0.44, 1.00), 6.5),
}

MOOD_WEIGHTS: tuple[tuple[str, float], ...] = (
    ("drift", 0.20),
    ("cathedral", 0.20),
    ("orbital", 0.24),
    ("starlight", 0.20),
    ("monolith", 0.16),
)

MOOD_NAMES = tuple(m for m, _ in MOOD_WEIGHTS)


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


def pick_balanced_layers(
    rng: random.Random, mood: str
) -> tuple[list[str], list[str]]:
    """Select 2-4 active layers (max 1 per band) plus 1 unused companion band layer."""
    if mood == "orbital":
        low = rng.choice(("pulse", "pulse", "void", "abyss"))
        p_mid, p_air, p_high = 0.72, 0.55, 0.62
        mid_pool = ("nebula", "nebula", "choir")
        high_pool = HIGH_BAND
    elif mood == "cathedral":
        low = rng.choice(("void", "void", "abyss"))
        p_mid, p_air, p_high = 1.0, 0.48, 0.80
        mid_pool = ("choir", "choir", "nebula")
        high_pool = ("shimmer", "shimmer", "ice")
    elif mood == "starlight":
        low = rng.choice(("void", "pulse"))
        p_mid, p_air, p_high = 0.68, 0.82, 1.0
        mid_pool = ("nebula", "nebula", "choir")
        high_pool = ("ice", "shimmer", "pulsar")
    elif mood == "monolith":
        low = rng.choice(("abyss", "void", "void"))
        p_mid, p_air, p_high = 0.88, 0.82, 0.70
        mid_pool = MID_BAND
        high_pool = ("pulsar", "shimmer", "ice")
    else:  # drift
        low = rng.choice(("void", "pulse", "abyss"))
        p_mid, p_air, p_high = 0.82, 0.70, 0.68
        mid_pool = MID_BAND
        high_pool = HIGH_BAND

    chosen: list[str] = [low]
    unused_candidates: list[str] = []

    if rng.random() < p_mid:
        chosen.append(rng.choice(mid_pool))
    else:
        unused_candidates.append(rng.choice(mid_pool))

    if rng.random() < p_air:
        chosen.append(rng.choice(AIR_BAND))
    else:
        unused_candidates.append(rng.choice(AIR_BAND))

    if rng.random() < p_high:
        chosen.append(rng.choice(high_pool))
    else:
        unused_candidates.append(rng.choice(high_pool))

    if len(chosen) < 2 and unused_candidates:
        pick = unused_candidates.pop(0)
        chosen.append(pick)

    return chosen, unused_candidates[:1]


def valid_chord_voicings(
    root_midi: int, scale: list[int], degree: int, min_semi: int
) -> list[tuple[int, int, int]]:
    """Return consonant 3-note open/triad voicings in a warm, non-muddy mid register."""
    lo_bound = max(48, root_midi + 12, 45 - min_semi)
    hi_bound = min(76, root_midi + 35)
    candidates: set[tuple[int, int, int]] = set()

    for tpl in VOICING_TEMPLATES:
        for oct_s in (0, 1, 2):
            notes = tuple(
                sorted(
                    scale_note(root_midi, scale, degree + step, octave_shift=oct_s)
                    for step in tpl
                )
            )
            if len(set(notes)) != 3:
                continue
            n0, n1, n2 = notes
            if n0 < lo_bound or n2 > hi_bound:
                continue
            if tpl == (0, 4, 8) and (n2 - n0) != 14:
                continue
            ivs = (n1 - n0, n2 - n1, n2 - n0)
            if any(iv < 3 or iv in (6, 11, 13) for iv in ivs):
                continue
            candidates.add((n0, n1, n2))

    if not candidates:
        for oct_s in (1, 2):
            notes = tuple(
                sorted(
                    scale_note(root_midi, scale, degree + step, octave_shift=oct_s)
                    for step in (0, 2, 4)
                )
            )
            if notes[0] >= 48 - min_semi:
                candidates.add(notes)
                break

    return sorted(candidates)


def build_chords(
    rng: random.Random,
    root_midi: int,
    scale_name: str,
    scale: list[int],
    bpm: int,
    min_semi: int,
) -> tuple[str, str, str, int, float, float]:
    prog_name, degrees = rng.choice(PROGRESSIONS_BY_SCALE[scale_name])

    if bpm <= 72:
        dur_choices = (
            (6.0, 6.0, 6.0, 6.0),
            (8.0, 8.0, 8.0, 8.0),
            (6.0, 6.0, 8.0, 8.0),
        )
    elif bpm <= 90:
        dur_choices = (
            (8.0, 8.0, 8.0, 8.0),
            (8.0, 8.0, 12.0, 12.0),
        )
    else:
        dur_choices = (
            (8.0, 8.0, 12.0, 12.0),
            (12.0, 12.0, 12.0, 12.0),
        )
    dur_pat = rng.choice(dur_choices)

    voiced_chords: list[tuple[int, int, int]] = []
    target_center = root_midi + 24
    for deg in degrees:
        cands = valid_chord_voicings(root_midi, scale, deg, min_semi)
        if not voiced_chords:
            scored = sorted(
                cands,
                key=lambda ch: (
                    abs((sum(ch) / 3.0) - target_center)
                    - (0.25 * (ch[2] - ch[0]))
                    + rng.uniform(-1.8, 1.8)
                ),
            )
            pick = scored[0]
        else:
            prev = voiced_chords[-1]
            scored = sorted(
                cands,
                key=lambda ch: (
                    sum(abs(a - b) for a, b in zip(prev, ch))
                    - (0.18 * (ch[2] - ch[0]))
                    + rng.uniform(-1.5, 1.5)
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

    min_chord_sec = min(dur_pat) * (60.0 / bpm)
    c_attack = max(1.0, min(3.0, min_chord_sec * rng.uniform(0.28, 0.37)))
    c_release = max(1.8, min(5.0, min_chord_sec * rng.uniform(0.44, 0.58)))

    return prog_name, progression_str, durs_str, cycle_beats, c_attack, c_release


def build_motif(
    rng: random.Random,
    root_midi: int,
    scale: list[int],
    bpm: int,
    style_pref: str,
) -> tuple[str, str, str, str, float, str]:
    if style_pref == "arp":
        pat_name, degrees, dur_opts = rng.choice(ARP_PATTERNS)
        safe_durs = tuple(d for d in dur_opts if (d * 60.0 / bpm) >= 0.34)
        if not safe_durs:
            safe_durs = (0.75,) if (0.75 * 60.0 / bpm) >= 0.34 else (1.0,)
        step_dur = rng.choice(safe_durs)
        durs_list = [step_dur] * len(degrees)
        style = "arp"
    else:
        pat_name, degrees, dur_seq_opts = rng.choice(MOTIF_PATTERNS)
        durs_list = list(rng.choice(dur_seq_opts))
        style = "motif"

    oct_shift = 2
    notes: list[str] = []
    for deg in degrees:
        if deg is None:
            notes.append("Rest()")
        else:
            note = scale_note(root_midi, scale, deg, octave_shift=oct_shift)
            notes.append(str(note))

    durs_fmt = [fmt(d, 2) if (d * 100) % 10 != 0 else fmt(d, 1) for d in durs_list]

    avg_step_sec = (sum(durs_list) / len(durs_list)) * (60.0 / bpm)
    if style == "arp":
        release = max(1.3, min(2.8, avg_step_sec * 3.4))
        voice = r"\bell"
    else:
        release = max(2.8, min(5.4, avg_step_sec * 2.2))
        voice = r"\bell" if rng.random() < 0.72 else r"\swell"

    return (
        pat_name,
        "[" + ", ".join(notes) + "]",
        "[" + ", ".join(durs_fmt) + "]",
        voice,
        release,
        style,
    )


def format_layer_line(
    rng: random.Random,
    layer: str,
    root: float,
    level_scale: float,
    include_chords: bool,
    min_semi: int,
) -> str:
    """Format one layer call using exact harmonic ratios of root (never microtonally clamped)."""
    min_shift_ratio = 2.0 ** (min_semi / 12.0)

    if layer == "void":
        if root >= 96.0 and (root * 0.5 * min_shift_ratio) >= 35.0 and rng.random() < 0.35:
            freq = root * 0.5
        else:
            freq = root
        warmth = rng.uniform(0.24, 0.58)
        level = rng.uniform(0.16, 0.26) * level_scale
        return f"~void.value(freq: {fmt(freq)}, warmth: {fmt(warmth)}, level: {fmt(level)});"

    if layer == "abyss":
        freq = root
        metal = rng.uniform(0.20, 0.56)
        depth = rng.uniform(0.28, 0.68)
        level = rng.uniform(0.15, 0.24) * level_scale
        return (
            f"~abyss.value(freq: {fmt(freq)}, metal: {fmt(metal)}, "
            f"depth: {fmt(depth)}, level: {fmt(level)});"
        )

    if layer == "pulse":
        freq = root
        rate = rng.uniform(0.05, 0.15)
        depth = rng.uniform(0.26, 0.56)
        level = rng.uniform(0.14, 0.23) * level_scale
        return (
            f"~pulse.value(freq: {fmt(freq)}, rate: {fmt(rate)}, "
            f"depth: {fmt(depth)}, level: {fmt(level)});"
        )

    if layer == "nebula":
        freq = root * 2.0
        drift = rng.uniform(0.24, 0.62)
        brightness = rng.uniform(0.30, 0.68)
        mid_atten = 0.80 if include_chords else 1.0
        level = rng.uniform(0.15, 0.24) * level_scale * mid_atten
        return (
            f"~nebula.value(freq: {fmt(freq)}, drift: {fmt(drift)}, "
            f"brightness: {fmt(brightness)}, level: {fmt(level)});"
        )

    if layer == "choir":
        freq = root * 2.0
        vowel = rng.uniform(0.26, 0.80)
        drift = rng.uniform(0.22, 0.58)
        mid_atten = 0.78 if include_chords else 1.0
        level = rng.uniform(0.11, 0.18) * level_scale * mid_atten
        return (
            f"~choir.value(freq: {fmt(freq)}, vowel: {fmt(vowel)}, "
            f"drift: {fmt(drift)}, level: {fmt(level)});"
        )

    if layer == "solarWind":
        tone = rng.uniform(0.32, 0.78)
        gust = rng.uniform(0.18, 0.54)
        level = rng.uniform(0.09, 0.16) * level_scale
        return f"~solarWind.value(tone: {fmt(tone)}, gust: {fmt(gust)}, level: {fmt(level)});"

    if layer == "comet":
        mults = (2.0, 4.0) if root >= 80.0 else (4.0,)
        freq = root * rng.choice(mults)
        speed = rng.uniform(0.06, 0.30)
        tail = rng.uniform(0.42, 0.86)
        level = rng.uniform(0.09, 0.16) * level_scale
        return (
            f"~comet.value(freq: {fmt(freq)}, speed: {fmt(speed)}, "
            f"tail: {fmt(tail)}, level: {fmt(level)});"
        )

    if layer == "shimmer":
        mults = (4.0, 8.0) if root <= 83.0 else (4.0,)
        freq = root * rng.choice(mults)
        density = rng.uniform(0.26, 0.64)
        level = rng.uniform(0.10, 0.18) * level_scale
        return f"~shimmer.value(freq: {fmt(freq)}, density: {fmt(density)}, level: {fmt(level)});"

    if layer == "ice":
        mults = (4.0, 8.0) if root <= 88.0 else (4.0,)
        freq = root * rng.choice(mults)
        frost = rng.uniform(0.22, 0.60)
        drift = rng.uniform(0.20, 0.56)
        level = rng.uniform(0.09, 0.16) * level_scale
        return (
            f"~ice.value(freq: {fmt(freq)}, frost: {fmt(frost)}, "
            f"drift: {fmt(drift)}, level: {fmt(level)});"
        )

    mults = (4.0, 8.0) if root <= 92.0 else (4.0,)
    freq = root * rng.choice(mults)
    rate = rng.uniform(0.16, 0.58)
    decay = rng.uniform(0.34, 0.82)
    level = rng.uniform(0.10, 0.18) * level_scale
    return (
        f"~pulsar.value(freq: {fmt(freq)}, rate: {fmt(rate)}, "
        f"decay: {fmt(decay)}, level: {fmt(level)});"
    )


def generate_patch(seed: str, mood: str | None = None) -> str:
    rng = random.Random(str(seed))

    mood_name = pick_mood(rng, mood)

    # Musical root MIDI (C2=36 .. A2=45, ~65.4-110.0 Hz)
    root_midi = rng.randint(36, 45)
    root = midi_to_hz(root_midi)
    root_name = NOTE_NAMES[root_midi % 12]
    scale_name = rng.choice(tuple(SCALES.keys()))
    scale = SCALES[scale_name]

    # Couple BPM, reverb character, movement mix, block arcs & energy arcs to mood archetype
    if mood_name == "orbital":
        bpm = rng.randint(66, 94)
        size = rng.uniform(0.76, 0.87)
        damp = rng.uniform(0.26, 0.42)
        mix = rng.uniform(0.50, 0.65)
        width = rng.uniform(0.94, 1.18)
        roll = rng.random()
        include_chords = roll < 0.76
        include_motif = True
        style_pref = "arp"
        arc_pool = ("drop_fourth", "fifth_descent", "subdominant_wave", "octave_depth")
        energy_pool = ("orbital_wave", "bloom_valley", "horizon_tide")
        follow_bass_prob = 0.85
    elif mood_name == "cathedral":
        bpm = rng.randint(58, 76)
        size = rng.uniform(0.85, 0.93)
        damp = rng.uniform(0.18, 0.32)
        mix = rng.uniform(0.64, 0.76)
        width = rng.uniform(1.00, 1.26)
        roll = rng.random()
        include_chords = True
        include_motif = roll < 0.75
        style_pref = "motif"
        arc_pool = ("drop_fourth", "fifth_descent", "subdominant_wave", "stepwise_drift")
        energy_pool = ("cathedral_breath", "bloom_valley", "tidal_swell")
        follow_bass_prob = 0.88
    elif mood_name == "starlight":
        bpm = rng.randint(60, 84)
        size = rng.uniform(0.84, 0.93)
        damp = rng.uniform(0.16, 0.30)
        mix = rng.uniform(0.62, 0.75)
        width = rng.uniform(1.02, 1.28)
        roll = rng.random()
        include_chords = roll < 0.84
        include_motif = roll < 0.70 or roll >= 0.84
        style_pref = "arp" if rng.random() < 0.30 else "motif"
        arc_pool = ("octave_depth", "drop_fourth", "steady_horizon", "stepwise_drift")
        energy_pool = ("bloom_valley", "horizon_tide", "tidal_swell")
        follow_bass_prob = 0.82
    elif mood_name == "monolith":
        bpm = rng.randint(52, 66)
        size = rng.uniform(0.88, 0.95)
        damp = rng.uniform(0.25, 0.42)
        mix = rng.uniform(0.68, 0.80)
        width = rng.uniform(0.96, 1.22)
        roll = rng.random()
        include_chords = 0.35 <= roll < 0.75
        include_motif = roll >= 0.75
        style_pref = "motif"
        arc_pool = ("steady_horizon", "drop_fourth", "fifth_descent")
        energy_pool = ("deep_emergence", "tidal_swell", "cathedral_breath")
        follow_bass_prob = 0.60
    else:  # drift
        bpm = rng.randint(54, 70)
        size = rng.uniform(0.86, 0.94)
        damp = rng.uniform(0.20, 0.36)
        mix = rng.uniform(0.66, 0.78)
        width = rng.uniform(0.98, 1.24)
        roll = rng.random()
        include_chords = roll < 0.88
        include_motif = roll < 0.65 or roll >= 0.88
        style_pref = "motif"
        arc_pool = ("steady_horizon", "octave_depth", "drop_fourth", "stepwise_drift")
        energy_pool = ("tidal_swell", "deep_emergence", "horizon_tide")
        follow_bass_prob = 0.78

    arc_name = rng.choice(arc_pool)
    semis, motif_octs = BLOCK_ARCS[arc_name]
    min_semi = min(semis)

    energy_name = rng.choice(energy_pool)
    energy_vals, arc_glide = ARC_SHAPES[energy_name]
    energy_str = "[" + ", ".join(fmt(e) for e in energy_vals) + "]"

    # Always shift drone layers when blocks transpose semitones so drones & chords never clash across keys
    shift_layers = "true" if any(s != 0 for s in semis) else "false"

    chosen, companion_layers = pick_balanced_layers(rng, mood_name)

    active_weight = len(chosen) + (0.85 if include_chords else 0.0) + (0.45 if include_motif else 0.0)
    level_scale = min(1.0, 3.6 / max(2.0, active_weight))

    layer_lines = [
        format_layer_line(rng, layer, root, level_scale, include_chords, min_semi)
        for layer in chosen
    ]
    for comp in companion_layers:
        layer_lines.append(
            "// " + format_layer_line(rng, comp, root, level_scale, include_chords, min_semi)
        )

    prog_name, prog_str, cdurs_str, chord_cycle_beats, c_attack, c_release = build_chords(
        rng, root_midi, scale_name, scale, bpm, min_semi
    )
    c_level = rng.uniform(0.065, 0.095)
    c_tone = rng.uniform(0.36, 0.66)
    follow_bass = "true" if rng.random() < follow_bass_prob else "false"
    chords_block = [
        "~chords.value(",
        f"    progression: {prog_str},",
        f"    durs: {cdurs_str},",
        (
            f"    level: {fmt(c_level)}, tone: {fmt(c_tone)}, "
            f"attack: {fmt(c_attack, 1)}, release: {fmt(c_release, 1)}, followBass: {follow_bass}"
        ),
        ");",
    ]

    pat_name, notes_str, mdurs_str, voice, m_release, m_style = build_motif(
        rng, root_midi, scale, bpm, style_pref
    )
    m_tone = rng.uniform(0.34, 0.68)
    m_level = rng.uniform(0.09, 0.135) if m_style == "arp" else rng.uniform(0.11, 0.16)
    m_pan = rng.uniform(0.38, 0.74)
    follow_chords = "true" if rng.random() < 0.85 else "false"
    motif_block = [
        "~motif.value(",
        f"    notes: {notes_str},",
        f"    durs: {mdurs_str},",
        (
            f"    voice: {voice}, release: {fmt(m_release, 1)}, level: {fmt(m_level)}, "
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
        detail_parts.append(f"chords: {prog_name}")
        seq_lines.extend(chords_block)
    else:
        detail_parts.append(f"chords: off ({prog_name} ready below)")
        seq_lines.extend("// " + line for line in chords_block)

    if include_motif:
        detail_parts.append(f"pattern: {pat_name}")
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
        f"{scale_note(root_midi, scale, deg, octave_shift=2)}({NOTE_NAMES[scale_note(root_midi, scale, deg, octave_shift=2) % 12]})"
        for deg in range(len(scale))
    )

    header = [
        "// Random Space Preset — " + " | ".join(meta_parts),
        "// Structure — " + " | ".join(detail_parts),
        f"// Scale MIDI ({root_name} {scale_name}): {scale_ref} | root: {fmt(root)} Hz",
        f"// Replay: ./random.sh {seed}   | Save: ./random.sh {seed} --save   | Edit: ./random.sh {seed} --edit",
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
    parser = argparse.ArgumentParser(
        description="Generate a seeded, band-balanced random space preset (.scd)."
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
    args = parser.parse_args()

    seed = (
        args.seed
        if args.seed is not None
        else str(secrets.randbelow(900000) + 100000)
    )
    sys.stdout.write(generate_patch(seed, mood=args.mood))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
