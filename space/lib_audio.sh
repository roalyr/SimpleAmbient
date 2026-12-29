#!/usr/bin/env bash
# Shared platform & audio backend helper for Linux (PipeWire/JACK/ALSA)
# and Termux (Android, JACK2 + OpenSL ES).
#
# Intended to be sourced by install.sh and launcher scripts after setting
# SCRIPT_DIR (defaults to parent directory of this file if unset).

if [[ -z "${AUDIO_LIB_SH_LOADED:-}" ]]; then
AUDIO_LIB_SH_LOADED=1

SCRIPT_DIR="${SCRIPT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"

# Optional local overrides (ignored by git)
if [[ -f "$SCRIPT_DIR/.env" ]]; then
    # shellcheck disable=SC1091
    source "$SCRIPT_DIR/.env"
fi

audio_detect_platform() {
    if [[ -n "${AUDIO_PLATFORM:-}" ]]; then
        export AUDIO_PLATFORM
        return 0
    fi
    if [[ -n "${TERMUX_VERSION:-}" ]] \
        || [[ "${PREFIX:-}" == */com.termux/* ]] \
        || [[ -d "/data/data/com.termux/files/usr" ]]; then
        AUDIO_PLATFORM="termux"
    else
        AUDIO_PLATFORM="linux"
    fi
    export AUDIO_PLATFORM
}

audio_tmp_dir() {
    audio_detect_platform
    if [[ -n "${TMPDIR:-}" && -d "$TMPDIR" && -w "$TMPDIR" ]]; then
        printf '%s\n' "$TMPDIR"
        return 0
    fi
    if [[ "$AUDIO_PLATFORM" == "termux" ]]; then
        local ttmp="${PREFIX:-/data/data/com.termux/files/usr}/tmp"
        if [[ -d "$ttmp" && -w "$ttmp" ]]; then
            printf '%s\n' "$ttmp"
            return 0
        fi
    fi
    printf '%s\n' "/tmp"
}

audio_realpath() {
    local target="$1"
    if command -v realpath >/dev/null 2>&1; then
        local resolved
        if resolved="$(realpath -m "$target" 2>/dev/null)"; then
            printf '%s\n' "$resolved"
            return 0
        fi
    fi
    python3 -c 'import os, sys; print(os.path.abspath(sys.argv[1]))' "$target"
}

audio_pick_editor() {
    if [[ -n "${EDITOR:-}" ]]; then
        printf '%s\n' "$EDITOR"
        return 0
    fi
    if [[ -n "${VISUAL:-}" ]]; then
        printf '%s\n' "$VISUAL"
        return 0
    fi
    local cand
    for cand in nano vim vi; do
        if command -v "$cand" >/dev/null 2>&1; then
            printf '%s\n' "$cand"
            return 0
        fi
    done
    echo "ERROR: No terminal editor found (tried \$EDITOR, \$VISUAL, nano, vim, vi)." >&2
    echo "Install nano or set EDITOR=/path/to/editor." >&2
    return 1
}

audio_wake_lock() {
    if command -v termux-wake-lock >/dev/null 2>&1; then
        termux-wake-lock || true
    fi
}

audio_wake_unlock() {
    if command -v termux-wake-unlock >/dev/null 2>&1; then
        termux-wake-unlock || true
    fi
}

audio_default_period() {
    audio_detect_platform
    if [[ "$AUDIO_PLATFORM" == "termux" ]]; then
        printf '%s\n' "960"
    else
        printf '%s\n' "512"
    fi
}

audio_default_driver() {
    audio_detect_platform
    if [[ "${AUDIO_HEADLESS:-0}" == "1" ]]; then
        printf '%s\n' "dummy"
    elif [[ "$AUDIO_PLATFORM" == "termux" ]]; then
        printf '%s\n' "opensles"
    else
        printf '%s\n' "alsa"
    fi
}

audio_pipewire_active() {
    if command -v pw-cli >/dev/null 2>&1 && pw-cli info 0 >/dev/null 2>&1; then
        return 0
    fi
    if command -v pgrep >/dev/null 2>&1 && pgrep -u "$(id -u)" -x pipewire >/dev/null 2>&1; then
        return 0
    fi
    return 1
}

# Initializes backend state and starts jackd if needed.
# Exports: JACK_NO_AUDIO_RESERVATION, SC_JACK_DEFAULT_OUTPUTS, SC_JACK_DEFAULT_INPUTS
# Sets:    STARTED_JACK, JACK_PID, SC_CMD_PREFIX (array)
audio_start_backend() {
    local jack_log="${1:-$(audio_tmp_dir)/jackd_space.log}"
    local backend="${AUDIO_BACKEND:-auto}"

    audio_detect_platform

    STARTED_JACK=0
    JACK_PID=""
    SC_CMD_PREFIX=()

    JACK_RATE="${JACK_RATE:-48000}"
    JACK_PERIOD="${JACK_PERIOD:-$(audio_default_period)}"

    export JACK_NO_AUDIO_RESERVATION=1
    export SC_JACK_DEFAULT_OUTPUTS="${SC_JACK_DEFAULT_OUTPUTS:-system}"
    export SC_JACK_DEFAULT_INPUTS="${SC_JACK_DEFAULT_INPUTS:-}"

    # 1. Reuse an already-running JACK (or system-wide pipewire-jack) server
    if [[ "$backend" != "pipewire" ]] && command -v jack_lsp >/dev/null 2>&1 && jack_lsp >/dev/null 2>&1; then
        return 0
    fi

    # 2. On ordinary Linux, prefer PipeWire's JACK bridge when active
    if [[ "$AUDIO_PLATFORM" == "linux" ]] && command -v pw-jack >/dev/null 2>&1; then
        if [[ "$backend" == "pipewire" ]] || { [[ "$backend" == "auto" ]] && audio_pipewire_active; }; then
            SC_CMD_PREFIX=(pw-jack)
            export PIPEWIRE_LATENCY="${JACK_PERIOD}/${JACK_RATE}"
            echo "Using PipeWire JACK bridge (pw-jack, latency ${PIPEWIRE_LATENCY})..."
            return 0
        fi
    fi

    if [[ "$backend" == "pipewire" ]]; then
        echo "ERROR: AUDIO_BACKEND=pipewire requested, but pw-jack is not available on this platform." >&2
        return 1
    fi

    # 3. Start jackd with the appropriate platform driver
    if ! command -v jackd >/dev/null 2>&1; then
        echo "ERROR: Neither a running JACK server, pw-jack, nor jackd was found." >&2
        echo "Run ./install.sh to install required audio dependencies." >&2
        return 1
    fi

    local driver="${JACK_DRIVER:-$(audio_default_driver)}"
    local -a jack_cmd=(jackd -r -d "$driver")

    case "$driver" in
        opensles)
            jack_cmd+=(-C 0 -P 2 -r "$JACK_RATE" -p "$JACK_PERIOD")
            ;;
        alsa)
            jack_cmd+=(-P)
            if [[ -n "${JACK_DEVICE:-}" ]]; then
                jack_cmd+=(-d "$JACK_DEVICE")
            fi
            jack_cmd+=(-r "$JACK_RATE" -p "$JACK_PERIOD" -n "${JACK_NPERIODS:-3}")
            ;;
        dummy)
            jack_cmd+=(-r "$JACK_RATE" -p "$JACK_PERIOD")
            ;;
        *)
            jack_cmd+=(-r "$JACK_RATE" -p "$JACK_PERIOD")
            ;;
    esac

    echo "Starting JACK2 (${driver}, ${JACK_RATE} Hz, period ${JACK_PERIOD})..."
    "${jack_cmd[@]}" </dev/null >"$jack_log" 2>&1 &
    JACK_PID=$!
    STARTED_JACK=1

    local ready=0
    local i
    if command -v jack_lsp >/dev/null 2>&1; then
        for i in $(seq 1 20); do
            if jack_lsp >/dev/null 2>&1; then
                ready=1
                break
            fi
            if ! kill -0 "$JACK_PID" 2>/dev/null; then
                echo "ERROR: jackd exited unexpectedly. Log:" >&2
                cat "$jack_log" >&2 || true
                audio_print_backend_hint "$driver"
                return 1
            fi
            sleep 0.25
        done
    else
        for i in $(seq 1 3); do
            if ! kill -0 "$JACK_PID" 2>/dev/null; then
                echo "ERROR: jackd exited unexpectedly. Log:" >&2
                cat "$jack_log" >&2 || true
                audio_print_backend_hint "$driver"
                return 1
            fi
            sleep 0.25
        done
        ready=1
    fi

    if [[ "$ready" -ne 1 ]]; then
        echo "ERROR: Timed out waiting for JACK2. Log:" >&2
        cat "$jack_log" >&2 || true
        audio_print_backend_hint "$driver"
        return 1
    fi
}

audio_print_backend_hint() {
    local driver="${1:-}"
    audio_detect_platform
    if [[ "$AUDIO_PLATFORM" == "linux" ]]; then
        echo "Hints for Linux:" >&2
        echo "  - If PipeWire is running: install pipewire-jack or set AUDIO_BACKEND=pipewire" >&2
        echo "  - For ALSA: try specifying JACK_DEVICE=hw:0 (see: aplay -l)" >&2
        echo "  - For headless/offline rendering: set JACK_DRIVER=dummy" >&2
    elif [[ "$driver" == "opensles" ]]; then
        echo "Hint for Termux: try JACK_DRIVER=dummy for headless rendering, or check audio focus." >&2
    fi
}

audio_run_sc() {
    if [[ ${#SC_CMD_PREFIX[@]} -gt 0 ]]; then
        "${SC_CMD_PREFIX[@]}" sclang "$@"
    else
        sclang "$@"
    fi
}

audio_exec_sc() {
    if [[ ${#SC_CMD_PREFIX[@]} -gt 0 ]]; then
        exec "${SC_CMD_PREFIX[@]}" sclang "$@"
    else
        exec sclang "$@"
    fi
}

audio_stop_sc() {
    local sc_pid="${1:-}"
    if [[ -n "$sc_pid" ]]; then
        pkill -TERM -P "$sc_pid" 2>/dev/null || true
        kill -TERM "$sc_pid" 2>/dev/null || true
        local i
        for i in $(seq 1 15); do
            if ! kill -0 "$sc_pid" 2>/dev/null; then
                break
            fi
            sleep 0.1
        done
        if kill -0 "$sc_pid" 2>/dev/null; then
            pkill -KILL -P "$sc_pid" 2>/dev/null || true
            kill -KILL "$sc_pid" 2>/dev/null || true
        fi
        wait "$sc_pid" 2>/dev/null || true
    fi
    pkill -TERM -x scsynth 2>/dev/null || true
}

audio_stop_stale_engine() {
    local engine_path="$SCRIPT_DIR/space/engine.scd"
    if ! command -v pgrep >/dev/null 2>&1; then
        return 0
    fi
    local pids
    pids="$(pgrep -f "sclang.*${engine_path}" 2>/dev/null || true)"
    if [[ -z "$pids" ]]; then
        return 0
    fi
    echo "Stopping stale SuperCollider engine instance(s)..." >&2
    local p
    for p in $pids; do
        [[ "$p" == "$$" ]] && continue
        kill -TERM "$p" 2>/dev/null || true
    done
    sleep 0.4
    for p in $pids; do
        [[ "$p" == "$$" ]] && continue
        if kill -0 "$p" 2>/dev/null; then
            kill -KILL "$p" 2>/dev/null || true
        fi
    done
    pkill -TERM -x scsynth 2>/dev/null || true
    sleep 0.1
}

audio_cleanup_jack() {
    if [[ "${STARTED_JACK:-0}" -eq 1 && -n "${JACK_PID:-}" ]]; then
        kill "$JACK_PID" 2>/dev/null || true
        wait "$JACK_PID" 2>/dev/null || true
    fi
    audio_wake_unlock
}

fi
