#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

# Render an ambient space patch to a WAV file in recordings/.
# Usage:
#   ./render.sh                                    # 30s of patch.scd
#   ./render.sh 60 my_drift                        # 60s -> recordings/my_drift.wav
#   ./render.sh 45 void presets/deep_void.scd      # 45s of a preset

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SECONDS_LEN="${1:-30}"
NAME="${2:-space_$(date +%Y%m%d_%H%M%S)}"
PATCH_FILE="${3:-$SCRIPT_DIR/patch.scd}"
PATCH_FILE="$(realpath -m "$PATCH_FILE")"

if [[ ! -f "$PATCH_FILE" ]]; then
    echo "ERROR: Patch file not found: $PATCH_FILE" >&2
    exit 1
fi
if ! [[ "$SECONDS_LEN" =~ ^[0-9]+([.][0-9]+)?$ ]]; then
    echo "ERROR: Duration must be a positive number of seconds (got: $SECONDS_LEN)" >&2
    exit 1
fi

REC_DIR="$SCRIPT_DIR/recordings"
mkdir -p "$REC_DIR"
OUT_FILE="$REC_DIR/${NAME%.wav}.wav"

JACK_RATE="${JACK_RATE:-48000}"
JACK_PERIOD="${JACK_PERIOD:-960}"
TMP_BASE="${TMPDIR:-/data/data/com.termux/files/usr/tmp}"
JACK_LOG="$TMP_BASE/jackd_space.log"

STARTED_JACK=0
JACK_PID=""

export JACK_NO_AUDIO_RESERVATION=1
export SC_JACK_DEFAULT_OUTPUTS="system"
export SC_JACK_DEFAULT_INPUTS=""
export SPACE_PATCH="$PATCH_FILE"
export SPACE_RENDER_SEC="$SECONDS_LEN"
export SPACE_RENDER_OUT="$OUT_FILE"

cleanup() {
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

echo "Rendering ${SECONDS_LEN}s of $PATCH_FILE -> $OUT_FILE ..."
sclang "$SCRIPT_DIR/space/engine.scd"
echo "Saved: $OUT_FILE"
