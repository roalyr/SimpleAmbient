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
- Macro arrangement & timbral breathing (~arc + dynamics smoothness) and Shift Target (~blocks)
- Chord-following bass (followBass) and chord-aware motif voice leading (followChords)
- Strict frequency-band balance (at most 1 active layer per band)
- Pure tonic-anchored harmonic frequencies with zero out-of-key Hz clamping
- Mode-aware anhemitonic pentatonic arpeggios & breathing motifs with phrase rests
- Aligned macro block arcs (never cuts mid-chord or leaves drones clashing across keys)
- Unified seed-deterministic sub-RNG architecture shared 1:1 with space/tui_state.py
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import random
import secrets
import sys

_SPACE_DIR = str(Path(__file__).resolve().parent)
if _SPACE_DIR not in sys.path:
    sys.path.insert(0, _SPACE_DIR)

from library import (  # noqa: E402, F401
    AIR_BAND,
    ALL_MOODS,
    ALL_MOTIF_VOICES,
    ARC_SHAPES,
    ARP_MOTIF_VOICES,
    ARP_PATTERNS,
    BLOCK_ARCS,
    CADENCE_MOODS,
    CHORD_VOICE_MOODS,
    CHORD_VOICES,
    DARK_MOTIF_VOICES,
    DYNAMICS_SMOOTHNESS,
    DYNAMICS_SMOOTHNESS_MULT,
    HIGH_BAND,
    KEY_SHIFT_TARGETS,
    LAYER_MOODS,
    LAYER_NAMES,
    LOW_BAND,
    MAJOR_SCALES,
    MID_BAND,
    MINOR_SCALES,
    MOOD_DESCRIPTIONS,
    MOOD_NAMES,
    MOOD_WEIGHTS,
    MOTIF_PATTERNS,
    MOTIF_VOICE_TAGS,
    NOTE_NAMES,
    PENTATONIC_MAJOR,
    PENTATONIC_MINOR,
    PROGRESSIONS_BY_SCALE,
    REGISTER_MOODS,
    SCALE_MOODS,
    SCALES,
    SLOW_MOTIF_VOICES,
    VOICING_TEMPLATES,
    arp_patterns_for_mood,
    block_arcs_for_mood,
    cadences_for_mood,
    chord_voices_for_mood,
    energy_arcs_for_mood,
    layers_for_mood,
    motif_patterns_for_mood,
    motif_voices_for_mood,
    progressions_for_mood,
    registers_for_mood,
    scales_for_mood,
)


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
    # Always draw one value from rng so auto and explicit mood reloads share the exact same RNG stream
    roll = rng.random()
    if requested and requested != "auto":
        if requested not in MOOD_NAMES:
            raise ValueError(
                f"Unknown mood '{requested}'. Choose from: {', '.join(('auto',) + MOOD_NAMES)}"
            )
        return requested
    acc = 0.0
    for name, weight in MOOD_WEIGHTS:
        acc += weight
        if roll < acc:
            return name
    return MOOD_NAMES[-1]


def pick_scale(rng: random.Random, mood: str) -> str:
    eligible = scales_for_mood(mood)
    roll = rng.random()
    if mood == "dark":
        if "phrygian" in eligible and roll < 0.58:
            return "phrygian"
        if "natural_minor" in eligible:
            return "natural_minor"
        return rng.choice(eligible)
    if mood == "monolith":
        if "phrygian" in eligible and roll < 0.32:
            return "phrygian"
        if "natural_minor" in eligible and roll < 0.68:
            return "natural_minor"
        if "dorian" in eligible:
            return "dorian"
        return rng.choice(eligible)
    if mood == "drift":
        if "phrygian" in eligible and roll < 0.12:
            return "phrygian"
        if "natural_minor" in eligible and roll < 0.32:
            return "natural_minor"
        if "dorian" in eligible and roll < 0.58:
            return "dorian"
        maj = tuple(s for s in eligible if s in MAJOR_SCALES) or eligible
        return rng.choice(maj)
    if mood == "orbital":
        if "phrygian" in eligible and roll < 0.12:
            return "phrygian"
        if "natural_minor" in eligible and roll < 0.30:
            return "natural_minor"
        if "dorian" in eligible and roll < 0.58:
            return "dorian"
        maj = tuple(s for s in eligible if s in MAJOR_SCALES) or eligible
        return rng.choice(maj)
    if mood == "cathedral":
        if "phrygian" in eligible and roll < 0.10:
            return "phrygian"
        if "natural_minor" in eligible and roll < 0.26:
            return "natural_minor"
        if "dorian" in eligible and roll < 0.50:
            return "dorian"
        maj = tuple(s for s in eligible if s in MAJOR_SCALES) or eligible
        return rng.choice(maj)
    # starlight / fallback
    if "dorian" in eligible and roll < 0.20:
        return "dorian"
    if "natural_minor" in eligible and roll < 0.30:
        return "natural_minor"
    maj = tuple(s for s in eligible if s in MAJOR_SCALES) or eligible
    return rng.choice(maj)


def pick_dynamics_smoothness(rng: random.Random, mood: str) -> str:
    roll = rng.random()
    if mood in ("dark", "monolith", "drift"):
        if roll < 0.45:
            return "standard"
        if roll < 0.80:
            return "smooth"
        return "ultra"
    if mood in ("cathedral", "starlight"):
        if roll < 0.60:
            return "standard"
        if roll < 0.88:
            return "smooth"
        return "ultra"
    # orbital
    if roll < 0.78:
        return "standard"
    if roll < 0.96:
        return "smooth"
    return "ultra"


def pick_key_shift_target(
    rng: random.Random,
    semis: tuple[int, ...],
    include_chords: bool,
    include_motif: bool,
    follow_chords: bool,
) -> str:
    roll = rng.random()
    if any(s != 0 for s in semis) and include_chords and include_motif and follow_chords:
        if roll < 0.70:
            return "both"
        if roll < 0.86:
            return "chords"
        return "motif"
    return "both"


def chord_voice_level_mult(chord_voice: str) -> float:
    if chord_voice == "brass":
        return 1.12
    if chord_voice == "glass":
        return 0.92
    return 1.00


def sample_motif_level(
    rng: random.Random, motif_voice: str, motif_style: str, level_scale: float
) -> float:
    raw_v = motif_voice.lstrip("\\")
    if raw_v in ("swell", "glass", "brass", "organ"):
        m_level = rng.uniform(0.088, 0.122)
    elif raw_v == "flute":
        m_level = rng.uniform(0.095, 0.128)
    elif raw_v in ("pluck", "keys"):
        m_level = rng.uniform(0.098, 0.138) if motif_style == "arp" else rng.uniform(0.108, 0.148)
    else:  # bell, marimba
        m_level = rng.uniform(0.108, 0.148) if motif_style == "arp" else rng.uniform(0.122, 0.165)
    return m_level * max(0.88, level_scale)


def compute_block_beats(bpm: int, include_chords: bool, chord_cycle_beats: int) -> int:
    if include_chords and chord_cycle_beats > 0:
        step = chord_cycle_beats
        block_beats = step
        while (block_beats * 60.0 / bpm) < 16.0:
            block_beats += step
        return block_beats
    block_beats = 24
    while (block_beats * 60.0 / bpm) < 16.0:
        block_beats += 8
    return block_beats


def format_macro_lines(
    arc_name: str,
    key_shift_target: str,
    energy_name: str,
    dynamics_smoothness: str,
    bpm: int,
    include_chords: bool,
    chord_cycle_beats: int,
) -> tuple[str, str, int]:
    semis, motif_octs, _arc_moods = BLOCK_ARCS[arc_name]
    energy_vals, arc_glide, _energy_moods = ARC_SHAPES[energy_name]
    shift_chords = key_shift_target in ("both", "chords")
    shift_motif = key_shift_target in ("both", "motif")
    shift_layers = "true" if (shift_chords and any(s != 0 for s in semis)) else "false"
    block_beats = compute_block_beats(bpm, include_chords, chord_cycle_beats)
    semis_str = "[" + ", ".join(str(x) for x in semis) + "]"
    octs_str = "[" + ", ".join(str(x) for x in motif_octs) + "]"
    energy_str = "[" + ", ".join(fmt(e) for e in energy_vals) + "]"
    if key_shift_target != "both":
        sc_str = "true" if shift_chords else "false"
        sm_str = "true" if shift_motif else "false"
        blocks_line = (
            "~blocks.value(\n"
            f"    semis: {semis_str}, motifOcts: {octs_str},\n"
            f"    blockBeats: {block_beats}, shiftLayers: {shift_layers}, "
            f"shiftChords: {sc_str}, shiftMotif: {sm_str}\n"
            ");"
        )
    else:
        blocks_line = (
            f"~blocks.value(semis: {semis_str}, motifOcts: {octs_str}, "
            f"blockBeats: {block_beats}, shiftLayers: {shift_layers});"
        )
    eff_glide = min(60.0, arc_glide * DYNAMICS_SMOOTHNESS_MULT.get(dynamics_smoothness, 1.0))
    arc_line = f"~arc.value(energy: {energy_str}, glide: {fmt(eff_glide, 1)});"
    return blocks_line, arc_line, block_beats


def pick_balanced_layers(
    rng: random.Random, mood: str, scale_name: str
) -> tuple[list[str], list[str]]:
    """Select 2-4 active layers (max 1 per band) plus 1 unused companion band layer."""
    hi_exclude = ("shimmer",) if scale_name == "phrygian" else ()
    low_pool = layers_for_mood("LOW", mood)
    mid_pool = layers_for_mood("MID", mood)
    air_pool = layers_for_mood("AIR", mood)
    high_pool = layers_for_mood("HI", mood, exclude=hi_exclude)

    if mood == "dark":
        p_mid, p_air, p_high = 0.85, 0.82, 0.28
    elif mood == "monolith":
        p_mid, p_air, p_high = 0.88, 0.78, 0.42
    elif mood == "orbital":
        p_mid, p_air, p_high = 0.72, 0.55, 0.60
    elif mood == "cathedral":
        p_mid, p_air, p_high = 1.0, 0.48, 0.76
    elif mood == "starlight":
        p_mid, p_air, p_high = 0.68, 0.82, 1.0
    else:  # drift
        p_mid, p_air, p_high = 0.82, 0.70, 0.64

    chosen: list[str] = [rng.choice(low_pool)]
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
    mood_name: str | None = None,
) -> tuple[str, str, str, int, float, float]:
    progs = PROGRESSIONS_BY_SCALE[scale_name]
    if prog_index is None:
        pool = progressions_for_mood(scale_name, mood_name) if mood_name else progs
        prog_name, degrees, _moods = rng.choice(pool)
    else:
        prog_name, degrees, _moods = progs[prog_index % len(progs)]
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


def available_motifs_for_scale(
    scale_name: str,
) -> tuple[tuple[str, tuple[int | None, ...], tuple[tuple[float, ...], ...], bool, tuple[str, ...]], ...]:
    return (
        tuple(p for p in MOTIF_PATTERNS if not p[3])
        if scale_name == "phrygian"
        else MOTIF_PATTERNS
    )


def build_motif(
    rng: random.Random,
    tonal_root_midi: int,
    scale_name: str,
    scale: list[int],
    bpm: int,
    style_pref: str,
    chord_voice: str,
    mood_name: str,
    min_motif_oct: int = 0,
    pat_index: int | None = None,
    voice_override: str | None = None,
    min_motif_semi: int = 0,
) -> tuple[str, str, str, str, float, str, int]:
    penta = PENTATONIC_MAJOR if scale_name in MAJOR_SCALES else PENTATONIC_MINOR

    if style_pref == "arp":
        if pat_index is None:
            pat_name, slots, dur_opts, _moods = rng.choice(arp_patterns_for_mood(mood_name))
        else:
            pat_name, slots, dur_opts, _moods = ARP_PATTERNS[pat_index % len(ARP_PATTERNS)]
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
        voice_pool = motif_voices_for_mood(mood_name, "arp", exclude=(chord_voice,))
    else:
        avail_motifs = available_motifs_for_scale(scale_name)
        if pat_index is None:
            pat_name, slots, dur_seq_opts, direct_degrees, _moods = rng.choice(
                motif_patterns_for_mood(mood_name, scale_name)
            )
        else:
            pat_name, slots, dur_seq_opts, direct_degrees, _moods = avail_motifs[
                pat_index % len(avail_motifs)
            ]
        durs_list = list(rng.choice(dur_seq_opts))
        style = "motif"

        # Allow dark baritone/cello motif octave (oct_shift=1) when shifted floor stays well above 55 Hz
        baritone_prob = 0.68 if mood_name == "dark" else (0.45 if mood_name == "monolith" else 0.0)
        baritone_roll = rng.random()
        if (
            min_motif_oct == 0
            and (tonal_root_midi + 12 + min_motif_semi) >= 40
            and baritone_prob > 0.0
            and baritone_roll < baritone_prob
        ):
            oct_shift = 1
        else:
            oct_shift = 2

        # Keep flute out of baritone oct_shift=1 so notes never touch space_flute's 110 Hz floor
        exclude_v = (chord_voice, "flute") if oct_shift == 1 else (chord_voice,)
        voice_pool = motif_voices_for_mood(mood_name, "motif", exclude=exclude_v)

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
    mid_scale = max(0.80, level_scale) * (0.92 if include_chords else 1.0)
    upper_scale = max(0.78, level_scale)

    if layer == "void":
        sub_prob = 0.72 if mood_name == "dark" else (0.50 if mood_name == "monolith" else 0.35)
        sub_floor = 32.0 if is_dark else 35.0
        if root >= 72.0 and (root * 0.5 * min_shift_ratio) >= sub_floor and rng.random() < sub_prob:
            freq = root * 0.5
        else:
            freq = root
        warmth = rng.uniform(0.08, 0.34) if is_dark else rng.uniform(0.24, 0.58)
        level = rng.uniform(0.16, 0.25) * low_scale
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
        level = rng.uniform(0.18, 0.26) * mid_scale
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
        level = rng.uniform(0.18, 0.26) * mid_scale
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
        level = rng.uniform(0.11, 0.18) * upper_scale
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


@dataclass
class SeedScene:
    seed: str
    mood: str
    scale_name: str
    root_midi: int
    tonal_root_midi: int
    root_hz: float
    root_name: str
    bpm: int
    space_size: float
    space_damp: float
    space_mix: float
    space_width: float
    arc_name: str
    key_shift_target: str
    energy_name: str
    dynamics_smoothness: str
    level_scale: float
    chosen_layers: list[str]
    companion_layers: list[str]
    layer_calls: dict[str, str]
    include_chords: bool
    chord_prog_idx: int
    chord_prog_name: str
    chord_voice: str
    chord_register: str
    chord_cadence: str
    chord_level: float
    chord_tone: float
    follow_bass: bool
    chords_block: list[str]
    chord_cycle_beats: int
    include_motif: bool
    motif_style: str
    motif_pat_name: str
    motif_voice: str
    motif_level: float
    motif_tone: float
    motif_pan: float
    follow_chords: bool
    motif_oct_shift: int
    motif_block: list[str]
    blocks_line: str
    arc_line: str
    block_beats: int


def build_seed_scene(
    seed: str,
    mood: str | None = None,
    chord_variant: int = 0,
    motif_variant: int = 0,
) -> SeedScene:
    seed_s = str(seed)
    rng = random.Random(seed_s)

    mood_name = pick_mood(rng, mood)
    scale_name = pick_scale(rng, mood_name)
    scale = SCALES[scale_name]
    is_dark = mood_name in ("dark", "monolith")

    # Couple BPM, root register, reverb, movement density, voices & arcs to mood archetype
    if mood_name == "dark":
        root_midi = rng.randint(31, 41)  # G1=49.0 Hz .. F2=87.3 Hz
        bpm = rng.randint(38, 58)
        size = round(rng.uniform(0.88, 0.97), 2)
        damp = round(rng.uniform(0.46, 0.74), 2)
        mix = round(rng.uniform(0.68, 0.84), 2)
        width = round(rng.uniform(0.88, 1.16), 2)
        roll = rng.random()
        # 36% pure subterranean dronescape, 32% slow dark chords, 16% lonely motif/arp, 16% both
        include_chords = 0.36 <= roll < 0.84
        include_motif = roll >= 0.68
        style_pref = "arp" if rng.random() < 0.15 else "motif"
        follow_bass_prob = 0.65
    elif mood_name == "monolith":
        root_midi = rng.randint(32, 43)  # G#1=51.9 Hz .. G2=98.0 Hz
        bpm = rng.randint(44, 62)
        size = round(rng.uniform(0.88, 0.96), 2)
        damp = round(rng.uniform(0.34, 0.62), 2)
        mix = round(rng.uniform(0.68, 0.82), 2)
        width = round(rng.uniform(0.94, 1.22), 2)
        roll = rng.random()
        # 34% pure monumental drone, 36% slow chords, 16% sparse motif/arp, 14% both
        include_chords = 0.34 <= roll < 0.84
        include_motif = roll >= 0.70
        style_pref = "arp" if rng.random() < 0.16 else "motif"
        follow_bass_prob = 0.64
    elif mood_name == "orbital":
        root_midi = rng.randint(36, 45)
        bpm = rng.randint(66, 94)
        size = round(rng.uniform(0.76, 0.87), 2)
        damp = round(rng.uniform(0.26, 0.46), 2)
        mix = round(rng.uniform(0.50, 0.65), 2)
        width = round(rng.uniform(0.94, 1.18), 2)
        roll = rng.random()
        include_chords = roll < 0.72
        include_motif = True
        style_pref = "arp" if rng.random() < 0.82 else "motif"
        follow_bass_prob = 0.85
    elif mood_name == "cathedral":
        root_midi = rng.randint(36, 45)
        bpm = rng.randint(56, 76)
        size = round(rng.uniform(0.85, 0.94), 2)
        damp = round(rng.uniform(0.18, 0.36), 2)
        mix = round(rng.uniform(0.64, 0.76), 2)
        width = round(rng.uniform(1.00, 1.26), 2)
        roll = rng.random()
        include_chords = roll < 0.92
        include_motif = roll < 0.66 or roll >= 0.92
        style_pref = "arp" if rng.random() < 0.18 else "motif"
        follow_bass_prob = 0.88
    elif mood_name == "starlight":
        root_midi = rng.randint(36, 45)
        bpm = rng.randint(60, 84)
        size = round(rng.uniform(0.84, 0.93), 2)
        damp = round(rng.uniform(0.16, 0.30), 2)
        mix = round(rng.uniform(0.62, 0.75), 2)
        width = round(rng.uniform(1.02, 1.28), 2)
        roll = rng.random()
        include_chords = roll < 0.82
        include_motif = roll < 0.64 or roll >= 0.82
        style_pref = "arp" if rng.random() < 0.38 else "motif"
        follow_bass_prob = 0.82
    else:  # drift
        root_midi = rng.randint(35, 45)
        bpm = rng.randint(50, 70)
        size = round(rng.uniform(0.86, 0.94), 2)
        damp = round(rng.uniform(0.20, 0.44), 2)
        mix = round(rng.uniform(0.66, 0.78), 2)
        width = round(rng.uniform(0.98, 1.24), 2)
        roll = rng.random()
        # 12% pure drone, 28% chords only, 14% motif/arp only, 46% chords + motif/arp
        include_chords = 0.12 <= roll < 0.86
        include_motif = roll >= 0.40
        style_pref = "arp" if rng.random() < 0.22 else "motif"
        follow_bass_prob = 0.78

    arc_pool = block_arcs_for_mood(mood_name, scale_name)
    energy_pool = energy_arcs_for_mood(mood_name)
    chord_voice_pool = chord_voices_for_mood(mood_name)
    chord_reg_pool = registers_for_mood(mood_name)
    cadence_pool = cadences_for_mood(mood_name)

    root = midi_to_hz(root_midi)
    root_name = NOTE_NAMES[root_midi % 12]
    tonal_root_midi = root_midi + 12 if root_midi < 35 else root_midi

    chord_voice = rng.choice(chord_voice_pool)
    chord_register = rng.choice(chord_reg_pool)
    cadence_style = rng.choice(cadence_pool)

    arc_name = rng.choice(arc_pool)
    semis, motif_octs, _arc_moods = BLOCK_ARCS[arc_name]
    min_semi = min(semis)
    min_motif_oct = min(motif_octs)

    energy_name = rng.choice(energy_pool)
    dynamics_smoothness = pick_dynamics_smoothness(rng, mood_name)

    chosen, companion_layers = pick_balanced_layers(rng, mood_name, scale_name)
    active_weight = len(chosen) + (0.80 if include_chords else 0.0) + (0.40 if include_motif else 0.0)
    level_scale = min(1.0, 3.8 / max(2.0, active_weight))

    # Pick base progression & motif pattern/voice from scene rng
    all_progs = PROGRESSIONS_BY_SCALE[scale_name]
    all_prog_names = [p[0] for p in all_progs]
    mood_progs = progressions_for_mood(scale_name, mood_name)
    picked_prog_name = rng.choice(mood_progs)[0]
    chord_prog_idx = all_prog_names.index(picked_prog_name)

    c_level = round(
        rng.uniform(0.065, 0.092) * chord_voice_level_mult(chord_voice) * max(0.86, level_scale),
        2,
    )
    c_tone = round(rng.uniform(0.16, 0.42) if is_dark else rng.uniform(0.36, 0.66), 2)
    follow_bass = rng.random() < follow_bass_prob

    avail_motifs = available_motifs_for_scale(scale_name)
    avail_motif_names = [p[0] for p in avail_motifs]
    arp_names_list = [p[0] for p in ARP_PATTERNS]

    if style_pref == "arp":
        pat_name = rng.choice(arp_patterns_for_mood(mood_name))[0]
        base_pat_idx = arp_names_list.index(pat_name)
        m_voice_pool = motif_voices_for_mood(mood_name, "arp", exclude=(chord_voice,))
    else:
        pat_name = rng.choice(motif_patterns_for_mood(mood_name, scale_name))[0]
        base_pat_idx = avail_motif_names.index(pat_name)
        m_voice_pool = motif_voices_for_mood(mood_name, "motif", exclude=(chord_voice,))

    motif_voice_name = rng.choice(m_voice_pool)
    m_tone = round(rng.uniform(0.14, 0.40) if is_dark else rng.uniform(0.34, 0.68), 2)
    m_level = round(sample_motif_level(rng, motif_voice_name, style_pref, level_scale), 2)
    m_pan = round(rng.uniform(0.38, 0.74), 2)
    follow_chords = rng.random() < 0.85

    key_shift_target = pick_key_shift_target(
        rng, semis, include_chords, include_motif, follow_chords
    )

    # Apply optional deterministic [c] / [a] variants without perturbing scene parameters
    if chord_variant > 0:
        cv_rng = random.Random(f"{seed_s}:chord_meta:{chord_variant}")
        include_chords = True
        c_voice_pool = tuple(
            v for v in chord_voice_pool if not (include_motif and v == motif_voice_name)
        ) or chord_voice_pool
        chord_voice = cv_rng.choice(c_voice_pool)
        chord_register = cv_rng.choice(chord_reg_pool)
        cadence_style = cv_rng.choice(cadence_pool)
        chord_prog_idx = (chord_prog_idx + chord_variant) % len(all_prog_names)
        c_level = round(
            cv_rng.uniform(0.065, 0.092) * chord_voice_level_mult(chord_voice) * max(0.86, level_scale),
            2,
        )
        c_tone = round(cv_rng.uniform(0.16, 0.42) if is_dark else cv_rng.uniform(0.36, 0.66), 2)
        follow_bass = cv_rng.random() < follow_bass_prob

    if motif_variant > 0:
        mv_rng = random.Random(f"{seed_s}:motif_meta:{motif_variant}")
        include_motif = True
        if mood_name == "orbital":
            style_pref = "arp" if mv_rng.random() < 0.80 else "motif"
        elif mood_name in ("dark", "monolith"):
            style_pref = "motif" if mv_rng.random() < 0.75 else "arp"
        else:
            style_pref = "motif" if mv_rng.random() < 0.55 else "arp"
        base_pat_idx = base_pat_idx + motif_variant
        v_pool = motif_voices_for_mood(mood_name, style_pref, exclude=(chord_voice,))
        motif_voice_name = mv_rng.choice(v_pool)
        m_tone = round(mv_rng.uniform(0.14, 0.40) if is_dark else mv_rng.uniform(0.34, 0.68), 2)
        m_level = round(sample_motif_level(mv_rng, motif_voice_name, style_pref, level_scale), 2)
        m_pan = round(mv_rng.uniform(0.38, 0.74), 2)
        follow_chords = mv_rng.random() < 0.85

    if key_shift_target != "both" and not (include_chords and include_motif and follow_chords):
        key_shift_target = "both"

    shift_chords = key_shift_target in ("both", "chords")
    shift_motif = key_shift_target in ("both", "motif")
    eff_chord_min_semi = min_semi if shift_chords else 0
    eff_motif_min_semi = min_semi if shift_motif else 0

    # Render all 10 texture layers deterministically per (seed, layer_name)
    active_or_comp = set(chosen) | set(companion_layers)
    layer_calls: dict[str, str] = {}
    for lname in LAYER_NAMES:
        l_rng = random.Random(f"{seed_s}:layer:{lname}")
        l_scale = level_scale if lname in active_or_comp else 0.78
        layer_calls[lname] = format_layer_line(
            l_rng,
            lname,
            root,
            l_scale,
            include_chords,
            eff_chord_min_semi,
            chord_register,
            mood_name,
        )

    # Render chords deterministically from (seed, chord_variant)
    c_build_rng = random.Random(f"{seed_s}:chords:{chord_variant}")
    prog_name, prog_str, cdurs_str, chord_cycle_beats, c_attack, c_release = build_chords(
        c_build_rng,
        tonal_root_midi,
        scale_name,
        scale,
        bpm,
        eff_chord_min_semi,
        chord_register,
        cadence_style,
        chord_voice,
        prog_index=chord_prog_idx,
    )
    fb_str = "true" if follow_bass else "false"
    chords_block = [
        "~chords.value(",
        f"    progression: {prog_str},",
        f"    durs: {cdurs_str},",
        (
            f"    level: {fmt(c_level)}, tone: {fmt(c_tone)}, "
            f"attack: {fmt(c_attack, 2 if c_attack < 0.1 else 1)}, "
            f"release: {fmt(c_release, 1)}, followBass: {fb_str}, voice: \\{chord_voice}"
        ),
        ");",
    ]

    # Render motif deterministically from (seed, motif_variant)
    m_build_rng = random.Random(f"{seed_s}:motif:{motif_variant}")
    pat_name, notes_str, mdurs_str, motif_voice_sym, m_release, m_style, motif_oct_shift = build_motif(
        m_build_rng,
        tonal_root_midi,
        scale_name,
        scale,
        bpm,
        style_pref,
        chord_voice,
        mood_name,
        min_motif_oct=min_motif_oct,
        pat_index=base_pat_idx,
        voice_override=motif_voice_name,
        min_motif_semi=eff_motif_min_semi,
    )
    # If baritone oct_shift=1 occurred on flute override, build_motif automatically kept oct_shift=2;
    # if build_motif chose oct_shift=1 on a non-flute voice, motif_voice_sym matches motif_voice_name.
    fc_str = "true" if follow_chords else "false"
    motif_block = [
        "~motif.value(",
        f"    notes: {notes_str},",
        f"    durs: {mdurs_str},",
        (
            f"    voice: {motif_voice_sym}, release: {fmt(m_release, 1)}, level: {fmt(m_level)}, "
            f"tone: {fmt(m_tone)}, panSpread: {fmt(m_pan)}, followChords: {fc_str}"
        ),
        ");",
    ]

    blocks_line, arc_line, block_beats = format_macro_lines(
        arc_name,
        key_shift_target,
        energy_name,
        dynamics_smoothness,
        bpm,
        include_chords,
        chord_cycle_beats,
    )

    return SeedScene(
        seed=seed_s,
        mood=mood_name,
        scale_name=scale_name,
        root_midi=root_midi,
        tonal_root_midi=tonal_root_midi,
        root_hz=root,
        root_name=root_name,
        bpm=bpm,
        space_size=size,
        space_damp=damp,
        space_mix=mix,
        space_width=width,
        arc_name=arc_name,
        key_shift_target=key_shift_target,
        energy_name=energy_name,
        dynamics_smoothness=dynamics_smoothness,
        level_scale=level_scale,
        chosen_layers=chosen,
        companion_layers=companion_layers,
        layer_calls=layer_calls,
        include_chords=include_chords,
        chord_prog_idx=chord_prog_idx,
        chord_prog_name=prog_name,
        chord_voice=chord_voice,
        chord_register=chord_register,
        chord_cadence=cadence_style,
        chord_level=c_level,
        chord_tone=c_tone,
        follow_bass=follow_bass,
        chords_block=chords_block,
        chord_cycle_beats=chord_cycle_beats,
        include_motif=include_motif,
        motif_style=m_style,
        motif_pat_name=pat_name,
        motif_voice=motif_voice_sym.lstrip("\\"),
        motif_level=m_level,
        motif_tone=m_tone,
        motif_pan=m_pan,
        follow_chords=follow_chords,
        motif_oct_shift=motif_oct_shift,
        motif_block=motif_block,
        blocks_line=blocks_line,
        arc_line=arc_line,
        block_beats=block_beats,
    )


def generate_patch(
    seed: str,
    mood: str | None = None,
    chord_variant: int = 0,
    motif_variant: int = 0,
) -> str:
    sc = build_seed_scene(
        seed,
        mood=mood,
        chord_variant=chord_variant,
        motif_variant=motif_variant,
    )
    scale = SCALES[sc.scale_name]

    layer_lines = [sc.layer_calls[lname] for lname in sc.chosen_layers]
    for comp in sc.companion_layers:
        layer_lines.append("// " + sc.layer_calls[comp])

    seq_lines: list[str] = []
    meta_parts = [
        f"seed: {sc.seed}",
        f"mood: {sc.mood}",
        f"key: {sc.root_name} {sc.scale_name}",
        f"bpm: {sc.bpm}",
    ]
    detail_parts: list[str] = []

    if sc.include_chords:
        detail_parts.append(
            f"chords: {sc.chord_prog_name} (\\{sc.chord_voice}, {sc.chord_register}, {sc.chord_cadence})"
        )
        seq_lines.extend(sc.chords_block)
    else:
        detail_parts.append(
            f"chords: off ({sc.chord_prog_name}, \\{sc.chord_voice}, {sc.chord_register}, {sc.chord_cadence})"
        )
        seq_lines.extend("// " + line for line in sc.chords_block)

    oct_tag = ", baritone" if sc.motif_oct_shift == 1 else ""
    if sc.include_motif:
        detail_parts.append(f"pattern: {sc.motif_pat_name} (\\{sc.motif_voice}{oct_tag})")
        seq_lines.extend(sc.motif_block)
    else:
        detail_parts.append(f"pattern: off ({sc.motif_pat_name}, \\{sc.motif_voice}{oct_tag})")
        seq_lines.extend("// " + line for line in sc.motif_block)

    detail_parts.append(f"blocks: {sc.arc_name}")
    detail_parts.append(f"arc: {sc.energy_name}")

    scale_ref = " ".join(
        f"{scale_note(sc.tonal_root_midi, scale, deg, octave_shift=sc.motif_oct_shift)}"
        f"({NOTE_NAMES[scale_note(sc.tonal_root_midi, scale, deg, octave_shift=sc.motif_oct_shift) % 12]})"
        for deg in range(len(scale))
    )

    var_flags = ""
    if chord_variant > 0:
        var_flags += f" --chord-variant {chord_variant}"
    if motif_variant > 0:
        var_flags += f" --motif-variant {motif_variant}"

    header = [
        "// Random Space Preset — " + " | ".join(meta_parts),
        f"// Mood: {MOOD_DESCRIPTIONS[sc.mood]}",
        "// Structure — " + " | ".join(detail_parts),
        f"// Scale MIDI ({sc.root_name} {sc.scale_name}): {scale_ref} | root: {fmt(sc.root_hz)} Hz",
        f"// Replay: ./random.sh {sc.seed}{var_flags}   | Save: ./random.sh {sc.seed}{var_flags} --save   | Edit: ./random.sh {sc.seed}{var_flags} --edit",
        "",
        (
            f"~space.value("
            f"size: {fmt(sc.space_size)}, damp: {fmt(sc.space_damp)}, "
            f"mix: {fmt(sc.space_mix)}, width: {fmt(sc.space_width)});"
        ),
        f"~bpm.value({sc.bpm});",
        sc.blocks_line,
        sc.arc_line,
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
