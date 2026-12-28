#!/usr/bin/env bash
set -euo pipefail

# Generate, surf live with zero-reboot 2.5s crossfades, save, or edit space presets.
# Usage:
#   ./random.sh                              # Interactive live crossfading seed surfer
#   ./random.sh 4242                         # Start surfer on deterministic seed 4242
#   ./random.sh --mood orbital               # Filter surfer to a specific cosmic mood
#   ./random.sh 4242 --save [out.scd]        # Save seed 4242 -> presets/seed_4242.scd
#   ./random.sh 4242 --edit [out.scd]        # Save & open directly in live editor
#   ./random.sh 4242 --print                 # Print generated preset to stdout & exit

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/space/lib_audio.sh"
TMP_BASE="$(audio_tmp_dir)"

SEED=""
MOOD="auto"
CHORD_VAR=0
MOTIF_VAR=0
MODE="play"
DEST=""

MOOD_CYCLE=("auto" "drift" "cathedral" "orbital" "starlight" "monolith" "dark")

mood_desc() {
    case "$1" in
        auto)      echo "pick a mood automatically from the seed" ;;
        drift)     echo "slow meditative cosmic drift, 50-70 BPM" ;;
        cathedral) echo "choir & organ/brass harmonies, 56-76 BPM" ;;
        orbital)   echo "rhythmic arps & flowing chords, 66-94 BPM" ;;
        starlight) echo "bright crystalline shimmer & chimes, 60-84 BPM" ;;
        monolith)  echo "monumental dark-cinematic drone & swells, 44-62 BPM" ;;
        dark)      echo "brooding subterranean dark ambient & Phrygian shadows, 38-58 BPM" ;;
        *)         echo "$1" ;;
    esac
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --mood)
            if [[ $# -lt 2 ]]; then
                echo "ERROR: --mood requires one of: auto, drift, cathedral, orbital, starlight, monolith, dark" >&2
                exit 1
            fi
            MOOD="$2"
            shift 2
            ;;
        --chord-variant)
            if [[ $# -lt 2 ]]; then
                echo "ERROR: --chord-variant requires a non-negative integer" >&2
                exit 1
            fi
            CHORD_VAR="$2"
            shift 2
            ;;
        --motif-variant)
            if [[ $# -lt 2 ]]; then
                echo "ERROR: --motif-variant requires a non-negative integer" >&2
                exit 1
            fi
            MOTIF_VAR="$2"
            shift 2
            ;;
        --save)
            MODE="save"
            shift
            if [[ $# -gt 0 && "$1" != --* ]]; then
                DEST="$1"
                shift
            fi
            ;;
        --edit)
            MODE="edit"
            shift
            if [[ $# -gt 0 && "$1" != --* ]]; then
                DEST="$1"
                shift
            fi
            ;;
        --print)
            MODE="print"
            shift
            ;;
        -h|--help)
            sed -n '4,11p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
            echo ""
            echo "Moods (--mood):"
            for m in "${MOOD_CYCLE[@]}"; do
                printf "  %-10s %s\n" "$m" "$(mood_desc "$m")"
            done
            exit 0
            ;;
        --*)
            echo "ERROR: Unknown option: $1" >&2
            exit 1
            ;;
        *)
            if [[ -z "$SEED" ]]; then
                SEED="$1"
                shift
            else
                echo "ERROR: Unexpected argument: $1" >&2
                exit 1
            fi
            ;;
    esac
done

new_seed() {
    python3 -c 'import secrets; print(secrets.randbelow(900000) + 100000)'
}

if [[ -z "$SEED" ]]; then
    SEED="$(new_seed)"
fi

if [[ "$MODE" == "print" ]]; then
    python3 "$SCRIPT_DIR/space/generate_random.py" --seed "$SEED" --mood "$MOOD" \
        --chord-variant "$CHORD_VAR" --motif-variant "$MOTIF_VAR"
    exit 0
fi

if [[ "$MODE" == "save" ]]; then
    SAVE_DEST="${DEST:-$SCRIPT_DIR/presets/seed_${SEED}.scd}"
    mkdir -p "$(dirname "$SAVE_DEST")"
    python3 "$SCRIPT_DIR/space/generate_random.py" --seed "$SEED" --mood "$MOOD" \
        --chord-variant "$CHORD_VAR" --motif-variant "$MOTIF_VAR" >"$SAVE_DEST"
    echo "Saved seed $SEED -> $SAVE_DEST"
    exit 0
fi

if [[ "$MODE" == "edit" ]]; then
    EDIT_DEST="${DEST:-$SCRIPT_DIR/presets/seed_${SEED}.scd}"
    mkdir -p "$(dirname "$EDIT_DEST")"
    python3 "$SCRIPT_DIR/space/generate_random.py" --seed "$SEED" --mood "$MOOD" \
        --chord-variant "$CHORD_VAR" --motif-variant "$MOTIF_VAR" >"$EDIT_DEST"
    echo "Saved seed $SEED -> $EDIT_DEST (opening live editor...)"
    exec bash "$SCRIPT_DIR/edit.sh" "$EDIT_DEST"
fi

# --- Interactive / Live Playback Mode ---
JACK_LOG="$TMP_BASE/jackd_space.log"
SURFER_DIR="$TMP_BASE/space_surfer_$$"
mkdir -p "$SURFER_DIR"
LIVE_PATCH="$SURFER_DIR/live.scd"
ENGINE_LOG="$SURFER_DIR/engine.log"

SC_PID=""

export SPACE_PATCH="$LIVE_PATCH"

cleanup() {
    if [[ -n "$SC_PID" ]]; then
        kill -TERM "$SC_PID" 2>/dev/null || true
        wait "$SC_PID" 2>/dev/null || true
    fi
    pkill -TERM -x scsynth 2>/dev/null || true
    rm -rf "$SURFER_DIR"
    audio_cleanup_jack
}
trap cleanup INT TERM EXIT

# Generate or retrieve cached session file for (seed, mood, chord_var, motif_var) and activate it
HIST_SEEDS=("$SEED")
HIST_MOODS=("$MOOD")
HIST_CHORDS=("$CHORD_VAR")
HIST_MOTIFS=("$MOTIF_VAR")
HIST_IDX=0

activate_entry() {
    local idx="$1"
    local s="${HIST_SEEDS[$idx]}"
    local m="${HIST_MOODS[$idx]}"
    local cv="${HIST_CHORDS[$idx]}"
    local mv="${HIST_MOTIFS[$idx]}"
    local cache_file="$SURFER_DIR/seed_${s}_${m}_c${cv}_a${mv}.scd"
    if [[ ! -f "$cache_file" ]]; then
        python3 "$SCRIPT_DIR/space/generate_random.py" --seed "$s" --mood "$m" \
            --chord-variant "$cv" --motif-variant "$mv" >"$cache_file"
    fi
    rm -f "$LIVE_PATCH"
    cp "$cache_file" "$LIVE_PATCH"
}

print_banner() {
    local total="${#HIST_SEEDS[@]}"
    local num=$((HIST_IDX + 1))
    local s="${HIST_SEEDS[$HIST_IDX]}"
    local cv="${HIST_CHORDS[$HIST_IDX]}"
    local mv="${HIST_MOTIFS[$HIST_IDX]}"
    echo ""
    echo "=== [$num/$total] Seed: $s (mood filter: $MOOD | chords #$cv | arp/motif #$mv) ==="
    cat "$LIVE_PATCH"
    echo "----------------------------------------------------------------------"
    echo "[Enter/n] Next seed   [p] Previous       [m] Cycle mood ($MOOD: $(mood_desc "$MOOD"))"
    echo "[c] Cycle chords      [a] Cycle arp/motif"
    echo "[s] Save preset       [e] Edit live      [q] Quit"
}

activate_entry 0

audio_wake_lock
audio_start_backend "$JACK_LOG"

: >"$ENGINE_LOG"
echo "Starting ambient space engine..."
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

# Non-interactive fallback when stdin is not a terminal
if [[ ! -t 0 ]]; then
    echo "=== Seed: $SEED ==="
    cat "$LIVE_PATCH"
    echo "==================="
    wait "$SC_PID" || true
    exit 0
fi

print_banner

while kill -0 "$SC_PID" 2>/dev/null; do
    if ! IFS= read -rsn1 key; then
        break
    fi
    case "$key" in
        ""|n|N)
            if (( HIST_IDX + 1 < ${#HIST_SEEDS[@]} )); then
                HIST_IDX=$((HIST_IDX + 1))
            else
                NEXT_S="$(new_seed)"
                HIST_SEEDS+=("$NEXT_S")
                HIST_MOODS+=("$MOOD")
                HIST_CHORDS+=(0)
                HIST_MOTIFS+=(0)
                HIST_IDX=$(( ${#HIST_SEEDS[@]} - 1 ))
            fi
            activate_entry "$HIST_IDX"
            echo "-> Crossfading into seed ${HIST_SEEDS[$HIST_IDX]}..."
            print_banner
            ;;
        p|P)
            if (( HIST_IDX > 0 )); then
                HIST_IDX=$((HIST_IDX - 1))
                activate_entry "$HIST_IDX"
                echo "<- Crossfading back to seed ${HIST_SEEDS[$HIST_IDX]}..."
                print_banner
            else
                echo "(Already at first seed in session history)"
            fi
            ;;
        c|C)
            HIST_CHORDS[$HIST_IDX]=$(( ${HIST_CHORDS[$HIST_IDX]} + 1 ))
            activate_entry "$HIST_IDX"
            echo "~> Cycling chords (#${HIST_CHORDS[$HIST_IDX]}) on seed ${HIST_SEEDS[$HIST_IDX]}..."
            print_banner
            ;;
        a|A)
            HIST_MOTIFS[$HIST_IDX]=$(( ${HIST_MOTIFS[$HIST_IDX]} + 1 ))
            activate_entry "$HIST_IDX"
            echo "~> Cycling arp/motif (#${HIST_MOTIFS[$HIST_IDX]}) on seed ${HIST_SEEDS[$HIST_IDX]}..."
            print_banner
            ;;
        m|M)
            next_mood="auto"
            for i in "${!MOOD_CYCLE[@]}"; do
                if [[ "${MOOD_CYCLE[$i]}" == "$MOOD" ]]; then
                    next_idx=$(( (i + 1) % ${#MOOD_CYCLE[@]} ))
                    next_mood="${MOOD_CYCLE[$next_idx]}"
                    break
                fi
            done
            MOOD="$next_mood"
            NEXT_S="$(new_seed)"
            HIST_SEEDS+=("$NEXT_S")
            HIST_MOODS+=("$MOOD")
            HIST_CHORDS+=(0)
            HIST_MOTIFS+=(0)
            HIST_IDX=$(( ${#HIST_SEEDS[@]} - 1 ))
            activate_entry "$HIST_IDX"
            echo "-> Mood filter: $MOOD | Crossfading into seed $NEXT_S..."
            print_banner
            ;;
        s|S)
            CUR_S="${HIST_SEEDS[$HIST_IDX]}"
            SAVE_FILE="$SCRIPT_DIR/presets/seed_${CUR_S}.scd"
            mkdir -p "$(dirname "$SAVE_FILE")"
            cp "$LIVE_PATCH" "$SAVE_FILE"
            echo "Saved -> $SAVE_FILE"
            ;;
        e|E)
            CUR_S="${HIST_SEEDS[$HIST_IDX]}"
            CUR_M="${HIST_MOODS[$HIST_IDX]}"
            CUR_CV="${HIST_CHORDS[$HIST_IDX]}"
            CUR_MV="${HIST_MOTIFS[$HIST_IDX]}"
            SAVE_FILE="$SCRIPT_DIR/presets/seed_${CUR_S}.scd"
            CACHE_FILE="$SURFER_DIR/seed_${CUR_S}_${CUR_M}_c${CUR_CV}_a${CUR_MV}.scd"
            mkdir -p "$(dirname "$SAVE_FILE")"
            cp "$LIVE_PATCH" "$SAVE_FILE"
            # Point LIVE_PATCH symlink at SAVE_FILE so editor saves hot-reload live with zero audio drop
            ln -sf "$SAVE_FILE" "$LIVE_PATCH"
            EDITOR_CMD="$(audio_pick_editor)"
            "$EDITOR_CMD" "$SAVE_FILE"
            cp "$SAVE_FILE" "$CACHE_FILE"
            rm -f "$LIVE_PATCH"
            cp "$SAVE_FILE" "$LIVE_PATCH"
            echo "Saved edits -> $SAVE_FILE (audio still running)"
            print_banner
            ;;
        q|Q)
            echo "Stopping ambient space surfer..."
            break
            ;;
    esac
done
