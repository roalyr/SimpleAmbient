#!/usr/bin/env bash
set -euo pipefail

# Platform-agnostic launcher for SuperCollider over PipeWire-JACK / JACK2 (ALSA on Linux, OpenSL ES on Termux).
# Usage:
#   ./start-audio.sh                              # Start interactive sclang session
#   ./start-audio.sh examples/01_hello_synth.scd  # Run a .scd script

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/space/lib_audio.sh"

TMP_BASE="$(audio_tmp_dir)"
JACK_LOG="$TMP_BASE/jackd_audio_as_code.log"

cleanup() {
    audio_cleanup_jack
}
trap cleanup INT TERM EXIT

audio_wake_lock
audio_start_backend "$JACK_LOG"

if [[ $# -ge 1 ]]; then
    audio_run_sc "$@"
else
    audio_run_sc
fi
