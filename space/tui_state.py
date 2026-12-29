#!/usr/bin/env python3
"""Pure stdlib state model, .scd parser, and renderer for the live Space TUI."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from pathlib import Path
import random
import re
import secrets
import sys

# Ensure sibling module generate_random is importable regardless of cwd
_SPACE_DIR = str(Path(__file__).resolve().parent)
if _SPACE_DIR not in sys.path:
    sys.path.insert(0, _SPACE_DIR)

import generate_random as gr  # noqa: E402
from library import (  # noqa: E402
    ALL_LAYERS,
    ALL_MOTIF_VOICES,
    CHORD_CADENCES,
    CHORD_REGISTERS,
    CHORD_VOICES,
    DYNAMICS_SMOOTHNESS,
    DYNAMICS_SMOOTHNESS_MULT,
    KEY_SHIFT_TARGETS,
    LAYER_BAND_MAP,
    LAYER_NAMES,
    MOOD_NAMES,
)

NUM_TEXTURE_SLOTS = 4
SCALE_NAMES: tuple[str, ...] = tuple(gr.SCALES.keys())
ARC_NAMES: tuple[str, ...] = tuple(gr.BLOCK_ARCS.keys())
ENERGY_NAMES: tuple[str, ...] = tuple(gr.ARC_SHAPES.keys())

NOTE_TO_PC: dict[str, int] = {name: i for i, name in enumerate(gr.NOTE_NAMES)}

_LEVEL_RE = re.compile(r"(\blevel\s*:\s*)([0-9]+(?:\.[0-9]+)?)")
_FREQ_RE = re.compile(r"\bfreq\s*:\s*([0-9]+(?:\.[0-9]+)?)")
_HEADER_META_RE = re.compile(
    r"Random Space Preset\s+—\s+seed:\s*([^|\s]+)\s*\|\s*mood:\s*([^|\s]+)\s*\|\s*key:\s*([A-G]#?)\s+([a-z_]+)\s*\|\s*bpm:\s*(\d+)"
)
_ROOT_HZ_HEADER_RE = re.compile(r"\|\s*root:\s*([0-9]+(?:\.[0-9]+)?)\s*Hz")
_TEX_MASTER_VOL_RE = re.compile(r"^//\s*Texture Master Vol:\s*(\d+)%\s*$", re.MULTILINE)
_SPACE_RE = re.compile(r"^\s*~space\.value\(([^)]*)\)\s*;", re.MULTILINE)
_BPM_RE = re.compile(r"^\s*~bpm\.value\(\s*([0-9]+(?:\.[0-9]+)?)\s*\)\s*;", re.MULTILINE)
_BLOCKS_RE = re.compile(r"^\s*~blocks\.value\(([^)]*)\)\s*;", re.MULTILINE)
_ARC_RE = re.compile(r"^\s*~arc\.value\(([^)]*)\)\s*;", re.MULTILINE)
_LAYER_LINE_RE = re.compile(
    r"^\s*(//\s*)?(~(" + "|".join(LAYER_NAMES) + r")\.value\([^)]*\)\s*;)\s*$"
)
_NAMED_FLOAT_RE = lambda name: re.compile(rf"\b{name}\s*:\s*(-?[0-9]+(?:\.[0-9]+)?)")


def _extract_float(text: str, key: str, default: float) -> float:
    m = _NAMED_FLOAT_RE(key).search(text)
    if m:
        try:
            return float(m.group(1))
        except ValueError:
            return default
    return default


def _cycle_tuple(items: tuple[str, ...], current: str, delta: int) -> str:
    if not items:
        return current
    try:
        idx = items.index(current)
    except ValueError:
        idx = 0
    return items[(idx + delta) % len(items)]


def _norm_scd(text: str) -> str:
    return " ".join(text.split())


def _extract_block_with_spans(text: str, fn_name: str) -> tuple[bool, str | None, set[int]]:
    """Extract an active or commented-out multi-line `~<fn_name>.value(...);` block and its line indices."""
    lines = text.splitlines()
    active_pat = re.compile(rf"^\s*~{fn_name}\.value\(")
    comment_pat = re.compile(rf"^\s*//\s*~{fn_name}\.value\(")

    for is_active, pat in ((True, active_pat), (False, comment_pat)):
        for i, line in enumerate(lines):
            if pat.match(line):
                spans = {i}
                collected = [re.sub(r"^\s*//\s?", "", line) if not is_active else line]
                if ");" in line:
                    return is_active, "\n".join(collected), spans
                for j in range(i + 1, min(i + 20, len(lines))):
                    nxt = lines[j]
                    spans.add(j)
                    cleaned = re.sub(r"^\s*//\s?", "", nxt) if not is_active else nxt
                    collected.append(cleaned)
                    if ");" in cleaned:
                        return is_active, "\n".join(collected), spans
                return is_active, "\n".join(collected), spans
    return False, None, set()


def _extract_block(text: str, fn_name: str) -> tuple[bool, str | None]:
    active, block, _spans = _extract_block_with_spans(text, fn_name)
    return active, block


@dataclass
class LayerState:
    name: str
    band: str
    enabled: bool
    raw_call: str
    base_level: float

    def scaled_call(self, master_vol: float) -> str:
        eff = max(0.0, min(1.0, self.base_level * master_vol))
        if _LEVEL_RE.search(self.raw_call):
            return _LEVEL_RE.sub(lambda m: f"{m.group(1)}{gr.fmt(eff)}", self.raw_call, count=1)
        return self.raw_call

    def effective_level(self, master_vol: float) -> float:
        return max(0.0, min(1.0, self.base_level * master_vol))


def available_motif_patterns(scale_name: str) -> list[tuple[str, str]]:
    """Return list of (style, pattern_name) valid for the given scale."""
    out: list[tuple[str, str]] = []
    for p in gr.available_motifs_for_scale(scale_name):
        out.append(("motif", p[0]))
    for p in gr.ARP_PATTERNS:
        out.append(("arp", p[0]))
    return out


def _build_layer_state(
    rng: random.Random,
    layer_name: str,
    root_hz: float,
    level_scale: float,
    include_chords: bool,
    min_semi: int,
    chord_register: str,
    mood_name: str,
    enabled: bool,
) -> LayerState:
    raw = gr.format_layer_line(
        rng, layer_name, root_hz, level_scale, include_chords, min_semi, chord_register, mood_name
    )
    base_level = _extract_float(raw, "level", 0.20)
    return LayerState(
        name=layer_name,
        band=LAYER_BAND_MAP[layer_name],
        enabled=enabled,
        raw_call=raw,
        base_level=base_level,
    )


@dataclass
class PatchState:
    seed: str = "4242"
    source: str = "seed:4242"
    dirty: bool = False

    # Scene
    mood: str = "drift"
    scale_name: str = "dorian"
    root_midi: int = 38
    bpm: int = 60
    arc_name: str = "obsidian_stillness"
    key_shift_target: str = "both"
    energy_name: str = "tidal_swell"
    dynamics_smoothness: str = "standard"
    space_size: float = 0.88
    space_damp: float = 0.28
    space_mix: float = 0.68
    space_width: float = 1.08
    space_level: float = 0.90

    # Chords
    chords_enabled: bool = True
    chord_prog_idx: int = 0
    chord_voice: str = "swell"
    chord_register: str = "mid_open"
    chord_cadence: str = "medium_drift"
    chord_level: float = 0.08
    chord_tone: float = 0.45
    follow_bass: bool = True
    custom_chords_block: str | None = None

    # Motif / Arp
    motif_enabled: bool = True
    motif_style: str = "motif"
    motif_pat_name: str = "call_and_response"
    motif_voice: str = "bell"
    motif_level: float = 0.12
    motif_tone: float = 0.48
    motif_pan: float = 0.55
    follow_chords: bool = True
    custom_motif_block: str | None = None

    # Textures
    texture_master_vol: float = 1.0
    layers: dict[str, LayerState] = field(default_factory=dict)
    texture_slots: list[str | None] = field(default_factory=lambda: [None] * NUM_TEXTURE_SLOTS)

    # Custom / passthrough manual edits
    custom_blocks_block: str | None = None
    custom_arc_block: str | None = None
    custom_extra_lines: list[str] = field(default_factory=list)

    @property
    def root_hz(self) -> float:
        return gr.midi_to_hz(self.root_midi)

    @property
    def root_name(self) -> str:
        return gr.NOTE_NAMES[self.root_midi % 12]

    @property
    def tonal_root_midi(self) -> int:
        return self.root_midi + 12 if self.root_midi < 35 else self.root_midi

    @property
    def is_dark(self) -> bool:
        return self.mood in ("dark", "monolith")

    @property
    def chord_prog_name(self) -> str:
        progs = gr.PROGRESSIONS_BY_SCALE[self.scale_name]
        return progs[self.chord_prog_idx % len(progs)][0]

    @property
    def extra_active_layers_count(self) -> int:
        in_slots = {ln for ln in self.texture_slots if ln is not None}
        return sum(1 for ln, ls in self.layers.items() if ls.enabled and ln not in in_slots)

    def custom_sections(self) -> list[str]:
        out: list[str] = []
        if self.custom_chords_block is not None:
            out.append("chords")
        if self.custom_motif_block is not None:
            out.append("motif")
        if self.custom_blocks_block is not None:
            out.append("blocks")
        if self.custom_arc_block is not None:
            out.append("arc")
        if self.custom_extra_lines:
            out.append("extra")
        return out

    def clone(self) -> "PatchState":
        return PatchState(
            seed=self.seed,
            source=self.source,
            dirty=self.dirty,
            mood=self.mood,
            scale_name=self.scale_name,
            root_midi=self.root_midi,
            bpm=self.bpm,
            arc_name=self.arc_name,
            key_shift_target=self.key_shift_target,
            energy_name=self.energy_name,
            dynamics_smoothness=self.dynamics_smoothness,
            space_size=self.space_size,
            space_damp=self.space_damp,
            space_mix=self.space_mix,
            space_width=self.space_width,
            space_level=self.space_level,
            chords_enabled=self.chords_enabled,
            chord_prog_idx=self.chord_prog_idx,
            chord_voice=self.chord_voice,
            chord_register=self.chord_register,
            chord_cadence=self.chord_cadence,
            chord_level=self.chord_level,
            chord_tone=self.chord_tone,
            follow_bass=self.follow_bass,
            custom_chords_block=self.custom_chords_block,
            motif_enabled=self.motif_enabled,
            motif_style=self.motif_style,
            motif_pat_name=self.motif_pat_name,
            motif_voice=self.motif_voice,
            motif_level=self.motif_level,
            motif_tone=self.motif_tone,
            motif_pan=self.motif_pan,
            follow_chords=self.follow_chords,
            custom_motif_block=self.custom_motif_block,
            texture_master_vol=self.texture_master_vol,
            layers={
                k: LayerState(v.name, v.band, v.enabled, v.raw_call, v.base_level)
                for k, v in self.layers.items()
            },
            texture_slots=list(self.texture_slots),
            custom_blocks_block=self.custom_blocks_block,
            custom_arc_block=self.custom_arc_block,
            custom_extra_lines=list(self.custom_extra_lines),
        )

    def _init_slots_from_layers(self) -> None:
        active = [ln for ln in LAYER_NAMES if ln in self.layers and self.layers[ln].enabled]
        slots: list[str | None] = active[:NUM_TEXTURE_SLOTS]
        while len(slots) < NUM_TEXTURE_SLOTS:
            slots.append(None)
        self.texture_slots = slots

    @classmethod
    def new_random_seed(cls) -> str:
        return str(secrets.randbelow(900000) + 100000)

    @classmethod
    def from_seed(cls, seed: str, mood: str = "auto") -> "PatchState":
        sc = gr.build_seed_scene(seed, mood=mood)
        chosen_set = set(sc.chosen_layers)
        layers: dict[str, LayerState] = {}
        for lname in LAYER_NAMES:
            raw = sc.layer_calls[lname]
            layers[lname] = LayerState(
                name=lname,
                band=LAYER_BAND_MAP[lname],
                enabled=(lname in chosen_set),
                raw_call=raw,
                base_level=_extract_float(raw, "level", 0.20),
            )

        state = cls(
            seed=sc.seed,
            source=f"seed:{sc.seed}",
            dirty=False,
            mood=sc.mood,
            scale_name=sc.scale_name,
            root_midi=sc.root_midi,
            bpm=sc.bpm,
            arc_name=sc.arc_name,
            key_shift_target=sc.key_shift_target,
            energy_name=sc.energy_name,
            dynamics_smoothness=sc.dynamics_smoothness,
            space_size=sc.space_size,
            space_damp=sc.space_damp,
            space_mix=sc.space_mix,
            space_width=sc.space_width,
            space_level=0.90,
            chords_enabled=sc.include_chords,
            chord_prog_idx=sc.chord_prog_idx,
            chord_voice=sc.chord_voice,
            chord_register=sc.chord_register,
            chord_cadence=sc.chord_cadence,
            chord_level=sc.chord_level,
            chord_tone=sc.chord_tone,
            follow_bass=sc.follow_bass,
            custom_chords_block=None,
            motif_enabled=sc.include_motif,
            motif_style=sc.motif_style,
            motif_pat_name=sc.motif_pat_name,
            motif_voice=sc.motif_voice,
            motif_level=sc.motif_level,
            motif_tone=sc.motif_tone,
            motif_pan=sc.motif_pan,
            follow_chords=sc.follow_chords,
            custom_motif_block=None,
            texture_master_vol=1.0,
            layers=layers,
        )
        state._init_slots_from_layers()
        return state

    @classmethod
    def from_file(cls, path: Path) -> "PatchState":
        text = path.read_text(encoding="utf-8", errors="replace")
        hdr = _HEADER_META_RE.search(text)

        if hdr:
            seed, mood, key_name, scale_name, bpm_str = hdr.groups()
            mood_arg = mood if mood in MOOD_NAMES else "auto"
            state = cls.from_seed(seed, mood=mood_arg)
            state.source = path.name
            if scale_name in gr.SCALES:
                state.scale_name = scale_name
            root_hz_m = _ROOT_HZ_HEADER_RE.search(text)
            if root_hz_m:
                try:
                    rhz = max(20.0, float(root_hz_m.group(1)))
                    state.root_midi = int(round(69.0 + 12.0 * math.log2(rhz / 440.0)))
                except ValueError:
                    pass
            elif key_name in NOTE_TO_PC:
                pc = NOTE_TO_PC[key_name]
                base_oct = (state.root_midi // 12) * 12
                cand = base_oct + pc
                if cand < 31:
                    cand += 12
                elif cand > 45:
                    cand -= 12
                state.root_midi = cand
            state.bpm = max(36, min(120, int(bpm_str)))
        else:
            # Hand-crafted preset: infer root from lowest layer freq
            freqs: list[float] = []
            for m in _FREQ_RE.finditer(text):
                try:
                    freqs.append(float(m.group(1)))
                except ValueError:
                    pass
            if freqs:
                low_hz = max(28.0, min(freqs))
                inferred = int(round(69 + 12 * math.log2(low_hz / 440.0)))
                while inferred < 31:
                    inferred += 12
                while inferred > 45:
                    inferred -= 12
            else:
                inferred = 36

            state = cls.from_seed(path.stem, mood="drift")
            state.source = path.name
            state.root_midi = inferred
            state.chords_enabled = False
            state.motif_enabled = False
            for ls in state.layers.values():
                ls.enabled = False
            state._refresh_inactive_layers()

        # Restore Texture Master Vol before parsing layer levels so base_level isn't double-scaled
        tmv_m = _TEX_MASTER_VOL_RE.search(text)
        if tmv_m:
            try:
                state.texture_master_vol = round(max(0.0, min(1.5, int(tmv_m.group(1)) / 100.0)), 2)
            except ValueError:
                pass

        consumed_lines: set[int] = set()
        raw_lines = text.splitlines()

        # Overlay ~space
        for i, line in enumerate(raw_lines):
            if re.match(r"^\s*~space\.value\([^)]*\)\s*;", line):
                consumed_lines.add(i)
        sm = _SPACE_RE.search(text)
        if sm:
            args = sm.group(1)
            state.space_size = _extract_float(args, "size", state.space_size)
            state.space_damp = _extract_float(args, "damp", state.space_damp)
            state.space_mix = _extract_float(args, "mix", state.space_mix)
            state.space_width = _extract_float(args, "width", state.space_width)
            parsed_lvl = _extract_float(args, "level", state.space_level)
            if parsed_lvl > 0.0:
                state.space_level = parsed_lvl

        # Overlay ~bpm
        for i, line in enumerate(raw_lines):
            if re.match(r"^\s*~bpm\.value\(\s*([0-9]+(?:\.[0-9]+)?)\s*\)\s*;", line):
                consumed_lines.add(i)
        bm = _BPM_RE.search(text)
        if bm:
            state.bpm = max(36, min(120, int(round(float(bm.group(1))))))

        # Overlay active/commented texture layers
        found_layers: dict[str, LayerState] = {}
        vol_div = state.texture_master_vol if state.texture_master_vol > 0.0 else 1.0
        for i, line in enumerate(raw_lines):
            lm = _LAYER_LINE_RE.match(line)
            if not lm:
                continue
            consumed_lines.add(i)
            commented, call, lname = lm.group(1), lm.group(2).strip(), lm.group(3)
            enabled = commented is None
            file_lvl = _extract_float(call, "level", 0.20)
            base_lvl = round(max(0.0, min(1.0, file_lvl / vol_div)), 4)
            # Prefer active definition if a layer appears twice
            if lname not in found_layers or enabled:
                found_layers[lname] = LayerState(
                    name=lname,
                    band=LAYER_BAND_MAP[lname],
                    enabled=enabled,
                    raw_call=call,
                    base_level=base_lvl,
                )
        if found_layers:
            # Disable seed-default layers absent from the file so only layers active in the file play
            for ls in state.layers.values():
                ls.enabled = False
            for lname, ls in found_layers.items():
                state.layers[lname] = ls

        # Extract ~blocks, ~arc, ~chords, ~motif with line spans
        _b_active, b_block, b_spans = _extract_block_with_spans(text, "blocks")
        consumed_lines.update(b_spans)
        if b_block is not None:
            sc_m = re.search(r"\bshiftChords\s*:\s*(true|false)", b_block)
            sm_m = re.search(r"\bshiftMotif\s*:\s*(true|false)", b_block)
            sc_val = (sc_m.group(1) == "true") if sc_m else True
            sm_val = (sm_m.group(1) == "true") if sm_m else True
            if not sc_val and sm_val:
                state.key_shift_target = "motif"
            elif sc_val and not sm_val:
                state.key_shift_target = "chords"
            else:
                state.key_shift_target = "both"
        _a_active, a_block, a_spans = _extract_block_with_spans(text, "arc")
        consumed_lines.update(a_spans)

        c_active, c_block, c_spans = _extract_block_with_spans(text, "chords")
        consumed_lines.update(c_spans)
        c_voice_known = True
        if c_block is not None:
            state.chords_enabled = c_active
            vm = re.search(r"\bvoice\s*:\s*\\([a-zA-Z0-9_]+)", c_block)
            if vm:
                if vm.group(1) in CHORD_VOICES:
                    state.chord_voice = vm.group(1)
                else:
                    c_voice_known = False
            fb_m = re.search(r"\bfollowBass\s*:\s*(true|false)", c_block)
            if fb_m:
                state.follow_bass = fb_m.group(1) == "true"
            state.chord_level = _extract_float(c_block, "level", state.chord_level)
            state.chord_tone = _extract_float(c_block, "tone", state.chord_tone)

        m_active, m_block, m_spans = _extract_block_with_spans(text, "motif")
        consumed_lines.update(m_spans)
        m_voice_known = True
        if m_block is not None:
            state.motif_enabled = m_active
            vm = re.search(r"\bvoice\s*:\s*\\([a-zA-Z0-9_]+)", m_block)
            if vm:
                if vm.group(1) in ALL_MOTIF_VOICES:
                    state.motif_voice = vm.group(1)
                else:
                    m_voice_known = False
            fc_m = re.search(r"\bfollowChords\s*:\s*(true|false)", m_block)
            if fc_m:
                state.follow_chords = fc_m.group(1) == "true"
            state.motif_level = _extract_float(m_block, "level", state.motif_level)
            state.motif_tone = _extract_float(m_block, "tone", state.motif_tone)
            state.motif_pan = _extract_float(m_block, "panSpread", state.motif_pan)

        # Match structure header details when present (supports both active & muted metadata formats)
        if hdr:
            struct_m = re.search(r"// Structure\s+—\s+(.*)", text)
            if struct_m:
                sline = struct_m.group(1)
                cm = re.search(
                    r"chords:\s*(?:off\s*\(\s*)?([a-zA-Z0-9_]+)(?:\s+ready below\)|(?:,\s*|\s*\()\\([a-zA-Z0-9_]+),\s*([a-z_]+),\s*([a-z_]+)\))",
                    sline,
                )
                if cm:
                    pname = cm.group(1)
                    progs = [p[0] for p in gr.PROGRESSIONS_BY_SCALE[state.scale_name]]
                    if pname in progs:
                        state.chord_prog_idx = progs.index(pname)
                    if cm.group(2) in CHORD_VOICES:
                        state.chord_voice = cm.group(2)
                    if cm.group(3) in CHORD_REGISTERS:
                        state.chord_register = cm.group(3)
                    if cm.group(4) in CHORD_CADENCES:
                        state.chord_cadence = cm.group(4)
                pm = re.search(r"pattern:\s*(?:off\s*\(\s*)?([a-zA-Z0-9_]+)", sline)
                if pm:
                    pname = pm.group(1)
                    for st, n in available_motif_patterns(state.scale_name):
                        if n == pname:
                            state.motif_style = st
                            state.motif_pat_name = n
                            break
                bm2 = re.search(r"blocks:\s*([a-zA-Z0-9_]+)", sline)
                if bm2 and bm2.group(1) in gr.BLOCK_ARCS:
                    state.arc_name = bm2.group(1)
                em = re.search(r"arc:\s*([a-zA-Z0-9_]+)", sline)
                if em and em.group(1) in gr.ARC_SHAPES:
                    state.energy_name = em.group(1)

        if a_block is not None:
            gm = re.search(r"\bglide\s*:\s*([0-9]+(?:\.[0-9]+)?)", a_block)
            if gm:
                g_val = float(gm.group(1))
                base_glide = gr.ARC_SHAPES[state.energy_name][1]
                for mode in DYNAMICS_SMOOTHNESS:
                    expected = min(60.0, base_glide * DYNAMICS_SMOOTHNESS_MULT[mode])
                    if abs(g_val - expected) <= 0.15:
                        state.dynamics_smoothness = mode
                        break

        # Auto-detect divergence from library-generated blocks so manual edits are never wiped
        gen_c_lines, _gen_prog, gen_cycle = state._render_generated_chords()
        if c_block is not None and (not hdr or not c_voice_known or _norm_scd(c_block) != _norm_scd("\n".join(gen_c_lines))):
            state.custom_chords_block = c_block

        gen_m_lines, _gen_pat, _gen_oct = state._render_generated_motif()
        if m_block is not None and (not hdr or not m_voice_known or _norm_scd(m_block) != _norm_scd("\n".join(gen_m_lines))):
            state.custom_motif_block = m_block

        gen_b_line, gen_a_line = state._render_generated_macro(gen_cycle)
        if b_block is not None and _norm_scd(b_block) != _norm_scd(gen_b_line):
            state.custom_blocks_block = b_block
        if a_block is not None and _norm_scd(a_block) != _norm_scd(gen_a_line):
            state.custom_arc_block = a_block

        # Preserve any unrecognized non-comment code lines verbatim
        extra: list[str] = []
        for i, line in enumerate(raw_lines):
            if i in consumed_lines:
                continue
            stripped = line.strip()
            if not stripped or stripped.startswith("//"):
                continue
            extra.append(line)
        state.custom_extra_lines = extra

        state._init_slots_from_layers()
        state.dirty = False
        return state

    def _refresh_layers(self, only_inactive: bool = False) -> None:
        semis, _octs, _arc_moods = gr.BLOCK_ARCS[self.arc_name]
        min_semi = min(semis) if self.key_shift_target in ("both", "chords") else 0
        root = self.root_hz
        for lname in LAYER_NAMES:
            cur = self.layers.get(lname)
            if only_inactive and cur is not None and cur.enabled:
                continue
            was_enabled = cur.enabled if cur is not None else False
            sub_rng = random.Random(f"{self.seed}:layer:{lname}")
            rebuilt = _build_layer_state(
                sub_rng,
                lname,
                root,
                cur.base_level / 0.22 if cur else 0.78,
                self.chords_enabled,
                min_semi,
                self.chord_register,
                self.mood,
                was_enabled,
            )
            if cur is not None:
                # Preserve user's tuned level balance where possible
                rebuilt.base_level = cur.base_level
            self.layers[lname] = rebuilt

    def _refresh_inactive_layers(self) -> None:
        self._refresh_layers(only_inactive=True)

    def _ensure_valid_motif_pattern(self) -> None:
        avail = available_motif_patterns(self.scale_name)
        if not any(n == self.motif_pat_name and st == self.motif_style for st, n in avail):
            self.motif_style, self.motif_pat_name = avail[0]

    def _guard_phrygian_shimmer(self) -> None:
        """Prevent shimmer's baked Major 9th (14.midiratio) from clashing with Phrygian b2."""
        if self.scale_name != "phrygian":
            return
        sh = self.layers.get("shimmer")
        if sh is None or not sh.enabled:
            return
        sh.enabled = False
        replacement: str | None = None
        for cand in ("ice", "pulsar"):
            cs = self.layers.get(cand)
            if cs is not None and not cs.enabled:
                cs.enabled = True
                replacement = cand
                break
        for i, sl in enumerate(self.texture_slots):
            if sl == "shimmer":
                self.texture_slots[i] = replacement

    # --- Cycling / Mutation API ---

    def cycle_mood(self, delta: int) -> None:
        new_mood = _cycle_tuple(MOOD_NAMES, self.mood, delta)
        rebuilt = PatchState.from_seed(self.seed, mood=new_mood)
        rebuilt.texture_master_vol = self.texture_master_vol
        rebuilt.dirty = True
        self.__dict__.update(rebuilt.__dict__)

    def cycle_scale(self, delta: int) -> None:
        self.scale_name = _cycle_tuple(SCALE_NAMES, self.scale_name, delta)
        self.chord_prog_idx = self.chord_prog_idx % len(gr.PROGRESSIONS_BY_SCALE[self.scale_name])
        self._ensure_valid_motif_pattern()
        self._guard_phrygian_shimmer()
        self.custom_chords_block = None
        self.custom_motif_block = None
        self._refresh_layers()
        self.dirty = True

    def cycle_key(self, delta: int) -> None:
        pc = (self.root_midi + delta) % 12
        base_oct = (self.root_midi // 12) * 12
        cand = base_oct + pc
        if cand < 31:
            cand += 12
        elif cand > 45:
            cand -= 12
        self.root_midi = cand
        self.custom_chords_block = None
        self.custom_motif_block = None
        self._refresh_layers()
        self.dirty = True

    def adjust_bpm(self, delta: int) -> None:
        self.bpm = max(36, min(120, self.bpm + delta))
        self.dirty = True

    def cycle_blocks_arc(self, delta: int) -> None:
        self.arc_name = _cycle_tuple(ARC_NAMES, self.arc_name, delta)
        self.custom_blocks_block = None
        self.dirty = True

    def cycle_key_shift_target(self, delta: int) -> None:
        self.key_shift_target = _cycle_tuple(KEY_SHIFT_TARGETS, self.key_shift_target, delta)
        self.custom_blocks_block = None
        self.dirty = True

    def cycle_energy_arc(self, delta: int) -> None:
        self.energy_name = _cycle_tuple(ENERGY_NAMES, self.energy_name, delta)
        self.custom_arc_block = None
        self.dirty = True

    def cycle_dynamics_smoothness(self, delta: int) -> None:
        self.dynamics_smoothness = _cycle_tuple(DYNAMICS_SMOOTHNESS, self.dynamics_smoothness, delta)
        self.custom_arc_block = None
        self.dirty = True

    def adjust_space_mix(self, delta: float) -> None:
        self.space_mix = round(max(0.0, min(1.0, self.space_mix + delta)), 2)
        self.dirty = True

    def toggle_chords(self) -> None:
        self.chords_enabled = not self.chords_enabled
        self.dirty = True

    def cycle_chord_pattern(self, delta: int) -> None:
        n = len(gr.PROGRESSIONS_BY_SCALE[self.scale_name])
        self.chord_prog_idx = (self.chord_prog_idx + delta) % n
        self.custom_chords_block = None
        self.chords_enabled = True
        self.dirty = True

    def cycle_chord_voice(self, delta: int) -> None:
        self.chord_voice = _cycle_tuple(CHORD_VOICES, self.chord_voice, delta)
        self.custom_chords_block = None
        self.chords_enabled = True
        self.dirty = True

    def cycle_chord_register(self, delta: int) -> None:
        self.chord_register = _cycle_tuple(CHORD_REGISTERS, self.chord_register, delta)
        self.custom_chords_block = None
        self.chords_enabled = True
        self.dirty = True

    def cycle_chord_cadence(self, delta: int) -> None:
        self.chord_cadence = _cycle_tuple(CHORD_CADENCES, self.chord_cadence, delta)
        self.custom_chords_block = None
        self.chords_enabled = True
        self.dirty = True

    def toggle_motif(self) -> None:
        self.motif_enabled = not self.motif_enabled
        self.dirty = True

    def cycle_motif_pattern(self, delta: int) -> None:
        avail = available_motif_patterns(self.scale_name)
        cur = (self.motif_style, self.motif_pat_name)
        try:
            idx = avail.index(cur)
        except ValueError:
            idx = 0
        self.motif_style, self.motif_pat_name = avail[(idx + delta) % len(avail)]
        self.custom_motif_block = None
        self.motif_enabled = True
        self.dirty = True

    def cycle_motif_voice(self, delta: int) -> None:
        self.motif_voice = _cycle_tuple(ALL_MOTIF_VOICES, self.motif_voice, delta)
        self.custom_motif_block = None
        self.motif_enabled = True
        self.dirty = True

    def adjust_texture_master_vol(self, delta: float) -> None:
        self.texture_master_vol = round(max(0.0, min(1.5, self.texture_master_vol + delta)), 2)
        self.dirty = True

    def toggle_layer(self, layer_name: str) -> None:
        if layer_name in self.layers:
            self.layers[layer_name].enabled = not self.layers[layer_name].enabled
            self.dirty = True

    def cycle_slot_layer(self, slot_idx: int, delta: int) -> None:
        if not (0 <= slot_idx < len(self.texture_slots)):
            return
        cur = self.texture_slots[slot_idx]
        other_used = {
            ln for i, ln in enumerate(self.texture_slots) if i != slot_idx and ln is not None
        }
        hi_excl = {"shimmer"} if self.scale_name == "phrygian" else set()
        candidates: list[str | None] = [None] + [
            ln for ln in LAYER_NAMES if ln not in other_used and ln not in hi_excl
        ]
        try:
            pos = candidates.index(cur)
        except ValueError:
            pos = 0
        nxt = candidates[(pos + delta) % len(candidates)]
        if cur is not None and cur in self.layers:
            self.layers[cur].enabled = False
        self.texture_slots[slot_idx] = nxt
        if nxt is not None and nxt in self.layers:
            self.layers[nxt].enabled = True
            if self.layers[nxt].base_level <= 0.0:
                self.layers[nxt].base_level = 0.20
        self.dirty = True

    def adjust_slot_level(self, slot_idx: int, delta: float) -> None:
        if not (0 <= slot_idx < len(self.texture_slots)):
            return
        ln = self.texture_slots[slot_idx]
        if ln is None or ln not in self.layers:
            return
        ls = self.layers[ln]
        ls.base_level = round(max(0.0, min(1.0, ls.base_level + delta)), 2)
        ls.enabled = ls.base_level > 0.0
        self.dirty = True

    def toggle_slot(self, slot_idx: int) -> None:
        if not (0 <= slot_idx < len(self.texture_slots)):
            return
        ln = self.texture_slots[slot_idx]
        if ln is None:
            self.cycle_slot_layer(slot_idx, 1)
            return
        if ln in self.layers:
            ls = self.layers[ln]
            ls.enabled = not ls.enabled
            if ls.enabled and ls.base_level <= 0.0:
                ls.base_level = 0.20
            self.dirty = True

    def adjust_chord_level(self, delta: float) -> None:
        self.chord_level = round(max(0.0, min(0.35, self.chord_level + delta)), 3)
        self.chords_enabled = self.chord_level > 0.0
        if self.custom_chords_block is not None and _LEVEL_RE.search(self.custom_chords_block):
            self.custom_chords_block = _LEVEL_RE.sub(
                lambda m: f"{m.group(1)}{gr.fmt(self.chord_level)}", self.custom_chords_block, count=1
            )
        self.dirty = True

    def adjust_motif_level(self, delta: float) -> None:
        self.motif_level = round(max(0.0, min(0.50, self.motif_level + delta)), 3)
        self.motif_enabled = self.motif_level > 0.0
        if self.custom_motif_block is not None and _LEVEL_RE.search(self.custom_motif_block):
            self.custom_motif_block = _LEVEL_RE.sub(
                lambda m: f"{m.group(1)}{gr.fmt(self.motif_level)}", self.custom_motif_block, count=1
            )
        self.dirty = True

    # --- Rendering Helpers & .scd Serializer ---

    def _render_generated_chords(self) -> tuple[list[str], str, int]:
        scale = gr.SCALES[self.scale_name]
        semis, _motif_octs, _arc_moods = gr.BLOCK_ARCS[self.arc_name]
        min_semi = min(semis) if self.key_shift_target in ("both", "chords") else 0
        c_rng = random.Random(f"{self.seed}:chords:0")
        prog_name, prog_str, cdurs_str, chord_cycle_beats, c_attack, c_release = gr.build_chords(
            c_rng,
            self.tonal_root_midi,
            self.scale_name,
            scale,
            self.bpm,
            min_semi,
            self.chord_register,
            self.chord_cadence,
            self.chord_voice,
            prog_index=self.chord_prog_idx,
        )
        fb_str = "true" if self.follow_bass else "false"
        lines = [
            "~chords.value(",
            f"    progression: {prog_str},",
            f"    durs: {cdurs_str},",
            (
                f"    level: {gr.fmt(self.chord_level)}, tone: {gr.fmt(self.chord_tone)}, "
                f"attack: {gr.fmt(c_attack, 2 if c_attack < 0.1 else 1)}, "
                f"release: {gr.fmt(c_release, 1)}, followBass: {fb_str}, voice: \\{self.chord_voice}"
            ),
            ");",
        ]
        return lines, prog_name, chord_cycle_beats

    def _render_generated_motif(self) -> tuple[list[str], str, int]:
        scale = gr.SCALES[self.scale_name]
        semis, motif_octs, _arc_moods = gr.BLOCK_ARCS[self.arc_name]
        min_motif_oct = min(motif_octs)
        min_motif_semi = min(semis) if self.key_shift_target in ("both", "motif") else 0
        self._ensure_valid_motif_pattern()
        if self.motif_style == "arp":
            pat_names = [p[0] for p in gr.ARP_PATTERNS]
            pat_idx = pat_names.index(self.motif_pat_name)
        else:
            avail_m = gr.available_motifs_for_scale(self.scale_name)
            pat_names = [p[0] for p in avail_m]
            pat_idx = pat_names.index(self.motif_pat_name)

        m_rng = random.Random(f"{self.seed}:motif:0")
        pat_name, notes_str, mdurs_str, motif_voice_out, m_release, _m_style, motif_oct_shift = gr.build_motif(
            m_rng,
            self.tonal_root_midi,
            self.scale_name,
            scale,
            self.bpm,
            self.motif_style,
            self.chord_voice,
            self.mood,
            min_motif_oct=min_motif_oct,
            pat_index=pat_idx,
            voice_override=self.motif_voice,
            min_motif_semi=min_motif_semi,
        )
        fc_str = "true" if self.follow_chords else "false"
        lines = [
            "~motif.value(",
            f"    notes: {notes_str},",
            f"    durs: {mdurs_str},",
            (
                f"    voice: {motif_voice_out}, release: {gr.fmt(m_release, 1)}, "
                f"level: {gr.fmt(self.motif_level)}, tone: {gr.fmt(self.motif_tone)}, "
                f"panSpread: {gr.fmt(self.motif_pan)}, followChords: {fc_str}"
            ),
            ");",
        ]
        return lines, pat_name, motif_oct_shift

    def _render_generated_macro(self, chord_cycle_beats: int) -> tuple[str, str]:
        blocks_line, arc_line, _block_beats = gr.format_macro_lines(
            self.arc_name,
            self.key_shift_target,
            self.energy_name,
            self.dynamics_smoothness,
            self.bpm,
            self.chords_enabled,
            chord_cycle_beats,
        )
        return blocks_line, arc_line

    def _custom_chord_cycle_beats(self) -> int:
        if self.custom_chords_block is not None:
            dm = re.search(r"\bdurs\s*:\s*\[([^\]]+)\]", self.custom_chords_block)
            if dm:
                try:
                    vals = [float(x.strip()) for x in dm.group(1).split(",") if x.strip()]
                    if vals:
                        return max(1, int(round(sum(vals))))
                except ValueError:
                    pass
        return 16

    def full_loop_seconds(self) -> int:
        if self.custom_chords_block is not None:
            chord_cycle_beats = self._custom_chord_cycle_beats()
        else:
            _lines, _prog, chord_cycle_beats = self._render_generated_chords()

        if self.custom_blocks_block is not None:
            bm = re.search(r"\bblockBeats\s*:\s*([0-9]+(?:\.[0-9]+)?)", self.custom_blocks_block)
            block_beats = float(bm.group(1)) if bm else 16.0
            sm = re.search(r"\bsemis\s*:\s*\[([^\]]*)\]", self.custom_blocks_block)
            len_semis = len([x for x in sm.group(1).split(",") if x.strip()]) if sm else 1
        else:
            semis, _octs, _arc_moods = gr.BLOCK_ARCS[self.arc_name]
            len_semis = len(semis)
            block_beats = float(gr.compute_block_beats(self.bpm, self.chords_enabled, chord_cycle_beats))

        if self.custom_arc_block is not None:
            em = re.search(r"\benergy\s*:\s*\[([^\]]*)\]", self.custom_arc_block)
            len_energy = len([x for x in em.group(1).split(",") if x.strip()]) if em else 1
        else:
            len_energy = len(gr.ARC_SHAPES[self.energy_name][0])

        block_count = max(len_semis, len_energy, 1)
        secs = block_count * block_beats * 60.0 / max(36, self.bpm)
        return max(4, min(3600, int(round(secs))))

    def to_scd(self, muted: bool = False) -> str:
        scale = gr.SCALES[self.scale_name]
        tonal_root_midi = self.tonal_root_midi

        # Chords
        if self.custom_chords_block is not None:
            chords_lines = self.custom_chords_block.splitlines()
            prog_name = "custom"
            chord_cycle_beats = self._custom_chord_cycle_beats()
        else:
            chords_lines, prog_name, chord_cycle_beats = self._render_generated_chords()

        # Motif / Arp
        if self.custom_motif_block is not None:
            motif_lines = self.custom_motif_block.splitlines()
            pat_name = "custom"
            motif_oct_shift = 2
        else:
            motif_lines, pat_name, motif_oct_shift = self._render_generated_motif()

        gen_blocks_line, gen_arc_line = self._render_generated_macro(chord_cycle_beats)
        blocks_lines = (
            self.custom_blocks_block.splitlines()
            if self.custom_blocks_block is not None
            else [gen_blocks_line]
        )
        arc_lines = (
            self.custom_arc_block.splitlines()
            if self.custom_arc_block is not None
            else [gen_arc_line]
        )

        scale_ref = " ".join(
            f"{gr.scale_note(tonal_root_midi, scale, deg, octave_shift=motif_oct_shift)}"
            f"({gr.NOTE_NAMES[gr.scale_note(tonal_root_midi, scale, deg, octave_shift=motif_oct_shift) % 12]})"
            for deg in range(len(scale))
        )

        detail_parts = []
        if self.chords_enabled:
            detail_parts.append(
                f"chords: {prog_name} (\\{self.chord_voice}, {self.chord_register}, {self.chord_cadence})"
            )
        else:
            detail_parts.append(
                f"chords: off ({prog_name}, \\{self.chord_voice}, {self.chord_register}, {self.chord_cadence})"
            )
        oct_tag = ", baritone" if motif_oct_shift == 1 else ""
        if self.motif_enabled:
            detail_parts.append(f"pattern: {pat_name} (\\{self.motif_voice}{oct_tag})")
        else:
            detail_parts.append(f"pattern: off ({pat_name}, \\{self.motif_voice}{oct_tag})")
        detail_parts.append(f"blocks: {'custom' if self.custom_blocks_block is not None else self.arc_name}")
        detail_parts.append(f"arc: {'custom' if self.custom_arc_block is not None else self.energy_name}")

        if muted:
            space_lvl_str = ", level: 0.0"
        elif abs(self.space_level - 0.90) > 1e-3:
            space_lvl_str = f", level: {gr.fmt(self.space_level)}"
        else:
            space_lvl_str = ""

        header = [
            f"// Random Space Preset — seed: {self.seed} | mood: {self.mood} | key: {self.root_name} {self.scale_name} | bpm: {self.bpm}",
            f"// Mood: {gr.MOOD_DESCRIPTIONS.get(self.mood, self.mood)}",
            "// Structure — " + " | ".join(detail_parts),
            f"// Scale MIDI ({self.root_name} {self.scale_name}): {scale_ref} | root: {gr.fmt(self.root_hz)} Hz",
            f"// Texture Master Vol: {int(round(self.texture_master_vol * 100))}%",
            "",
            (
                f"~space.value("
                f"size: {gr.fmt(self.space_size)}, damp: {gr.fmt(self.space_damp)}, "
                f"mix: {gr.fmt(self.space_mix)}, width: {gr.fmt(self.space_width)}"
                f"{space_lvl_str});"
            ),
            f"~bpm.value({self.bpm});",
        ] + blocks_lines + arc_lines + [
            "",
            "// --- Texture Layers (knobs 0.0..1.0; toggle // to mute/unmute) ---",
        ]

        layer_lines: list[str] = []
        for lname in LAYER_NAMES:
            ls = self.layers.get(lname)
            if ls is None:
                continue
            call = ls.scaled_call(self.texture_master_vol)
            layer_lines.append(call if ls.enabled else "// " + call)

        seq_lines: list[str] = []
        if self.chords_enabled:
            seq_lines.extend(chords_lines)
        else:
            seq_lines.extend("// " + line for line in chords_lines)
        if self.motif_enabled:
            seq_lines.extend(motif_lines)
        else:
            seq_lines.extend("// " + line for line in motif_lines)

        out_lines = header + layer_lines + ["", "// --- Harmony & Motif ---"] + seq_lines
        if self.custom_extra_lines:
            out_lines.extend(["", "// --- Custom Code ---"] + self.custom_extra_lines)
        out_lines.append("")
        return "\n".join(out_lines)
