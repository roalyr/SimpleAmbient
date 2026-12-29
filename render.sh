#!/usr/bin/env bash
set -euo pipefail

# Render an ambient space patch to a WAV file in recordings/.
# Usage:
#   ./render.sh                                    # 30s of patch.scd
#   ./render.sh 60 my_drift                        # 60s -> recordings/my_drift.wav
#   ./render.sh 45 void presets/deep_void.scd      # 45s of a preset

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/space/lib_audio.sh"

SECONDS_LEN="${1:-30}"
NAME="${2:-space_$(date +%Y%m%d_%H%M%S)}"
PATCH_FILE="${3:-$SCRIPT_DIR/patch.scd}"
PATCH_FILE="$(audio_realpath "$PATCH_FILE")"

if [[ ! -f "$PATCH_FILE" ]]; then
    echo "ERROR: Patch file not found: $PATCH_FILE" >&2
    exit 1
fi
if ! [[ "$SECONDS_LEN" =~ ^[0-9]+([.][0-9]+)?$ ]] || ! awk "BEGIN { exit !($SECONDS_LEN > 0) }"; then
    echo "ERROR: Duration must be a positive number of seconds (got: $SECONDS_LEN)" >&2
    exit 1
fi

REC_DIR="$SCRIPT_DIR/recordings"
mkdir -p "$REC_DIR"
OUT_FILE="$REC_DIR/${NAME%.wav}.wav"

TMP_BASE="$(audio_tmp_dir)"
JACK_LOG="$TMP_BASE/jackd_space.log"

export SPACE_PATCH="$PATCH_FILE"
export SPACE_RENDER_SEC="$SECONDS_LEN"
export SPACE_RENDER_OUT="$OUT_FILE"

cleanup() {
    pkill -TERM -x scsynth 2>/dev/null || true
    audio_cleanup_jack
}
trap cleanup INT TERM EXIT

audio_wake_lock
audio_stop_stale_engine
audio_start_backend "$JACK_LOG"

echo "Rendering ${SECONDS_LEN}s of $PATCH_FILE -> $OUT_FILE ..."
audio_run_sc "$SCRIPT_DIR/space/engine.scd"
echo "Saved: $OUT_FILE"
