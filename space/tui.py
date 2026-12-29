#!/usr/bin/env python3
"""Interactive curses TUI for live ambient space synthesis.

Controls:
  Up / Down (j/k)         Select field
  Left / Right            Adjust value / pick slot texture
  + / -  ([ / ])          Adjust slot volume / fine step
  Space                   Pause / resume playback
  .                       Restart from beginning of loop
  Tab                     Jump to next macro block
  Enter                   Toggle ON/OFF or step forward
  r                       Randomize new seed
  m                       Mute / unmute whole app
  p / Backspace           Back to previous state in history
  l                       Load preset (modal browser)
  s                       Save preset (modal filename prompt)
  w                       Render WAV to recordings/
  e                       Edit live patch in $EDITOR / nano
  q                       Quit
"""

from __future__ import annotations

import argparse
import curses
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import textwrap
import threading
import time
from typing import Callable

_SPACE_DIR = str(Path(__file__).resolve().parent)
if _SPACE_DIR not in sys.path:
    sys.path.insert(0, _SPACE_DIR)

from audio_convert import OGG_QUALITY_OPTIONS, convert_wav_to_ogg  # noqa: E402
import generate_random as gr  # noqa: E402
import library as lib  # noqa: E402
import tui_state as ts  # noqa: E402


DEBOUNCE_SEC = 0.18

FOOTER_KEY_ITEMS: tuple[str, ...] = (
    "[Up/Dn] Field",
    "[Lt/Rt] Adjust",
    "[+/-] Vol",
    "[Space] Pause",
    "[.] Restart",
    "[Tab] Next Blk",
    "[Enter] Toggle",
    "[m] Mute",
    "[r] Rand",
    "[p] Back",
    "[l] Load",
    "[s] Save",
    "[w] Render",
    "[e] Edit",
    "[q] Quit",
)

_TELEM_STATE_RE = re.compile(
    r"SPACE_STATE:\s*block=(\d+/\d+)\s+semi=(-?\d+)\s+oct=(-?\d+)\s+energy=([0-9.]+)"
)
_TELEM_CHORD_RE = re.compile(r"SPACE_CHORD:\s*(\d+/\d+)")

_SPARK_CHARS = "▁▂▃▄▅▆▇█"


def _render_pattern_sparkline(style: str, pat_name: str, is_custom: bool) -> str:
    if is_custom:
        return "Pattern: (custom sequence — press [e] to edit)"
    table = lib.ARP_PATTERNS if style == "arp" else lib.MOTIF_PATTERNS
    for entry in table:
        if entry[0] == pat_name:
            slots = entry[1]
            chars = [
                "·" if s is None else _SPARK_CHARS[max(0, min(len(_SPARK_CHARS) - 1, s))]
                for s in slots
            ]
            return f"Pattern: {''.join(chars)}  ({_humanize_id(pat_name)})"
    return f"Pattern: {_humanize_id(pat_name)}"

_ROMAN_TOKENS: set[str] = {
    "i", "ii", "iii", "iv", "v", "vi", "vii",
    "I", "II", "III", "IV", "V", "VI", "VII",
    "bII", "bIII", "bVI", "bVII",
}


def _humanize_id(name: str) -> str:
    return " ".join(part.title() for part in name.split("_") if part)


def _format_progression(name: str) -> str:
    parts = [p for p in name.split("_") if p]
    if not parts:
        return name
    prefix: list[str] = []
    roman: list[str] = []
    suffix: list[str] = []
    state = "prefix"
    for p in parts:
        if p in _ROMAN_TOKENS:
            state = "roman"
            roman.append(p)
        elif state == "prefix":
            prefix.append("Phrygian" if p == "phryg" else ("Mixo" if p == "mixo" else ("Lydian" if p == "lyd" else p.title())))
        else:
            suffix.append(p.title())
    out = []
    if prefix:
        out.append(" ".join(prefix))
    if roman:
        out.append("-".join(roman))
    if suffix:
        out.append(" ".join(suffix))
    return " ".join(out)


def _wrap_tokens(
    tokens: tuple[str, ...],
    max_width: int,
    sep: str = "  ",
    indent: str = " ",
) -> list[str]:
    limit = max(1, max_width)
    lines: list[str] = []
    cur = indent
    for tok in tokens:
        if cur == indent:
            cur = indent + tok
        elif len(cur) + len(sep) + len(tok) <= limit:
            cur = cur + sep + tok
        else:
            lines.append(cur)
            cur = indent + tok
    if cur != indent or not lines:
        lines.append(cur)
    return lines


class Row:
    def __init__(
        self,
        kind: str,
        label: str,
        value_fn: Callable[[ts.PatchState], str] | None = None,
        adjust_fn: Callable[[ts.PatchState, int], None] | None = None,
        secondary_adjust_fn: Callable[[ts.PatchState, int], None] | None = None,
        toggle_fn: Callable[[ts.PatchState], None] | None = None,
        is_bool: bool = False,
        layer_name: str | None = None,
        dim_fn: Callable[[ts.PatchState], bool] | None = None,
        pushes_history: bool = False,
        replaces_custom_fn: Callable[[ts.PatchState], str | None] | None = None,
        hint: str = "",
        hint_fn: Callable[[ts.PatchState], str] | None = None,
    ) -> None:
        self.kind = kind  # "header" or "field"
        self.label = label
        self.value_fn = value_fn
        self.adjust_fn = adjust_fn
        self.secondary_adjust_fn = secondary_adjust_fn
        self.toggle_fn = toggle_fn
        self.is_bool = is_bool
        self.layer_name = layer_name
        self.dim_fn = dim_fn
        self.pushes_history = pushes_history
        self.replaces_custom_fn = replaces_custom_fn
        self.hint = hint
        self.hint_fn = hint_fn


def _ascii_bar(val: float, max_val: float, width: int = 12) -> str:
    frac = max(0.0, min(1.0, val / max_val if max_val > 0 else 0.0))
    filled = int(round(frac * width))
    return "[" + ("#" * filled) + ("-" * (width - filled)) + "]"


def build_rows() -> list[Row]:
    rows: list[Row] = [
        Row("header", "SCENE"),
        Row(
            "field",
            "Mood Preset",
            lambda s: s.mood.title(),
            lambda s, d: s.cycle_mood(d),
            pushes_history=True,
            hint="Full scene preset (resets knobs; press [p] to undo)",
        ),
        Row(
            "field",
            "Scale",
            lambda s: lib.SCALE_LABELS.get(s.scale_name, _humanize_id(s.scale_name)),
            lambda s, d: s.cycle_scale(d),
            replaces_custom_fn=lambda s: (
                "chords/motif"
                if (s.custom_chords_block is not None and s.custom_motif_block is not None)
                else ("chords" if s.custom_chords_block is not None else ("motif" if s.custom_motif_block is not None else None))
            ),
            hint="Musical scale for chords, motifs & layers",
        ),
        Row(
            "field",
            "Key",
            lambda s: f"{s.root_name} ({round(s.root_hz)} Hz)",
            lambda s, d: s.cycle_key(d),
            replaces_custom_fn=lambda s: (
                "chords/motif"
                if (s.custom_chords_block is not None and s.custom_motif_block is not None)
                else ("chords" if s.custom_chords_block is not None else ("motif" if s.custom_motif_block is not None else None))
            ),
            hint="Root pitch of the whole scene",
        ),
        Row(
            "field",
            "Tempo",
            lambda s: f"{s.bpm} BPM",
            lambda s, d: s.adjust_bpm(2 * d),
            hint="Speed for chords & motifs (steps by 2 BPM)",
        ),
        Row(
            "field",
            "Key Shifts",
            lambda s: ("Custom" if s.custom_blocks_block is not None else lib.BLOCK_ARC_LABELS.get(s.arc_name, _humanize_id(s.arc_name))),
            lambda s, d: s.cycle_blocks_arc(d),
            replaces_custom_fn=lambda s: "blocks" if s.custom_blocks_block is not None else None,
            hint="Pitch shift pattern across long blocks (applies to Shift Target)",
        ),
        Row(
            "field",
            "Shift Target",
            lambda s: (
                "Custom"
                if s.custom_blocks_block is not None
                else lib.KEY_SHIFT_TARGET_LABELS.get(s.key_shift_target, s.key_shift_target)
            ),
            lambda s, d: s.cycle_key_shift_target(d),
            replaces_custom_fn=lambda s: "blocks" if s.custom_blocks_block is not None else None,
            hint="Which parts follow Key Shifts: Motifs & Chords / Motifs Only / Chords Only",
        ),
        Row(
            "field",
            "Dynamics",
            lambda s: ("Custom" if s.custom_arc_block is not None else lib.ENERGY_ARC_LABELS.get(s.energy_name, _humanize_id(s.energy_name))),
            lambda s, d: s.cycle_energy_arc(d),
            replaces_custom_fn=lambda s: "arc" if s.custom_arc_block is not None else None,
            hint="Global arrangement tide: swells textures, chords, motif density & reverb",
        ),
        Row(
            "field",
            "Dyn Smooth",
            lambda s: ("Custom" if s.custom_arc_block is not None else lib.DYNAMICS_SMOOTHNESS_LABELS.get(s.dynamics_smoothness, s.dynamics_smoothness)),
            lambda s, d: s.cycle_dynamics_smoothness(d),
            replaces_custom_fn=lambda s: "arc" if s.custom_arc_block is not None else None,
            hint="Transition smoothness between dynamics blocks (Standard / Smooth / Ultra Smooth)",
        ),
        Row(
            "field",
            "Reverb",
            lambda s: f"{int(round(s.space_mix * 100)):3d}%  {_ascii_bar(s.space_mix, 1.0, 10)}",
            lambda s, d: s.adjust_space_mix(0.05 * d),
            hint="Master reverb wet/dry mix",
        ),
        Row("header", "CHORDS"),
        Row(
            "field",
            "Enabled",
            lambda s: "ON" if s.chords_enabled else "OFF",
            lambda s, _d: s.toggle_chords(),
            is_bool=True,
            hint="Toggle chord progression ON/OFF",
        ),
        Row(
            "field",
            "Level",
            lambda s: (
                "OFF"
                if (not s.chords_enabled or s.chord_level <= 0.0)
                else f"{s.chord_level:.2f}  {_ascii_bar(s.chord_level, 0.35, 10)}"
            ),
            lambda s, d: s.adjust_chord_level(0.01 * d),
            dim_fn=lambda s: not s.chords_enabled,
            hint="Chord section level (0.00..0.35)",
        ),
        Row(
            "field",
            "Progression",
            lambda s: ("Custom" if s.custom_chords_block else _format_progression(s.chord_prog_name)),
            lambda s, d: s.cycle_chord_pattern(d),
            dim_fn=lambda s: not s.chords_enabled,
            replaces_custom_fn=lambda s: "chords" if s.custom_chords_block is not None else None,
            hint="Chord sequence (adjusting turns Chords ON)",
        ),
        Row(
            "field",
            "Voice",
            lambda s: s.chord_voice.title(),
            lambda s, d: s.cycle_chord_voice(d),
            dim_fn=lambda s: not s.chords_enabled,
            replaces_custom_fn=lambda s: "chords" if s.custom_chords_block is not None else None,
            hint="Instrument sound for chords",
        ),
        Row(
            "field",
            "Range",
            lambda s: lib.REGISTER_LABELS.get(s.chord_register, s.chord_register),
            lambda s, d: s.cycle_chord_register(d),
            dim_fn=lambda s: not s.chords_enabled,
            replaces_custom_fn=lambda s: "chords" if s.custom_chords_block is not None else None,
            hint="Chord pitch register (Low / Mid / High)",
        ),
        Row(
            "field",
            "Pace",
            lambda s: lib.CADENCE_LABELS.get(s.chord_cadence, s.chord_cadence),
            lambda s, d: s.cycle_chord_cadence(d),
            dim_fn=lambda s: not s.chords_enabled,
            replaces_custom_fn=lambda s: "chords" if s.custom_chords_block is not None else None,
            hint="How fast chords change (Fast / Medium / Slow)",
        ),
        Row("header", "MOTIF / ARP"),
        Row(
            "field",
            "Enabled",
            lambda s: "ON" if s.motif_enabled else "OFF",
            lambda s, _d: s.toggle_motif(),
            is_bool=True,
            hint="Toggle melody/arpeggio layer ON/OFF",
        ),
        Row(
            "field",
            "Level",
            lambda s: (
                "OFF"
                if (not s.motif_enabled or s.motif_level <= 0.0)
                else f"{s.motif_level:.2f}  {_ascii_bar(s.motif_level, 0.50, 10)}"
            ),
            lambda s, d: s.adjust_motif_level(0.01 * d),
            dim_fn=lambda s: not s.motif_enabled,
            hint="Motif/arp section level (0.00..0.50)",
        ),
        Row(
            "field",
            "Pattern",
            lambda s: (
                "Custom"
                if s.custom_motif_block
                else f"{_humanize_id(s.motif_pat_name)} ({s.motif_style})"
            ),
            lambda s, d: s.cycle_motif_pattern(d),
            dim_fn=lambda s: not s.motif_enabled,
            replaces_custom_fn=lambda s: "motif" if s.custom_motif_block is not None else None,
            hint_fn=lambda s: _render_pattern_sparkline(
                s.motif_style, s.motif_pat_name, bool(s.custom_motif_block)
            ),
        ),
        Row(
            "field",
            "Voice",
            lambda s: s.motif_voice.title(),
            lambda s, d: s.cycle_motif_voice(d),
            dim_fn=lambda s: not s.motif_enabled,
            replaces_custom_fn=lambda s: "motif" if s.custom_motif_block is not None else None,
            hint="Instrument sound for motif/arp",
        ),
        Row(
            "header",
            "TEXTURES",
            value_fn=lambda s: (
                f"TEXTURES (+{s.extra_active_layers_count} extra)"
                if s.extra_active_layers_count > 0
                else "TEXTURES"
            ),
        ),
        Row(
            "field",
            "Texture Vol",
            lambda s: f"{int(round(s.texture_master_vol * 100)):3d}%  {_ascii_bar(s.texture_master_vol, 1.5, 12)}",
            lambda s, d: s.adjust_texture_master_vol(0.05 * d),
            hint="Master volume multiplier for all active textures",
        ),
    ]

    for idx in range(ts.NUM_TEXTURE_SLOTS):
        def _slot_val(s: ts.PatchState, i: int = idx) -> str:
            ln = s.texture_slots[i] if i < len(s.texture_slots) else None
            if ln is None or ln not in s.layers:
                return "OFF (empty)"
            ls = s.layers[ln]
            name = lib.LAYER_LABELS.get(ln, ln)
            if ls.enabled and ls.base_level > 0.0:
                return f"[{ls.band:3s}] {name:<10s} {ls.base_level:.2f}"
            return f"[{ls.band:3s}] {name:<10s} OFF"

        rows.append(
            Row(
                "field",
                f"Slot {idx + 1}",
                _slot_val,
                lambda s, d, i=idx: s.cycle_slot_layer(i, d),
                secondary_adjust_fn=lambda s, d, i=idx: s.adjust_slot_level(i, 0.05 * d),
                toggle_fn=lambda s, i=idx: s.toggle_slot(i),
                dim_fn=lambda s, i=idx: (
                    i >= len(s.texture_slots)
                    or s.texture_slots[i] is None
                    or s.texture_slots[i] not in s.layers
                    or not s.layers[s.texture_slots[i]].enabled
                ),
                hint="Left/Right: pick texture | +/-: volume (0.00..1.00) | Enter: mute/unmute",
            )
        )

    return rows


def pick_editor() -> str | None:
    for env_key in ("EDITOR", "VISUAL"):
        val = os.environ.get(env_key)
        if val:
            return val
    for cand in ("nano", "vim", "vi"):
        if shutil.which(cand):
            return cand
    return None


def safe_addstr(win: curses.window, y: int, x: int, text: str, attr: int = 0) -> None:
    max_y, max_x = win.getmaxyx()
    if y < 0 or y >= max_y or x < 0 or x >= max_x:
        return
    avail = max_x - x - (1 if y == max_y - 1 else 0)
    if avail <= 0:
        return
    try:
        win.addnstr(y, x, text, avail, attr)
    except curses.error:
        pass


class SpaceTUI:
    def __init__(
        self,
        stdscr: curses.window,
        live_patch: Path,
        engine_log: Path | None,
        presets_dir: Path,
        patch_file: Path,
        initial_state: ts.PatchState,
        mood_filter: str = "auto",
        session_file: Path | None = None,
        render_req: Path | None = None,
        ctrl_req: Path | None = None,
        recordings_dir: Path | None = None,
    ) -> None:
        self.stdscr = stdscr
        self.live_patch = live_patch
        self.engine_log = engine_log
        self.presets_dir = presets_dir
        self.patch_file = patch_file
        self.state = initial_state
        self.mood_filter = mood_filter
        self.session_file = session_file
        self.render_req = render_req
        self.ctrl_req = ctrl_req
        self.recordings_dir = recordings_dir or (presets_dir.parent / "recordings")
        self.history: list[ts.PatchState] = []

        self.rows = build_rows()
        self.selectable = [i for i, r in enumerate(self.rows) if r.kind == "field"]
        self.sel_pos = 0
        self.scroll = 0

        self.pending_write = False
        self.write_at = 0.0
        self.muted = False
        self.paused = False
        self.loop_block = ""
        self.loop_semi = "0"
        self.loop_oct = "0"
        self.loop_energy: float | None = None
        self.loop_chord = ""
        self.rec_active = False
        self.rec_end_at = 0.0
        self.rec_total_sec = 0.0
        self.rec_out_name = ""
        self.rec_log_offset: int = 0
        self.rec_started_in_log: bool = False
        self.rec_ogg_idx: int = 0
        self.rec_ogg_quality: float | None = None
        self.ogg_converting: bool = False
        self.ogg_result: tuple[bool, str, str] | None = None
        self.last_telem_poll = 0.0
        self.status_msg = "Ready. Up/Down selects, Left/Right adjusts."
        self.status_until = 0.0

        self.has_colors = False
        self._init_colors()
        self._write_live_now()

    def _is_render_locked(self) -> bool:
        return self.rec_active or self.ogg_converting

    def _init_colors(self) -> None:
        try:
            curses.curs_set(0)
        except curses.error:
            pass
        if curses.has_colors():
            try:
                curses.start_color()
                curses.use_default_colors()
                curses.init_pair(1, curses.COLOR_CYAN, -1)     # header / accents
                curses.init_pair(2, curses.COLOR_BLACK, curses.COLOR_CYAN)  # selected row
                curses.init_pair(3, curses.COLOR_GREEN, -1)    # ON / LIVE
                curses.init_pair(4, curses.COLOR_YELLOW, -1)   # warning / crossfade
                curses.init_pair(5, curses.COLOR_RED, -1)      # error
                curses.init_pair(6, curses.COLOR_MAGENTA, -1)  # section headers
                self.has_colors = True
            except curses.error:
                self.has_colors = False

    def _attr(self, pair: int, extra: int = 0) -> int:
        if self.has_colors:
            return curses.color_pair(pair) | extra
        return extra

    def set_status(self, msg: str, duration: float = 3.0) -> None:
        self.status_msg = msg
        self.status_until = time.monotonic() + duration

    def _write_live_now(self) -> None:
        live_content = self.state.to_scd(muted=self.muted)
        self.live_patch.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.live_patch.with_suffix(".scd.tmp")
        tmp.write_text(live_content, encoding="utf-8")
        os.replace(tmp, self.live_patch)
        if self.session_file is not None:
            try:
                session_content = self.state.to_scd(muted=False)
                self.session_file.parent.mkdir(parents=True, exist_ok=True)
                stmp = self.session_file.with_suffix(".scd.tmp")
                stmp.write_text(session_content, encoding="utf-8")
                os.replace(stmp, self.session_file)
            except OSError:
                pass
        self.pending_write = False

    def _schedule_write(self) -> None:
        self.pending_write = True
        self.write_at = time.monotonic() + DEBOUNCE_SEC

    def _send_ctrl(self, cmd: str) -> bool:
        if self.ctrl_req is None:
            return False
        try:
            self.ctrl_req.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.ctrl_req.with_suffix(".tmp")
            tmp.write_text(f"{cmd}\n", encoding="utf-8")
            os.replace(tmp, self.ctrl_req)
            return True
        except OSError:
            return False

    def _engine_status(self) -> tuple[str, int]:
        if self.rec_active:
            rem = max(0, int(round(self.rec_end_at - time.monotonic())))
            elapsed = max(0, int(round(self.rec_total_sec)) - rem)
            return f"REC {elapsed}/{int(round(self.rec_total_sec))}s", self._attr(5, curses.A_BOLD)
        if self.ogg_converting:
            return "OGG...", self._attr(4, curses.A_BOLD)
        if self.pending_write:
            return "SYNCING", self._attr(4, curses.A_BOLD)
        if self.paused:
            return "PAUSED", self._attr(4, curses.A_BOLD)
        if self.muted:
            return "MUTED", self._attr(5, curses.A_BOLD)
        if self.engine_log is None or not self.engine_log.exists():
            return "LIVE", self._attr(3, curses.A_BOLD)
        try:
            tail = self.engine_log.read_text(encoding="utf-8", errors="replace")[-1200:]
        except OSError:
            return "LIVE", self._attr(3, curses.A_BOLD)
        if "SPACE_PATCH_ERROR" in tail:
            # Only flag error if it's after the most recent successful load
            err_idx = tail.rfind("SPACE_PATCH_ERROR")
            ok_idx = tail.rfind("SPACE_PATCH_LOADED")
            if err_idx > ok_idx:
                return "PATCH ERR", self._attr(5, curses.A_BOLD)
        return "LIVE", self._attr(3, curses.A_BOLD)

    def _poll_telemetry(self) -> bool:
        changed = self.rec_active or self.ogg_converting or (self.ogg_result is not None)
        if self.ogg_result is not None:
            ok, ogg_name, err = self.ogg_result
            self.ogg_result = None
            self.ogg_converting = False
            if ok:
                self.set_status(f"Rendered -> recordings/{self.rec_out_name} + {ogg_name}", 6.0)
            else:
                self.set_status(f"WAV ok ({self.rec_out_name}), OGG failed: {err}", 6.0)
            changed = True

        if self.engine_log is None or not self.engine_log.exists():
            return changed
        try:
            tail = self.engine_log.read_text(encoding="utf-8", errors="replace")[-4096:]
        except OSError:
            return changed

        # Recording completion check (read strictly past offset captured at trigger time)
        if self.rec_active:
            try:
                raw = self.engine_log.read_bytes()
                if len(raw) < self.rec_log_offset:
                    self.rec_log_offset = 0
                rec_slice = raw[self.rec_log_offset:].decode("utf-8", errors="replace")
            except OSError:
                rec_slice = ""

            if not self.rec_started_in_log and "SPACE_REC_START:" in rec_slice:
                self.rec_started_in_log = True
                self.rec_end_at = time.monotonic() + self.rec_total_sec
                changed = True

            if "SPACE_REC_DONE:" in rec_slice:
                self.rec_active = False
                self.rec_started_in_log = False
                if self.rec_ogg_quality is not None:
                    wav_path = self.recordings_dir / self.rec_out_name
                    ogg_path = wav_path.with_suffix(".ogg")
                    ogg_name = ogg_path.name
                    q = self.rec_ogg_quality
                    self.ogg_converting = True
                    self.set_status(f"WAV done -> converting to recordings/{ogg_name}...", 10.0)

                    def _worker() -> None:
                        ok, err = convert_wav_to_ogg(wav_path, ogg_path, q)
                        self.ogg_result = (ok, ogg_name, err)

                    threading.Thread(target=_worker, daemon=True).start()
                else:
                    self.set_status(f"Rendered -> recordings/{self.rec_out_name}", 5.0)
                changed = True
            elif time.monotonic() > self.rec_end_at + 15.0:
                self.rec_active = False
                self.rec_started_in_log = False
                self.set_status(f"Render timed out waiting for engine confirmation ({self.rec_out_name}).", 6.0)
                changed = True

        # Only parse loop positions emitted after the most recent patch load
        load_idx = tail.rfind("SPACE_PATCH_LOADED")
        recent = tail[load_idx:] if load_idx != -1 else tail

        old = (self.loop_block, self.loop_semi, self.loop_oct, self.loop_energy, self.loop_chord)
        state_matches = _TELEM_STATE_RE.findall(recent)
        if state_matches:
            blk, semi, oct_v, eng = state_matches[-1]
            self.loop_block = blk
            self.loop_semi = semi
            self.loop_oct = oct_v
            try:
                self.loop_energy = float(eng)
            except ValueError:
                pass
        else:
            self.loop_block = ""
            self.loop_energy = None

        chord_matches = _TELEM_CHORD_RE.findall(recent)
        if chord_matches and self.state.chords_enabled:
            self.loop_chord = chord_matches[-1]
        else:
            self.loop_chord = ""

        new = (self.loop_block, self.loop_semi, self.loop_oct, self.loop_energy, self.loop_chord)
        return changed or (new != old)

    def _push_history(self) -> None:
        self.history.append(self.state.clone())
        if len(self.history) > 40:
            self.history.pop(0)

    def _ensure_visible(self, body_h: int) -> None:
        row_idx = self.selectable[self.sel_pos]
        # Keep section header above the very first visible item when moving up
        target_top = row_idx - 1 if (row_idx > 0 and self.rows[row_idx - 1].kind == "header") else row_idx
        if target_top < self.scroll:
            self.scroll = max(0, target_top)
        if row_idx >= self.scroll + body_h:
            self.scroll = max(0, row_idx - body_h + 1)

    def draw(self) -> None:
        self.stdscr.erase()
        max_y, max_x = self.stdscr.getmaxyx()
        if max_y < 8 or max_x < 36:
            safe_addstr(self.stdscr, 0, 0, "Terminal too small (need >= 36x8).")
            self.stdscr.refresh()
            return

        # Header (3 lines: title + live loop bar + divider)
        status_label, status_attr = self._engine_status()
        dirty = "*" if self.state.dirty else ""
        active_cnt = (
            sum(1 for ls in self.state.layers.values() if ls.enabled)
            + (1 if self.state.chords_enabled else 0)
            + (1 if self.state.motif_enabled else 0)
        )
        total_cnt = len(ts.LAYER_NAMES) + 2
        active_tag = "ALL MUTED" if active_cnt == 0 else f"Active {active_cnt}/{total_cnt}"
        title = f" SPACE STUDIO  |  {self.state.source}{dirty}  ({active_tag}) "
        safe_addstr(self.stdscr, 0, 0, title, self._attr(1, curses.A_BOLD))
        st_x = max(0, max_x - len(status_label) - 2)
        if st_x > len(title) + 1:
            safe_addstr(self.stdscr, 0, st_x, status_label, status_attr)

        loop_parts: list[str] = []
        if self.loop_block:
            try:
                semi_i = int(self.loop_semi)
                shift_tag = f" ({semi_i:+d}st)" if semi_i != 0 else ""
            except ValueError:
                shift_tag = ""
            loop_parts.append(f"Block {self.loop_block}{shift_tag}")
        if self.loop_energy is not None:
            loop_parts.append(f"Dyn {int(round(self.loop_energy * 100))}%")
        if self.loop_chord and self.state.chords_enabled:
            loop_parts.append(f"Chord {self.loop_chord}")
        loop_line = " Loop: " + ("  |  ".join(loop_parts) if loop_parts else "starting...")
        safe_addstr(self.stdscr, 1, 0, loop_line, self._attr(1) | curses.A_DIM)
        safe_addstr(self.stdscr, 2, 0, "-" * (max_x - 1), self._attr(1))

        # Body & wrapped footer sizing
        body_top = 3
        cur_row_idx = self.selectable[self.sel_pos]
        cur_row = self.rows[cur_row_idx]
        now = time.monotonic()
        if now < self.status_until:
            msg = self.status_msg
            msg_attr = 0
        elif self.pending_write:
            msg = "Syncing audio..."
            msg_attr = self._attr(4)
        else:
            msg = (cur_row.hint_fn(self.state) if cur_row.hint_fn else cur_row.hint) or self.status_msg
            msg_attr = 0

        msg_lines = textwrap.wrap(msg, width=max(1, max_x - 3)) or [""]
        max_msg_lines = max(1, min(3, max_y - body_top - 3))
        if len(msg_lines) > max_msg_lines:
            msg_lines = msg_lines[:max_msg_lines]

        locked = self._is_render_locked()
        if locked:
            banner = (
                " [LOCKED] Converting WAV to OGG — all controls disabled until done "
                if self.ogg_converting
                else " [LOCKED] Rendering from 0.0s — all controls disabled until done "
            )
            key_lines = textwrap.wrap(banner, width=max(1, max_x - 1)) or [banner]
        else:
            key_lines = _wrap_tokens(FOOTER_KEY_ITEMS, max_x - 1)
        max_footer_keys = max(1, max_y - body_top - 2 - len(msg_lines))
        if len(key_lines) > max_footer_keys:
            key_lines = key_lines[:max_footer_keys]
        footer_h = 1 + len(key_lines) + len(msg_lines)
        body_h = max(1, max_y - body_top - footer_h)
        self._ensure_visible(body_h)

        label_w = min(22, max(16, max_x // 3))

        for off in range(body_h):
            r_idx = self.scroll + off
            if r_idx >= len(self.rows):
                break
            row = self.rows[r_idx]
            y = body_top + off
            if row.kind == "header":
                hlabel = row.value_fn(self.state) if row.value_fn else row.label
                hdr = f" -- {hlabel} " + "-" * max(0, max_x - len(hlabel) - 6)
                safe_addstr(self.stdscr, y, 0, hdr, self._attr(6, curses.A_BOLD) | (curses.A_DIM if locked else 0))
            else:
                val = row.value_fn(self.state) if row.value_fn else ""
                is_sel = (not locked) and (r_idx == cur_row_idx)
                is_dim = locked or bool(row.dim_fn and row.dim_fn(self.state))
                prefix = " > " if is_sel else "   "
                arrows = (" < " + val + " >") if (is_sel and not row.is_bool) else ("   " + val)
                if is_sel:
                    line = f"{prefix}{row.label:<{label_w}}{arrows}"
                    line = line.ljust(max_x - 1)
                    safe_addstr(self.stdscr, y, 0, line, self._attr(2, curses.A_BOLD))
                else:
                    lbl_attr = curses.A_DIM if is_dim else 0
                    safe_addstr(self.stdscr, y, 0, f"{prefix}{row.label:<{label_w}}", lbl_attr)
                    val_attr = curses.A_DIM if is_dim else 0
                    if not is_dim:
                        if val.startswith("ON"):
                            val_attr = self._attr(3, curses.A_BOLD)
                        elif val.startswith("OFF"):
                            val_attr = curses.A_DIM
                    safe_addstr(self.stdscr, y, len(prefix) + label_w, arrows, val_attr)

        # Footer
        fy = max_y - footer_h
        safe_addstr(self.stdscr, fy, 0, "-" * (max_x - 1), self._attr(1))
        key_attr = self._attr(4, curses.A_BOLD) if locked else curses.A_DIM
        for i, kline in enumerate(key_lines):
            safe_addstr(self.stdscr, fy + 1 + i, 0, kline, key_attr)
        for i, mline in enumerate(msg_lines):
            safe_addstr(self.stdscr, fy + 1 + len(key_lines) + i, 1, mline, msg_attr)

        self.stdscr.refresh()

    def _list_presets(self) -> list[Path]:
        items: list[Path] = []
        if self.patch_file.exists():
            items.append(self.patch_file)
        if self.presets_dir.exists():
            for p in sorted(self.presets_dir.glob("*.scd")):
                if p.is_file() and p.resolve() != self.patch_file.resolve():
                    items.append(p)
        return items

    def modal_load_preset(self) -> None:
        presets = self._list_presets()
        if not presets:
            self.set_status("No presets found.")
            return
        idx = 0
        scroll = 0
        self.stdscr.nodelay(False)
        try:
            while True:
                max_y, max_x = self.stdscr.getmaxyx()
                box_w = min(max(36, max_x - 6), 72)
                box_h = min(max(8, max_y - 4), len(presets) + 5)
                sy = max(0, (max_y - box_h) // 2)
                sx = max(0, (max_x - box_w) // 2)
                win = curses.newwin(box_h, box_w, sy, sx)
                win.keypad(True)
                win.box()
                safe_addstr(win, 0, 2, " Load Preset (Enter=Load, Esc=Cancel) ", self._attr(1, curses.A_BOLD))

                list_h = max(1, box_h - 3)
                if idx < scroll:
                    scroll = idx
                if idx >= scroll + list_h:
                    scroll = idx - list_h + 1

                for off in range(list_h):
                    pi = scroll + off
                    if pi >= len(presets):
                        break
                    p = presets[pi]
                    label = p.name if p.parent == self.patch_file.parent else f"presets/{p.name}"
                    line = f" {label} ".ljust(box_w - 2)
                    attr = self._attr(2, curses.A_BOLD) if pi == idx else 0
                    safe_addstr(win, 1 + off, 1, line, attr)

                win.refresh()
                ch = win.getch()
                if ch in (curses.KEY_UP, ord("k")):
                    idx = (idx - 1) % len(presets)
                elif ch in (curses.KEY_DOWN, ord("j")):
                    idx = (idx + 1) % len(presets)
                elif ch in (10, 13, curses.KEY_ENTER):
                    chosen = presets[idx]
                    self._push_history()
                    try:
                        self.state = ts.PatchState.from_file(chosen)
                        self._send_ctrl("resetpos")
                        self._write_live_now()
                        self.set_status(f"Loaded {chosen.name} -> crossfading live", 4.0)
                    except Exception as exc:  # noqa: BLE001
                        self.set_status(f"Load failed: {exc}", 5.0)
                    return
                elif ch in (27, ord("q"), ord("Q")):
                    self.set_status("Load cancelled.")
                    return
        finally:
            self.stdscr.nodelay(True)

    def modal_save_preset(self) -> None:
        default_name = f"seed_{self.state.seed}.scd"
        if self.state.source == self.patch_file.name:
            default_name = "custom_patch.scd"
        elif self.state.source.endswith(".scd"):
            default_name = self.state.source
        buf = list(default_name)

        self.stdscr.nodelay(False)
        try:
            curses.curs_set(1)
        except curses.error:
            pass
        try:
            while True:
                max_y, max_x = self.stdscr.getmaxyx()
                box_w = min(max(38, max_x - 6), 68)
                box_h = 7
                sy = max(0, (max_y - box_h) // 2)
                sx = max(0, (max_x - box_w) // 2)
                win = curses.newwin(box_h, box_w, sy, sx)
                win.keypad(True)
                win.box()
                safe_addstr(win, 0, 2, " Save Preset to presets/ ", self._attr(1, curses.A_BOLD))
                safe_addstr(win, 2, 2, "Filename: ")
                name_str = "".join(buf)
                field_w = max(10, box_w - 14)
                shown = name_str[-field_w:]
                safe_addstr(win, 2, 12, shown.ljust(field_w), curses.A_REVERSE)
                preview_name = name_str.strip()
                if preview_name:
                    if not preview_name.endswith(".scd"):
                        preview_name += ".scd"
                    preview_name = Path(preview_name).name
                    exists = (self.presets_dir / preview_name).exists()
                    target_msg = f"Target: presets/{preview_name}" + (" [EXISTS - will overwrite]" if exists else "")
                    safe_addstr(win, 3, 2, target_msg, self._attr(4) if exists else curses.A_DIM)
                safe_addstr(win, 5, 2, "[Enter] Save   [Esc] Cancel", curses.A_DIM)
                try:
                    win.move(2, 12 + min(len(shown), field_w - 1))
                except curses.error:
                    pass
                win.refresh()

                ch = win.getch()
                if ch in (10, 13, curses.KEY_ENTER):
                    fname = "".join(buf).strip()
                    if not fname:
                        self.set_status("Save cancelled (empty filename).")
                        return
                    if not fname.endswith(".scd"):
                        fname += ".scd"
                    fname = Path(fname).name
                    self.presets_dir.mkdir(parents=True, exist_ok=True)
                    dest = self.presets_dir / fname
                    try:
                        dest.write_text(self.state.to_scd(), encoding="utf-8")
                        self.state.source = fname
                        self.state.dirty = False
                        self.set_status(f"Saved -> presets/{fname}", 4.5)
                    except OSError as exc:
                        self.set_status(f"Save failed: {exc}", 5.0)
                    return
                elif ch == 27:
                    self.set_status("Save cancelled.")
                    return
                elif ch in (curses.KEY_BACKSPACE, 127, 8):
                    if buf:
                        buf.pop()
                elif 32 <= ch <= 126:
                    if len(buf) < 80:
                        buf.append(chr(ch))
        finally:
            try:
                curses.curs_set(0)
            except curses.error:
                pass
            self.stdscr.nodelay(True)

    def modal_render_wav(self) -> None:
        if self.rec_active:
            self.set_status("Recording already in progress...", 3.0)
            return
        if self.ogg_converting:
            self.set_status("OGG conversion in progress...", 3.0)
            return
        if self.paused:
            self.set_status("Playback is paused — press [Space] to resume before rendering.", 4.0)
            return
        if self.muted:
            self.set_status("Audio is muted — press [m] to unmute before rendering.", 4.0)
            return
        if self.render_req is None:
            self.set_status("Render trigger not configured.", 4.0)
            return

        default_name = f"seed_{self.state.seed}.wav"
        if self.state.source == self.patch_file.name:
            default_name = "custom_patch.wav"
        elif self.state.source.endswith(".scd"):
            default_name = self.state.source[:-4] + ".wav"
        loop_sec = self.state.full_loop_seconds()
        name_buf = list(default_name)
        sec_buf = list(str(loop_sec))
        ogg_idx = self.rec_ogg_idx
        focus = 0  # 0=filename, 1=seconds, 2=also ogg

        self.stdscr.nodelay(False)
        try:
            while True:
                try:
                    curses.curs_set(1 if focus in (0, 1) else 0)
                except curses.error:
                    pass
                max_y, max_x = self.stdscr.getmaxyx()
                box_w = min(max(44, max_x - 6), 68)
                box_h = 11
                sy = max(0, (max_y - box_h) // 2)
                sx = max(0, (max_x - box_w) // 2)
                win = curses.newwin(box_h, box_w, sy, sx)
                win.keypad(True)
                win.box()
                safe_addstr(win, 0, 2, " Render WAV to recordings/ ", self._attr(1, curses.A_BOLD))

                field_w = max(10, box_w - 14)
                name_str = "".join(name_buf)
                sec_str = "".join(sec_buf)
                safe_addstr(win, 2, 2, "Filename: ", self._attr(1, curses.A_BOLD) if focus == 0 else 0)
                safe_addstr(win, 2, 12, name_str[-field_w:].ljust(field_w), curses.A_REVERSE if focus == 0 else 0)

                safe_addstr(win, 3, 2, "Seconds : ", self._attr(1, curses.A_BOLD) if focus == 1 else 0)
                safe_addstr(win, 3, 12, sec_str.ljust(min(10, field_w)), curses.A_REVERSE if focus == 1 else 0)
                if 12 + 12 < box_w - 2:
                    safe_addstr(win, 3, 24, f"(1 loop = {loop_sec}s)", curses.A_DIM)

                _ogg_key, ogg_label, ogg_q = OGG_QUALITY_OPTIONS[ogg_idx]
                ogg_disp = f"< {ogg_label} >"
                safe_addstr(win, 4, 2, "Also OGG: ", self._attr(1, curses.A_BOLD) if focus == 2 else 0)
                safe_addstr(win, 4, 12, ogg_disp.ljust(min(24, field_w)), curses.A_REVERSE if focus == 2 else 0)

                preview_name = name_str.strip()
                if preview_name:
                    if not preview_name.endswith(".wav"):
                        preview_name += ".wav"
                    preview_name = Path(preview_name).name
                    exists = (self.recordings_dir / preview_name).exists()
                    ogg_suffix = f" + {Path(preview_name).stem}.ogg" if ogg_q is not None else ""
                    target_msg = f"Target: recordings/{preview_name}{ogg_suffix}" + (" [EXISTS - overwrite]" if exists else "")
                    safe_addstr(win, 6, 2, target_msg, self._attr(4) if exists else curses.A_DIM)

                safe_addstr(win, 8, 2, "[Tab/Up/Dn] Field  [L/R] OGG  [Enter] Render  [Esc] Cancel", curses.A_DIM)
                try:
                    if focus == 0:
                        win.move(2, 12 + min(len(name_str[-field_w:]), field_w - 1))
                    elif focus == 1:
                        win.move(3, 12 + min(len(sec_str), 9))
                except curses.error:
                    pass
                win.refresh()

                ch = win.getch()
                if ch in (9, curses.KEY_DOWN):
                    focus = (focus + 1) % 3
                elif ch == curses.KEY_UP:
                    focus = (focus - 1) % 3
                elif focus == 2 and ch in (curses.KEY_LEFT, ord("h"), ord("-")):
                    ogg_idx = (ogg_idx - 1) % len(OGG_QUALITY_OPTIONS)
                elif focus == 2 and ch in (curses.KEY_RIGHT, ord("l"), ord("+"), ord(" ")):
                    ogg_idx = (ogg_idx + 1) % len(OGG_QUALITY_OPTIONS)
                elif ch in (10, 13, curses.KEY_ENTER):
                    fname = "".join(name_buf).strip()
                    if not fname:
                        self.set_status("Render cancelled (empty filename).")
                        return
                    if not fname.endswith(".wav"):
                        fname += ".wav"
                    fname = Path(fname).name
                    try:
                        sec = float("".join(sec_buf).strip() or "0")
                    except ValueError:
                        sec = 0.0
                    if sec < 4.0 or sec > 3600.0:
                        self.set_status("Duration must be between 4 and 3600 seconds.", 4.0)
                        return
                    if self.pending_write:
                        try:
                            self._write_live_now()
                        except OSError:
                            pass
                    self.recordings_dir.mkdir(parents=True, exist_ok=True)
                    out_path = self.recordings_dir / fname
                    try:
                        if self.engine_log is not None and self.engine_log.exists():
                            self.rec_log_offset = self.engine_log.stat().st_size
                        else:
                            self.rec_log_offset = 0
                        self.rec_started_in_log = False
                        self.loop_block = ""
                        self.loop_chord = ""
                        self.loop_energy = None
                        self.render_req.parent.mkdir(parents=True, exist_ok=True)
                        tmp = self.render_req.with_suffix(".tmp")
                        tmp.write_text(f"{sec}\n{out_path}\n", encoding="utf-8")
                        os.replace(tmp, self.render_req)
                        self.rec_active = True
                        self.rec_total_sec = sec
                        self.rec_end_at = time.monotonic() + sec
                        self.rec_out_name = fname
                        self.rec_ogg_idx = ogg_idx
                        self.rec_ogg_quality = ogg_q
                        ogg_note = f" + .ogg" if ogg_q is not None else ""
                        self.set_status(f"Rendering {int(round(sec))}s from 0.0s -> recordings/{fname}{ogg_note}...", 4.5)
                    except OSError as exc:
                        self.set_status(f"Render trigger failed: {exc}", 5.0)
                    return
                elif ch == 27:
                    self.set_status("Render cancelled.")
                    return
                elif ch in (curses.KEY_BACKSPACE, 127, 8):
                    if focus == 0 and name_buf:
                        name_buf.pop()
                    elif focus == 1 and sec_buf:
                        sec_buf.pop()
                elif 32 <= ch <= 126:
                    if focus == 0 and len(name_buf) < 80:
                        name_buf.append(chr(ch))
                    elif focus == 1 and chr(ch).isdigit() and len(sec_buf) < 4:
                        sec_buf.append(chr(ch))
        finally:
            try:
                curses.curs_set(0)
            except curses.error:
                pass
            self.stdscr.nodelay(True)

    def edit_external(self) -> None:
        editor = pick_editor()
        if not editor:
            self.set_status("No editor found (set $EDITOR or install nano).", 4.0)
            return
        pre_edit = self.state.clone()
        self._write_live_now()
        curses.def_prog_mode()
        curses.endwin()
        try:
            subprocess.call([editor, str(self.live_patch)])
        finally:
            curses.reset_prog_mode()
            self.stdscr.refresh()
            try:
                curses.curs_set(0)
            except curses.error:
                pass
        if self.engine_log is not None:
            time.sleep(0.45)
        status_label, _ = self._engine_status()
        self._push_history()
        self.history[-1] = pre_edit
        if status_label == "PATCH ERR":
            self.set_status("PATCH ERR in edited file — press [e] to fix or [p] to revert", 6.0)
            return
        try:
            self.state = ts.PatchState.from_file(self.live_patch)
            self.state.dirty = True
            if self.session_file is not None:
                try:
                    content = self.state.to_scd(muted=False)
                    self.session_file.parent.mkdir(parents=True, exist_ok=True)
                    stmp = self.session_file.with_suffix(".scd.tmp")
                    stmp.write_text(content, encoding="utf-8")
                    os.replace(stmp, self.session_file)
                except OSError:
                    pass
            custom = self.state.custom_sections()
            if custom:
                self.set_status(
                    f"Reloaded edits (preserved custom: {', '.join(custom)}).", 4.5
                )
            else:
                self.set_status("Reloaded edits from editor.", 3.5)
        except Exception as exc:  # noqa: BLE001
            self.set_status(f"Editor reload warning: {exc}", 4.5)

    def run(self) -> int:
        self.stdscr.keypad(True)
        self.stdscr.nodelay(True)
        self.draw()

        while True:
            if self.pending_write and not self._is_render_locked() and time.monotonic() >= self.write_at:
                try:
                    self._write_live_now()
                except OSError as exc:
                    self.set_status(f"Write error: {exc}", 4.0)
                self.draw()

            ch = self.stdscr.getch()
            if ch == -1:
                now = time.monotonic()
                if now - self.last_telem_poll >= 0.4:
                    self.last_telem_poll = now
                    if self._poll_telemetry():
                        self.draw()
                time.sleep(0.03)
                continue

            if ch == curses.KEY_RESIZE:
                self.draw()
                continue

            if self._is_render_locked():
                self.set_status(
                    "Converting WAV to OGG — controls disabled until done."
                    if self.ogg_converting
                    else "Rendering in progress — controls disabled until done.",
                    2.5,
                )
                self.draw()
                continue

            row = self.rows[self.selectable[self.sel_pos]]

            if ch in (ord("q"), ord("Q")):
                if self.pending_write:
                    try:
                        self._write_live_now()
                    except OSError:
                        pass
                return 0
            elif ch in (curses.KEY_UP, ord("k")):
                self.sel_pos = (self.sel_pos - 1) % len(self.selectable)
            elif ch in (curses.KEY_DOWN, ord("j")):
                self.sel_pos = (self.sel_pos + 1) % len(self.selectable)
            elif ch == curses.KEY_LEFT:
                if row.adjust_fn:
                    replaced = row.replaces_custom_fn(self.state) if row.replaces_custom_fn else None
                    if row.pushes_history or replaced:
                        self._push_history()
                    if row.pushes_history:
                        self._send_ctrl("resetpos")
                    row.adjust_fn(self.state, -1)
                    if replaced:
                        self.set_status(f"Replaced custom {replaced} (press [p] to undo)", 4.0)
                    self._schedule_write()
            elif ch == curses.KEY_RIGHT:
                if row.adjust_fn:
                    replaced = row.replaces_custom_fn(self.state) if row.replaces_custom_fn else None
                    if row.pushes_history or replaced:
                        self._push_history()
                    if row.pushes_history:
                        self._send_ctrl("resetpos")
                    row.adjust_fn(self.state, 1)
                    if replaced:
                        self.set_status(f"Replaced custom {replaced} (press [p] to undo)", 4.0)
                    self._schedule_write()
            elif ch in (ord("["), ord("-")):
                fn = row.secondary_adjust_fn or row.adjust_fn
                if fn:
                    if row.pushes_history and row.secondary_adjust_fn is None:
                        self._push_history()
                        self._send_ctrl("resetpos")
                    fn(self.state, -1)
                    self._schedule_write()
            elif ch in (ord("]"), ord("+"), ord("=")):
                fn = row.secondary_adjust_fn or row.adjust_fn
                if fn:
                    if row.pushes_history and row.secondary_adjust_fn is None:
                        self._push_history()
                        self._send_ctrl("resetpos")
                    fn(self.state, 1)
                    self._schedule_write()
            elif ch == ord(" "):
                if self.pending_write:
                    try:
                        self._write_live_now()
                    except OSError:
                        pass
                self.paused = not self.paused
                self._send_ctrl("pause" if self.paused else "resume")
                self.set_status(
                    "Paused (press [Space] to resume)" if self.paused else "Resumed playback",
                    3.0,
                )
            elif ch == ord("."):
                if self.pending_write:
                    try:
                        self._write_live_now()
                    except OSError:
                        pass
                self.paused = False
                self._send_ctrl("restart")
                self.loop_block = ""
                self.loop_chord = ""
                self.set_status("Restarted from beginning of loop.", 3.0)
            elif ch == 9:
                if self.pending_write:
                    try:
                        self._write_live_now()
                    except OSError:
                        pass
                self.paused = False
                self._send_ctrl("nextblock")
                self.set_status("Jumped to next block.", 2.5)
            elif ch in (10, 13, curses.KEY_ENTER):
                if row.toggle_fn:
                    row.toggle_fn(self.state)
                    self._schedule_write()
                elif row.adjust_fn:
                    if row.pushes_history:
                        self._push_history()
                        self._send_ctrl("resetpos")
                    row.adjust_fn(self.state, 1)
                    self._schedule_write()
            elif ch in (ord("m"), ord("M")):
                self.muted = not self.muted
                self._write_live_now()
                self.set_status(
                    "Muted audio (press [m] to unmute)" if self.muted else "Unmuted audio",
                    3.0,
                )
            elif ch in (ord("r"), ord("R")):
                self._push_history()
                new_seed = ts.PatchState.new_random_seed()
                self.state = ts.PatchState.from_seed(new_seed, mood=self.mood_filter)
                self._send_ctrl("resetpos")
                self._write_live_now()
                self.set_status(
                    f"Randomized seed {new_seed} ({self.state.mood.title()}, {self.state.root_name} {lib.SCALE_LABELS.get(self.state.scale_name, self.state.scale_name)})",
                    3.5,
                )
            elif ch in (ord("p"), ord("P"), curses.KEY_BACKSPACE, 127, 8):
                if self.history:
                    self.state = self.history.pop()
                    self._write_live_now()
                    self.set_status(f"Restored {self.state.source}", 3.0)
                else:
                    self.set_status("History is empty.")
            elif ch in (ord("l"), ord("L")):
                self.modal_load_preset()
            elif ch in (ord("s"), ord("S")):
                self.modal_save_preset()
            elif ch in (ord("w"), ord("W")):
                self.modal_render_wav()
            elif ch in (ord("e"), ord("E")):
                self.edit_external()
            elif ch == curses.KEY_RESIZE:
                pass

            self.draw()


def main() -> int:
    parser = argparse.ArgumentParser(description="Live curses TUI for Audio-as-Code.")
    parser.add_argument("--live-patch", required=True, help="Path to active live .scd file")
    parser.add_argument("--engine-log", default=None, help="Path to sclang engine log")
    parser.add_argument("--presets-dir", required=True, help="Directory containing presets")
    parser.add_argument("--patch-file", required=True, help="Path to root patch.scd")
    parser.add_argument("--seed", default=None, help="Initial seed")
    parser.add_argument("--mood", default="auto", choices=("auto",) + ts.MOOD_NAMES)
    parser.add_argument("--load", default=None, help="Initial preset file to load")
    parser.add_argument("--session-file", default=None, help="Path for autosaving live session")
    parser.add_argument("--render-req", default=None, help="Path for live WAV render trigger file")
    parser.add_argument("--ctrl-req", default=None, help="Path for live transport control trigger file")
    parser.add_argument("--recordings-dir", default=None, help="Directory for rendered WAV files")
    args = parser.parse_args()

    live_patch = Path(args.live_patch)
    engine_log = Path(args.engine_log) if args.engine_log else None
    presets_dir = Path(args.presets_dir)
    patch_file = Path(args.patch_file)
    session_file = Path(args.session_file) if args.session_file else None
    render_req = Path(args.render_req) if args.render_req else None
    ctrl_req = Path(args.ctrl_req) if args.ctrl_req else None
    recordings_dir = Path(args.recordings_dir) if args.recordings_dir else (presets_dir.parent / "recordings")

    if args.load:
        load_path = Path(args.load)
        initial = ts.PatchState.from_file(load_path)
        if session_file is not None and load_path.resolve() == session_file.resolve():
            initial.source = f"session:{initial.seed}"
    else:
        seed = args.seed if args.seed is not None else ts.PatchState.new_random_seed()
        initial = ts.PatchState.from_seed(seed, mood=args.mood)

    def _run(stdscr: curses.window) -> int:
        app = SpaceTUI(
            stdscr,
            live_patch,
            engine_log,
            presets_dir,
            patch_file,
            initial,
            mood_filter=args.mood,
            session_file=session_file,
            render_req=render_req,
            ctrl_req=ctrl_req,
            recordings_dir=recordings_dir,
        )
        return app.run()

    return curses.wrapper(_run)


if __name__ == "__main__":
    raise SystemExit(main())
