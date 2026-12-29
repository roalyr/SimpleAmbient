#!/usr/bin/env bash
set -euo pipefail

# Launch the interactive Space Studio TUI with live crossfading audio.
# Usage:
#   ./tui.sh                        # Resume last autosaved session (or fresh random seed)
#   ./tui.sh 4242                   # Start on deterministic seed 4242
#   ./tui.sh --mood dark            # Start on a specific mood
#   ./tui.sh presets/deep_void.scd  # Start from an existing preset file

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/space/lib_audio.sh"

SEED=""
MOOD="auto"
MOOD_EXPLICIT=0
LOAD_FILE=""
SESSION_FILE="$SCRIPT_DIR/.tui_session.scd"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --mood)
            if [[ $# -lt 2 ]]; then
                echo "ERROR: --mood requires one of: auto, drift, cathedral, orbital, starlight, monolith, dark" >&2
                exit 1
            fi
            MOOD="$2"
            MOOD_EXPLICIT=1
            shift 2
            ;;
        -h|--help)
            sed -n '4,9p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
            exit 0
            ;;
        --*)
            echo "ERROR: Unknown option: $1" >&2
            exit 1
            ;;
        *)
            if [[ -f "$1" ]]; then
                LOAD_FILE="$(audio_realpath "$1")"
            elif [[ -z "$SEED" ]]; then
                SEED="$1"
            else
                echo "ERROR: Unexpected argument: $1" >&2
                exit 1
            fi
            shift
            ;;
    esac
done

TMP_BASE="$(audio_tmp_dir)"
JACK_LOG="$TMP_BASE/jackd_space.log"
TUI_DIR="$TMP_BASE/space_tui_$$"
mkdir -p "$TUI_DIR"
LIVE_PATCH="$TUI_DIR/live.scd"
ENGINE_LOG="$TUI_DIR/engine.log"
RENDER_REQ="$TUI_DIR/render_req.txt"
CTRL_REQ="$TUI_DIR/ctrl_req.txt"

SC_PID=""

export SPACE_PATCH="$LIVE_PATCH"
export SPACE_RENDER_REQ="$RENDER_REQ"
export SPACE_CTRL_REQ="$CTRL_REQ"

cleanup() {
    audio_stop_sc "$SC_PID"
    rm -rf "$TUI_DIR"
    audio_cleanup_jack
}
trap cleanup INT TERM EXIT

# Generate initial patch before booting audio engine so it loads cleanly on startup
if [[ -z "$LOAD_FILE" && -z "$SEED" && "$MOOD_EXPLICIT" -eq 0 && -s "$SESSION_FILE" ]]; then
    LOAD_FILE="$SESSION_FILE"
    echo "Resuming last session (.tui_session.scd)..."
fi

INIT_ARGS=()
if [[ -n "$LOAD_FILE" ]]; then
    INIT_ARGS+=(--load "$LOAD_FILE")
    cp "$LOAD_FILE" "$LIVE_PATCH"
else
    if [[ -z "$SEED" ]]; then
        SEED="$(python3 -c 'import secrets; print(secrets.randbelow(900000) + 100000)')"
    fi
    INIT_ARGS+=(--seed "$SEED" --mood "$MOOD")
    python3 "$SCRIPT_DIR/space/generate_random.py" --seed "$SEED" --mood "$MOOD" >"$LIVE_PATCH"
fi

audio_wake_lock
audio_stop_stale_engine
audio_start_backend "$JACK_LOG"

: >"$ENGINE_LOG"
echo "Starting ambient space engine..."
audio_exec_sc "$SCRIPT_DIR/space/engine.scd" </dev/null >"$ENGINE_LOG" 2>&1 &
SC_PID=$!

sc_ready=0
for _ in $(seq 1 40); do
    if grep -q "SPACE_ENGINE_READY" "$ENGINE_LOG" 2>/dev/null; then
        sc_ready=1
        break
    fi
    if ! kill -0 "$SC_PID" 2>/dev/null; then
        echo "ERROR: SuperCollider engine exited unexpectedly. Log:" >&2
        cat "$ENGINE_LOG" >&2 || true
        exit 1
    fi
    sleep 0.25
done

if [[ "$sc_ready" -ne 1 ]]; then
    echo "ERROR: Timed out waiting for SuperCollider engine. Log:" >&2
    cat "$ENGINE_LOG" >&2 || true
    exit 1
fi

python3 "$SCRIPT_DIR/space/tui.py" \
    --live-patch "$LIVE_PATCH" \
    --engine-log "$ENGINE_LOG" \
    --presets-dir "$SCRIPT_DIR/presets" \
    --patch-file "$SCRIPT_DIR/patch.scd" \
    --session-file "$SESSION_FILE" \
    --render-req "$RENDER_REQ" \
    --ctrl-req "$CTRL_REQ" \
    --recordings-dir "$SCRIPT_DIR/recordings" \
    "${INIT_ARGS[@]}"
