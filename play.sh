#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

# Play an ambient space patch with live hot-reload on save (Ctrl+C to stop).
# Usage:
#   ./play.sh                        # Play patch.scd
#   ./play.sh presets/deep_void.scd  # Play a preset

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PATCH_FILE="${1:-$SCRIPT_DIR/patch.scd}"
PATCH_FILE="$(realpath -m "$PATCH_FILE")"

if [[ ! -f "$PATCH_FILE" ]]; then
    echo "ERROR: Patch file not found: $PATCH_FILE" >&2
    exit 1
fi

JACK_RATE="${JACK_RATE:-48000}"
JACK_PERIOD="${JACK_PERIOD:-960}"
TMP_BASE="${TMPDIR:-/data/data/com.termux/files/usr/tmp}"
JACK_LOG="$TMP_BASE/jackd_space.log"

STARTED_JACK=0
JACK_PID=""
SC_PID=""

export JACK_NO_AUDIO_RESERVATION=1
export SC_JACK_DEFAULT_OUTPUTS="system"
export SC_JACK_DEFAULT_INPUTS=""
export SPACE_PATCH="$PATCH_FILE"

cleanup() {
    if [[ -n "$SC_PID" ]]; then
        kill -TERM "$SC_PID" 2>/dev/null || true
        wait "$SC_PID" 2>/dev/null || true
    fi
    pkill -TERM -x scsynth 2>/dev/null || true
    if [[ "$STARTED_JACK" -eq 1 && -n "$JACK_PID" ]]; then
        kill "$JACK_PID" 2>/dev/null || true
        wait "$JACK_PID" 2>/dev/null || true
    fi
    if command -v termux-wake-unlock >/dev/null 2>&1; then
        termux-wake-unlock || true
    fi
}
trap cleanup INT TERM EXIT

if command -v termux-wake-lock >/dev/null 2>&1; then
    termux-wake-lock || true
fi

if ! jack_lsp >/dev/null 2>&1; then
    echo "Starting JACK2 (opensles, ${JACK_RATE} Hz, period ${JACK_PERIOD})..."
    jackd -r -d opensles -C 0 -P 2 -r "$JACK_RATE" -p "$JACK_PERIOD" </dev/null >"$JACK_LOG" 2>&1 &
    JACK_PID=$!
    STARTED_JACK=1

    ready=0
    for _ in $(seq 1 20); do
        if jack_lsp >/dev/null 2>&1; then
            ready=1
            break
        fi
        if ! kill -0 "$JACK_PID" 2>/dev/null; then
            echo "ERROR: jackd exited unexpectedly. Log:" >&2
            cat "$JACK_LOG" >&2 || true
            exit 1
        fi
        sleep 0.25
    done
    if [[ "$ready" -ne 1 ]]; then
        echo "ERROR: Timed out waiting for JACK2. Log:" >&2
        cat "$JACK_LOG" >&2 || true
        exit 1
    fi
fi

echo "Playing $PATCH_FILE (edit & save to crossfade, Ctrl+C to stop)..."
sclang "$SCRIPT_DIR/space/engine.scd" &
SC_PID=$!
wait "$SC_PID" || true
