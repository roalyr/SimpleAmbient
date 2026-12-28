#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

# Low-friction live editor for ambient space patches.
# Starts JACK + SuperCollider in the background, opens patch.scd in your editor,
# hot-reloads on every save, and cleans up everything when you exit the editor.
#
# Usage:
#   ./edit.sh                        # Edit patch.scd
#   ./edit.sh presets/deep_void.scd  # Edit a preset

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PATCH_FILE="${1:-$SCRIPT_DIR/patch.scd}"
PATCH_FILE="$(realpath -m "$PATCH_FILE")"

JACK_RATE="${JACK_RATE:-48000}"
JACK_PERIOD="${JACK_PERIOD:-960}"
TMP_BASE="${TMPDIR:-/data/data/com.termux/files/usr/tmp}"
JACK_LOG="$TMP_BASE/jackd_space.log"
ENGINE_LOG="$TMP_BASE/space_engine.log"

STARTED_JACK=0
JACK_PID=""
SC_PID=""

export JACK_NO_AUDIO_RESERVATION=1
export SC_JACK_DEFAULT_OUTPUTS="system"
export SC_JACK_DEFAULT_INPUTS=""
export SPACE_PATCH="$PATCH_FILE"

cleanup() {
    if [[ -n "$SC_PID" ]]; then
        kill "$SC_PID" 2>/dev/null || true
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

: >"$ENGINE_LOG"
echo "Starting ambient space engine (log: $ENGINE_LOG)..."
sclang "$SCRIPT_DIR/space/engine.scd" </dev/null >"$ENGINE_LOG" 2>&1 &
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

echo "Ready! Save $PATCH_FILE to crossfade live. Exit editor to stop audio."

if [[ -n "${EDITOR:-}" ]]; then
    "$EDITOR" "$PATCH_FILE"
else
    nano "$PATCH_FILE"
fi
