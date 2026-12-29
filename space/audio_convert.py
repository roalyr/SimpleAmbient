#!/usr/bin/env python3
"""Stdlib-only WAV-to-OGG Vorbis converter using libsndfile (ctypes) with CLI fallback."""

from __future__ import annotations

import ctypes
import ctypes.util
import os
from pathlib import Path
import shutil
import subprocess

OGG_QUALITY_OPTIONS: tuple[tuple[str, str, float | None], ...] = (
    ("off", "Off (WAV only)", None),
    ("low", "Low (~112 kbps)", 0.3),
    ("medium", "Medium (~192 kbps)", 0.6),
    ("high", "High (~320 kbps)", 0.9),
)

_SFM_READ = 0x10
_SFM_WRITE = 0x20
_SF_FORMAT_OGG = 0x200000
_SF_FORMAT_VORBIS = 0x0060
_SFC_SET_VBR_ENCODING_QUALITY = 0x1301
_CHUNK_FRAMES = 16384


class _SFInfo(ctypes.Structure):
    _fields_ = [
        ("frames", ctypes.c_int64),
        ("samplerate", ctypes.c_int),
        ("channels", ctypes.c_int),
        ("format", ctypes.c_int),
        ("sections", ctypes.c_int),
        ("seekable", ctypes.c_int),
    ]


def _load_sndfile() -> ctypes.CDLL | None:
    candidates = []
    found = ctypes.util.find_library("sndfile")
    if found:
        candidates.append(found)
    candidates.extend(["libsndfile.so", "libsndfile.so.1"])
    for name in candidates:
        try:
            lib = ctypes.CDLL(name)
        except OSError:
            continue
        lib.sf_open.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.POINTER(_SFInfo)]
        lib.sf_open.restype = ctypes.c_void_p
        lib.sf_close.argtypes = [ctypes.c_void_p]
        lib.sf_close.restype = ctypes.c_int
        lib.sf_readf_float.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_float),
            ctypes.c_int64,
        ]
        lib.sf_readf_float.restype = ctypes.c_int64
        lib.sf_writef_float.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_float),
            ctypes.c_int64,
        ]
        lib.sf_writef_float.restype = ctypes.c_int64
        lib.sf_command.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
        lib.sf_command.restype = ctypes.c_int
        lib.sf_strerror.argtypes = [ctypes.c_void_p]
        lib.sf_strerror.restype = ctypes.c_char_p
        return lib
    return None


def _convert_with_sndfile(wav_path: Path, ogg_path: Path, quality: float) -> tuple[bool, str]:
    lib = _load_sndfile()
    if lib is None:
        return False, "libsndfile not available"

    in_info = _SFInfo()
    in_sf = lib.sf_open(os.fsencode(wav_path), _SFM_READ, ctypes.byref(in_info))
    if not in_sf:
        err = lib.sf_strerror(None)
        return False, f"Cannot open WAV: {err.decode(errors='replace') if err else 'unknown error'}"

    out_sf = None
    tmp_path = ogg_path.with_name(f".{ogg_path.name}.tmp")
    try:
        out_info = _SFInfo(
            samplerate=in_info.samplerate,
            channels=in_info.channels,
            format=_SF_FORMAT_OGG | _SF_FORMAT_VORBIS,
        )
        ogg_path.parent.mkdir(parents=True, exist_ok=True)
        out_sf = lib.sf_open(os.fsencode(tmp_path), _SFM_WRITE, ctypes.byref(out_info))
        if not out_sf:
            err = lib.sf_strerror(None)
            return False, f"Cannot create OGG: {err.decode(errors='replace') if err else 'unknown error'}"

        # libsndfile's SFC_SET_VBR_ENCODING_QUALITY is inverted: 0.0 = highest quality, 1.0 = lowest
        q_val = ctypes.c_double(1.0 - max(0.0, min(1.0, float(quality))))
        lib.sf_command(out_sf, _SFC_SET_VBR_ENCODING_QUALITY, ctypes.byref(q_val), ctypes.sizeof(q_val))

        channels = max(1, int(in_info.channels))
        buf = (ctypes.c_float * (_CHUNK_FRAMES * channels))()
        while True:
            read_frames = lib.sf_readf_float(in_sf, buf, _CHUNK_FRAMES)
            if read_frames <= 0:
                break
            written = lib.sf_writef_float(out_sf, buf, read_frames)
            if written != read_frames:
                err = lib.sf_strerror(out_sf)
                return False, f"OGG write failed: {err.decode(errors='replace') if err else 'short write'}"

        close_rc = lib.sf_close(out_sf)
        out_sf = None
        if close_rc != 0:
            return False, f"OGG close failed (code {close_rc})"

        os.replace(tmp_path, ogg_path)
        return True, ""
    except OSError as exc:
        return False, str(exc)
    finally:
        if out_sf:
            lib.sf_close(out_sf)
        if in_sf:
            lib.sf_close(in_sf)
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def convert_wav_to_ogg(wav_path: Path, ogg_path: Path, quality: float) -> tuple[bool, str]:
    """Convert a WAV file to Ogg Vorbis (quality in 0.0..1.0)."""
    wav_path = Path(wav_path)
    ogg_path = Path(ogg_path)
    if not wav_path.exists():
        return False, f"WAV not found: {wav_path.name}"

    ok, err = _convert_with_sndfile(wav_path, ogg_path, quality)
    if ok:
        return True, ""

    # Fallback to CLI encoders when libsndfile is unavailable
    q_10 = round(max(0.0, min(1.0, float(quality))) * 10.0, 1)
    if shutil.which("oggenc"):
        res = subprocess.run(
            ["oggenc", "-Q", "-q", str(q_10), "-o", str(ogg_path), str(wav_path)],
            capture_output=True,
            text=True,
        )
        if res.returncode == 0:
            return True, ""
        err = res.stderr.strip() or f"oggenc failed (rc={res.returncode})"
    elif shutil.which("ffmpeg"):
        res = subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav_path), "-c:a", "libvorbis", "-q:a", str(q_10), str(ogg_path)],
            capture_output=True,
            text=True,
        )
        if res.returncode == 0:
            return True, ""
        err = res.stderr.strip() or f"ffmpeg failed (rc={res.returncode})"

    return False, err
