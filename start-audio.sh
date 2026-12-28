#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

# Native Termux launcher for SuperCollider over JACK2 (OpenSL ES backend).
# Usage:
#   ./start-audio.sh                          # Start interactive sclang session
#   ./start-audio.sh examples/01_hello_synth.scd  # Run a .scd script

JACK_RATE="${JACK_RATE:-48000}"
JACK_PERIOD="${JACK_PERIOD:-960}"
JACK_LOG="${TMPDIR:-/data/data/com.termux/files/usr/tmp}/jackd_audio_as_code.log"
STARTED_JACK=0
JACK_PID=""

export JACK_NO_AUDIO_RESERVATION=1
export SC_JACK_DEFAULT_OUTPUTS="system"
export SC_JACK_DEFAULT_INPUTS=""

cleanup() {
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
    jackd -r -d opensles -C 0 -P 2 -r "$JACK_RATE" -p "$JACK_PERIOD" >"$JACK_LOG" 2>&1 &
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

if [[ $# -ge 1 ]]; then
    sclang "$@"
else
    sclang
fi
