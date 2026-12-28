#!/usr/bin/env bash
set -euo pipefail

# Play an ambient space patch with live hot-reload on save (Ctrl+C to stop).
# Usage:
#   ./play.sh                        # Play patch.scd
#   ./play.sh presets/deep_void.scd  # Play a preset

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/space/lib_audio.sh"

PATCH_FILE="${1:-$SCRIPT_DIR/patch.scd}"
PATCH_FILE="$(audio_realpath "$PATCH_FILE")"

if [[ ! -f "$PATCH_FILE" ]]; then
    echo "ERROR: Patch file not found: $PATCH_FILE" >&2
    exit 1
fi

TMP_BASE="$(audio_tmp_dir)"
JACK_LOG="$TMP_BASE/jackd_space.log"
SC_PID=""

export SPACE_PATCH="$PATCH_FILE"

cleanup() {
    if [[ -n "$SC_PID" ]]; then
        kill -TERM "$SC_PID" 2>/dev/null || true
        wait "$SC_PID" 2>/dev/null || true
    fi
    pkill -TERM -x scsynth 2>/dev/null || true
    audio_cleanup_jack
}
trap cleanup INT TERM EXIT

audio_wake_lock
audio_start_backend "$JACK_LOG"

echo "Playing $PATCH_FILE (edit & save to crossfade, Ctrl+C to stop)..."
audio_run_sc "$SCRIPT_DIR/space/engine.scd" &
SC_PID=$!
wait "$SC_PID" || true
