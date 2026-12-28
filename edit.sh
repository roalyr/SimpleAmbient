#!/usr/bin/env bash
set -euo pipefail

# Low-friction live editor for ambient space patches.
# Starts the audio backend + SuperCollider in the background, opens patch.scd in your editor,
# hot-reloads on every save, and cleans up everything when you exit the editor.
#
# Usage:
#   ./edit.sh                        # Edit patch.scd
#   ./edit.sh presets/deep_void.scd  # Edit a preset

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/space/lib_audio.sh"

PATCH_FILE="${1:-$SCRIPT_DIR/patch.scd}"
PATCH_FILE="$(audio_realpath "$PATCH_FILE")"
EDITOR_CMD="$(audio_pick_editor)"

TMP_BASE="$(audio_tmp_dir)"
JACK_LOG="$TMP_BASE/jackd_space.log"
ENGINE_LOG="$TMP_BASE/space_engine.log"
SC_PID=""

export SPACE_PATCH="$PATCH_FILE"

cleanup() {
    if [[ -n "$SC_PID" ]]; then
        kill "$SC_PID" 2>/dev/null || true
        wait "$SC_PID" 2>/dev/null || true
    fi
    pkill -TERM -x scsynth 2>/dev/null || true
    audio_cleanup_jack
}
trap cleanup INT TERM EXIT

audio_wake_lock
audio_start_backend "$JACK_LOG"

: >"$ENGINE_LOG"
echo "Starting ambient space engine (log: $ENGINE_LOG)..."
audio_run_sc "$SCRIPT_DIR/space/engine.scd" </dev/null >"$ENGINE_LOG" 2>&1 &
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

"$EDITOR_CMD" "$PATCH_FILE"
