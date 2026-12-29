#!/usr/bin/env python3
"""Interactive curses TUI for live ambient space synthesis.

Controls:
  Up / Down (j/k)         Select field
  Left / Right ([ - / ] +) Cycle variants / adjust value / toggle
  Space / Enter           Toggle ON/OFF or step forward
  r                       Randomize new seed
  p / Backspace           Previous state in history
  l                       Load preset (modal browser)
  s                       Save preset (modal filename prompt)
  e                       Edit live patch in $EDITOR / nano
  q                       Quit
"""

from __future__ import annotations

import argparse
import curses
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from typing import Callable

_SPACE_DIR = str(Path(__file__).resolve().parent)
if _SPACE_DIR not in sys.path:
    sys.path.insert(0, _SPACE_DIR)

import generate_random as gr  # noqa: E402
import tui_state as ts  # noqa: E402


DEBOUNCE_SEC = 0.18

FOOTER_KEY_ITEMS: tuple[str, ...] = (
    "[Up/Dn] Field",
    "[Lt/Rt] Cycle",
    "[Space] Toggle",
    "[r] Rand",
    "[p] Prev",
    "[l] Load",
    "[s] Save",
    "[e] Edit",
    "[q] Quit",
)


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
        is_bool: bool = False,
        layer_name: str | None = None,
    ) -> None:
        self.kind = kind  # "header" or "field"
        self.label = label
        self.value_fn = value_fn
        self.adjust_fn = adjust_fn
        self.is_bool = is_bool
        self.layer_name = layer_name


def _ascii_bar(val: float, max_val: float, width: int = 12) -> str:
    frac = max(0.0, min(1.0, val / max_val if max_val > 0 else 0.0))
    filled = int(round(frac * width))
    return "[" + ("#" * filled) + ("-" * (width - filled)) + "]"


def build_rows() -> list[Row]:
    rows: list[Row] = [
        Row("header", "SCENE"),
        Row(
            "field",
            "Mood",
            lambda s: f"{s.mood}",
            lambda s, d: s.cycle_mood(d),
        ),
        Row(
            "field",
            "Mode",
            lambda s: f"{s.scale_name}",
            lambda s, d: s.cycle_scale(d),
        ),
        Row(
            "field",
            "Root Key",
            lambda s: f"{s.root_name} ({gr.fmt(s.root_hz)} Hz)",
            lambda s, d: s.cycle_key(d),
        ),
        Row(
            "field",
            "BPM",
            lambda s: f"{s.bpm}",
            lambda s, d: s.adjust_bpm(d),
        ),
        Row(
            "field",
            "Blocks Arc",
            lambda s: f"{s.arc_name}",
            lambda s, d: s.cycle_blocks_arc(d),
        ),
        Row(
            "field",
            "Energy Arc",
            lambda s: f"{s.energy_name}",
            lambda s, d: s.cycle_energy_arc(d),
        ),
        Row(
            "field",
            "Reverb Mix",
            lambda s: f"{int(round(s.space_mix * 100)):3d}%  {_ascii_bar(s.space_mix, 1.0, 10)}",
            lambda s, d: s.adjust_space_mix(0.05 * d),
        ),
        Row("header", "CHORDS"),
        Row(
            "field",
            "Chords",
            lambda s: "ON" if s.chords_enabled else "OFF (muted)",
            lambda s, _d: s.toggle_chords(),
            is_bool=True,
        ),
        Row(
            "field",
            "Chord Pattern",
            lambda s: ("custom" if s.custom_chords_block else s.chord_prog_name),
            lambda s, d: s.cycle_chord_pattern(d),
        ),
        Row(
            "field",
            "Chord Voice",
            lambda s: f"\\{s.chord_voice}",
            lambda s, d: s.cycle_chord_voice(d),
        ),
        Row(
            "field",
            "Chord Register",
            lambda s: f"{s.chord_register}",
            lambda s, d: s.cycle_chord_register(d),
        ),
        Row(
            "field",
            "Chord Cadence",
            lambda s: f"{s.chord_cadence}",
            lambda s, d: s.cycle_chord_cadence(d),
        ),
        Row("header", "MOTIF / ARP"),
        Row(
            "field",
            "Motif / Arp",
            lambda s: "ON" if s.motif_enabled else "OFF (muted)",
            lambda s, _d: s.toggle_motif(),
            is_bool=True,
        ),
        Row(
            "field",
            "Motif Pattern",
            lambda s: (
                "custom"
                if s.custom_motif_block
                else f"{s.motif_pat_name} [{s.motif_style}]"
            ),
            lambda s, d: s.cycle_motif_pattern(d),
        ),
        Row(
            "field",
            "Motif Voice",
            lambda s: f"\\{s.motif_voice}",
            lambda s, d: s.cycle_motif_voice(d),
        ),
        Row("header", "TEXTURES"),
        Row(
            "field",
            "Texture Master",
            lambda s: f"{int(round(s.texture_master_vol * 100)):3d}%  {_ascii_bar(s.texture_master_vol, 1.5, 12)}",
            lambda s, d: s.adjust_texture_master_vol(0.05 * d),
        ),
    ]

    for lname, band in ts.ALL_LAYERS:
        def _val(s: ts.PatchState, ln: str = lname) -> str:
            ls = s.layers.get(ln)
            if ls is None:
                return "OFF"
            eff = ls.effective_level(s.texture_master_vol)
            if ls.enabled:
                return f"ON   lvl {gr.fmt(eff)}"
            return f"OFF  (base {gr.fmt(ls.base_level)})"

        def _adj(s: ts.PatchState, _d: int, ln: str = lname) -> None:
            s.toggle_layer(ln)

        rows.append(
            Row("field", f"[{band:3s}] {lname}", _val, _adj, is_bool=True, layer_name=lname)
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
    ) -> None:
        self.stdscr = stdscr
        self.live_patch = live_patch
        self.engine_log = engine_log
        self.presets_dir = presets_dir
        self.patch_file = patch_file
        self.state = initial_state
        self.history: list[ts.PatchState] = []

        self.rows = build_rows()
        self.selectable = [i for i, r in enumerate(self.rows) if r.kind == "field"]
        self.sel_pos = 0
        self.scroll = 0

        self.pending_write = False
        self.write_at = 0.0
        self.status_msg = "Ready. Use Up/Down to select, Left/Right to cycle."
        self.status_until = 0.0

        self.has_colors = False
        self._init_colors()
        self._write_live_now()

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
        content = self.state.to_scd()
        self.live_patch.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.live_patch.with_suffix(".scd.tmp")
        tmp.write_text(content, encoding="utf-8")
        os.replace(tmp, self.live_patch)
        self.pending_write = False

    def _schedule_write(self) -> None:
        self.pending_write = True
        self.write_at = time.monotonic() + DEBOUNCE_SEC

    def _engine_status(self) -> tuple[str, int]:
        if self.pending_write:
            return "CROSSFADING", self._attr(4, curses.A_BOLD)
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

        # Header (2 lines)
        status_label, status_attr = self._engine_status()
        dirty = "*" if self.state.dirty else ""
        active_cnt = (
            sum(1 for ls in self.state.layers.values() if ls.enabled)
            + (1 if self.state.chords_enabled else 0)
            + (1 if self.state.motif_enabled else 0)
        )
        total_cnt = len(ts.LAYER_NAMES) + 2
        active_tag = "ALL MUTED" if active_cnt == 0 else f"Active: {active_cnt}/{total_cnt}"
        title = f" SPACE STUDIO TUI  |  {self.state.source}{dirty} "
        summary = f" {self.state.mood} | {self.state.root_name} {self.state.scale_name} | {self.state.bpm} BPM | {active_tag} "
        safe_addstr(self.stdscr, 0, 0, title, self._attr(1, curses.A_BOLD))
        st_x = max(0, max_x - len(status_label) - 2)
        if st_x > len(title) + 1:
            safe_addstr(self.stdscr, 0, st_x, status_label, status_attr)
        safe_addstr(self.stdscr, 1, 0, summary, curses.A_DIM)
        safe_addstr(self.stdscr, 2, 0, "-" * (max_x - 1), self._attr(1))

        # Body & wrapped footer sizing
        body_top = 3
        key_lines = _wrap_tokens(FOOTER_KEY_ITEMS, max_x - 1)
        max_footer_keys = max(1, max_y - body_top - 3)
        if len(key_lines) > max_footer_keys:
            key_lines = key_lines[:max_footer_keys]
        footer_h = 2 + len(key_lines)
        body_h = max(1, max_y - body_top - footer_h)
        self._ensure_visible(body_h)

        cur_row_idx = self.selectable[self.sel_pos]
        label_w = min(22, max(16, max_x // 3))

        for off in range(body_h):
            r_idx = self.scroll + off
            if r_idx >= len(self.rows):
                break
            row = self.rows[r_idx]
            y = body_top + off
            if row.kind == "header":
                hdr = f" -- {row.label} " + "-" * max(0, max_x - len(row.label) - 6)
                safe_addstr(self.stdscr, y, 0, hdr, self._attr(6, curses.A_BOLD))
            else:
                val = row.value_fn(self.state) if row.value_fn else ""
                is_sel = r_idx == cur_row_idx
                prefix = " > " if is_sel else "   "
                arrows = (" < " + val + " >") if (is_sel and not row.is_bool) else ("   " + val)
                if is_sel:
                    line = f"{prefix}{row.label:<{label_w}}{arrows}"
                    line = line.ljust(max_x - 1)
                    safe_addstr(self.stdscr, y, 0, line, self._attr(2, curses.A_BOLD))
                else:
                    safe_addstr(self.stdscr, y, 0, f"{prefix}{row.label:<{label_w}}")
                    val_attr = 0
                    if val.startswith("ON"):
                        val_attr = self._attr(3, curses.A_BOLD)
                    elif val.startswith("OFF"):
                        val_attr = curses.A_DIM
                    safe_addstr(self.stdscr, y, len(prefix) + label_w, arrows, val_attr)

        # Footer
        fy = max_y - footer_h
        safe_addstr(self.stdscr, fy, 0, "-" * (max_x - 1), self._attr(1))
        for i, kline in enumerate(key_lines):
            safe_addstr(self.stdscr, fy + 1 + i, 0, kline, curses.A_DIM)
        msg = self.status_msg if (time.monotonic() < self.status_until or not self.pending_write) else "Updating audio..."
        safe_addstr(self.stdscr, fy + 1 + len(key_lines), 1, msg, self._attr(4) if self.pending_write else 0)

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
        if self.state.source.endswith(".scd"):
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
                box_h = 6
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
                safe_addstr(win, 4, 2, "[Enter] Save   [Esc] Cancel", curses.A_DIM)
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

    def edit_external(self) -> None:
        editor = pick_editor()
        if not editor:
            self.set_status("No editor found (set $EDITOR or install nano).", 4.0)
            return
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
        try:
            self._push_history()
            self.state = ts.PatchState.from_file(self.live_patch)
            self.state.dirty = True
            self.set_status("Reloaded edits from editor.", 3.5)
        except Exception as exc:  # noqa: BLE001
            self.set_status(f"Editor reload warning: {exc}", 4.5)

    def run(self) -> int:
        self.stdscr.keypad(True)
        self.stdscr.nodelay(True)
        self.draw()

        while True:
            if self.pending_write and time.monotonic() >= self.write_at:
                try:
                    self._write_live_now()
                except OSError as exc:
                    self.set_status(f"Write error: {exc}", 4.0)
                self.draw()

            ch = self.stdscr.getch()
            if ch == -1:
                time.sleep(0.03)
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
            elif ch in (curses.KEY_LEFT, ord("["), ord("-")):
                if row.adjust_fn:
                    row.adjust_fn(self.state, -1)
                    self._schedule_write()
            elif ch in (curses.KEY_RIGHT, ord("]"), ord("+"), ord("=")):
                if row.adjust_fn:
                    row.adjust_fn(self.state, 1)
                    self._schedule_write()
            elif ch in (ord(" "), 10, 13, curses.KEY_ENTER):
                if row.adjust_fn:
                    row.adjust_fn(self.state, 1)
                    self._schedule_write()
            elif ch in (ord("r"), ord("R")):
                self._push_history()
                new_seed = ts.PatchState.new_random_seed()
                self.state = ts.PatchState.from_seed(new_seed, mood="auto")
                self._write_live_now()
                self.set_status(f"Randomized seed {new_seed} ({self.state.mood}, {self.state.root_name} {self.state.scale_name})", 3.5)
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
    args = parser.parse_args()

    live_patch = Path(args.live_patch)
    engine_log = Path(args.engine_log) if args.engine_log else None
    presets_dir = Path(args.presets_dir)
    patch_file = Path(args.patch_file)

    if args.load:
        initial = ts.PatchState.from_file(Path(args.load))
    else:
        seed = args.seed if args.seed is not None else ts.PatchState.new_random_seed()
        initial = ts.PatchState.from_seed(seed, mood=args.mood)

    def _run(stdscr: curses.window) -> int:
        app = SpaceTUI(stdscr, live_patch, engine_log, presets_dir, patch_file, initial)
        return app.run()

    return curses.wrapper(_run)


if __name__ == "__main__":
    raise SystemExit(main())
