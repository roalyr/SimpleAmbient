#!/usr/bin/env bash
set -euo pipefail

# First-time installation and workspace initiation script for Audio-as-Code.
# Supports both ordinary Linux (PipeWire/JACK/ALSA) and Termux (Android, JACK2 + OpenSL ES).
#
# Usage:
#   ./install.sh                # Detect platform, install missing deps, init workspace & verify
#   ./install.sh --check        # Doctor/verify only (no installs, no file modifications)
#   ./install.sh --no-install   # Skip package manager installation; init workspace & verify
#   ./install.sh -y | --yes     # Non-interactive package installation
#   ./install.sh -h | --help    # Show this help message

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/space/lib_audio.sh"

CHECK_ONLY=0
NO_INSTALL=0
AUTO_YES=0

usage() {
    sed -n '3,12p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --check)
            CHECK_ONLY=1
            shift
            ;;
        --no-install)
            NO_INSTALL=1
            shift
            ;;
        -y|--yes)
            AUTO_YES=1
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "ERROR: Unknown option: $1" >&2
            usage >&2
            exit 1
            ;;
    esac
done

# --- Step 1: Detect platform, distro, package manager & audio stack ---
audio_detect_platform

DISTRO_NAME="Linux"
DISTRO_ID=""
PKG_MGR="unknown"
AUDIO_STACK="jack"

if [[ "$AUDIO_PLATFORM" == "termux" ]]; then
    DISTRO_NAME="Termux (Android)"
    DISTRO_ID="termux"
    PKG_MGR="pkg"
    AUDIO_STACK="opensles"
else
    if [[ -r /etc/os-release ]]; then
        # shellcheck disable=SC1091
        DISTRO_NAME="$(. /etc/os-release && printf '%s' "${PRETTY_NAME:-${NAME:-Linux}}")"
        # shellcheck disable=SC1091
        DISTRO_ID="$(. /etc/os-release && printf '%s' "${ID:-}")"
    fi
    if command -v apt-get >/dev/null 2>&1; then
        PKG_MGR="apt-get"
    elif command -v dnf >/dev/null 2>&1; then
        PKG_MGR="dnf"
    elif command -v pacman >/dev/null 2>&1; then
        PKG_MGR="pacman"
    elif command -v zypper >/dev/null 2>&1; then
        PKG_MGR="zypper"
    elif command -v apk >/dev/null 2>&1; then
        PKG_MGR="apk"
    fi
    if audio_pipewire_active; then
        AUDIO_STACK="pipewire"
    else
        AUDIO_STACK="jack"
    fi
fi

echo "=== Audio-as-Code Setup ==="
echo "Platform:    $AUDIO_PLATFORM ($DISTRO_NAME)"
echo "Package mgr: $PKG_MGR"
echo "Audio stack: $AUDIO_STACK"
echo ""

# --- Helpers for dependency detection ---
has_editor() {
    if [[ -n "${EDITOR:-}" || -n "${VISUAL:-}" ]]; then
        return 0
    fi
    command -v nano >/dev/null 2>&1 || command -v vim >/dev/null 2>&1 || command -v vi >/dev/null 2>&1
}

has_audio_backend() {
    if [[ "$AUDIO_PLATFORM" == "linux" ]] && [[ "$AUDIO_STACK" == "pipewire" ]] && command -v pw-jack >/dev/null 2>&1; then
        return 0
    fi
    command -v jackd >/dev/null 2>&1
}

missing_summary() {
    local -a missing=()
    command -v sclang >/dev/null 2>&1 || missing+=("sclang")
    command -v scsynth >/dev/null 2>&1 || missing+=("scsynth")
    command -v python3 >/dev/null 2>&1 || missing+=("python3")
    has_audio_backend || missing+=("audio-backend(pw-jack/jackd)")
    if [[ "$AUDIO_STACK" != "pipewire" ]] && ! command -v jack_lsp >/dev/null 2>&1; then
        missing+=("jack_lsp")
    fi
    has_editor || missing+=("editor(nano/vim/vi)")
    if [[ ${#missing[@]} -gt 0 ]]; then
        printf '%s' "${missing[*]}"
        return 0
    fi
    return 1
}

# --- Step 2: Install missing dependencies ---
run_privileged() {
    if [[ "$(id -u)" -eq 0 ]]; then
        "$@"
    elif command -v sudo >/dev/null 2>&1; then
        sudo "$@"
    else
        echo "ERROR: Root privileges required to run: $*" >&2
        echo "Re-run as root or install sudo." >&2
        return 1
    fi
}

confirm_install() {
    local desc="$1"
    if [[ "$AUTO_YES" -eq 1 || ! -t 0 ]]; then
        return 0
    fi
    local reply
    read -r -p "Install missing dependencies using ${desc}? [Y/n] " reply
    case "${reply:-y}" in
        y|Y|yes|YES) return 0 ;;
        *) return 1 ;;
    esac
}

install_dependencies() {
    local -a pkgs=()
    case "$PKG_MGR" in
        pkg)
            pkgs=(supercollider jack2 jack-example-tools python)
            has_editor || pkgs+=(nano)
            if confirm_install "pkg install ${pkgs[*]}"; then
                pkg update -y
                pkg install -y "${pkgs[@]}"
                if ! command -v termux-wake-lock >/dev/null 2>&1; then
                    echo "Tip: optional package 'termux-api' provides termux-wake-lock for long background sessions."
                fi
            else
                echo "Skipping package installation."
            fi
            ;;
        apt-get)
            pkgs=(supercollider-language supercollider-server python3)
            if [[ "$AUDIO_STACK" == "pipewire" ]]; then
                pkgs+=(pipewire-jack)
            else
                pkgs+=(jackd2)
            fi
            if apt-cache show jack-example-tools >/dev/null 2>&1; then
                pkgs+=(jack-example-tools)
            fi
            has_editor || pkgs+=(nano)
            if confirm_install "apt-get install ${pkgs[*]}"; then
                run_privileged apt-get update
                run_privileged apt-get install -y "${pkgs[@]}"
            else
                echo "Skipping package installation."
            fi
            ;;
        dnf)
            pkgs=(supercollider python3)
            if [[ "$AUDIO_STACK" == "pipewire" ]]; then
                pkgs+=(pipewire-jack-audio-connection-kit)
            else
                pkgs+=(jack-audio-connection-kit)
            fi
            has_editor || pkgs+=(nano)
            if confirm_install "dnf install ${pkgs[*]}"; then
                run_privileged dnf install -y "${pkgs[@]}"
                if dnf list --available jack-example-tools >/dev/null 2>&1; then
                    run_privileged dnf install -y jack-example-tools || true
                fi
            else
                echo "Skipping package installation."
            fi
            ;;
        pacman)
            pkgs=(supercollider python)
            if [[ "$AUDIO_STACK" == "pipewire" ]]; then
                pkgs+=(pipewire-jack)
            else
                pkgs+=(jack2)
            fi
            has_editor || pkgs+=(nano)
            if confirm_install "pacman -S --needed ${pkgs[*]}"; then
                run_privileged pacman -S --needed --noconfirm "${pkgs[@]}"
            else
                echo "Skipping package installation."
            fi
            ;;
        zypper)
            pkgs=(supercollider python3)
            if [[ "$AUDIO_STACK" == "pipewire" ]]; then
                pkgs+=(pipewire-libjack-0_3)
            else
                pkgs+=(jack)
            fi
            has_editor || pkgs+=(nano)
            if confirm_install "zypper install ${pkgs[*]}"; then
                run_privileged zypper install -y "${pkgs[@]}"
            else
                echo "Skipping package installation."
            fi
            ;;
        apk)
            pkgs=(supercollider python3 bash)
            if [[ "$AUDIO_STACK" == "pipewire" ]]; then
                pkgs+=(pipewire-jack)
            else
                pkgs+=(jack)
            fi
            has_editor || pkgs+=(nano)
            if confirm_install "apk add ${pkgs[*]}"; then
                run_privileged apk add "${pkgs[@]}"
            else
                echo "Skipping package installation."
            fi
            ;;
        *)
            echo "WARNING: Unsupported or undetected package manager."
            echo "Please install manually: SuperCollider (sclang, scsynth), python3, a JACK backend (pipewire-jack or jackd2), jack_lsp (optional), and nano/vim."
            ;;
    esac
}

if [[ "$CHECK_ONLY" -eq 0 && "$NO_INSTALL" -eq 0 ]]; then
    if missing="$(missing_summary)"; then
        echo "Missing dependencies: $missing"
        install_dependencies
        echo ""
    else
        echo "All required dependencies already installed."
        echo ""
    fi
elif [[ "$CHECK_ONLY" -eq 1 ]]; then
    echo "Mode: --check (no packages installed, no files modified)"
    echo ""
else
    echo "Mode: --no-install (skipping package manager installation)"
    echo ""
fi

# --- Step 3: Workspace initiation ---
if [[ "$CHECK_ONLY" -eq 0 ]]; then
    echo "Initializing workspace..."
    chmod +x \
        "$SCRIPT_DIR/install.sh" \
        "$SCRIPT_DIR/play.sh" \
        "$SCRIPT_DIR/edit.sh" \
        "$SCRIPT_DIR/random.sh" \
        "$SCRIPT_DIR/tui.sh" \
        "$SCRIPT_DIR/render.sh" \
        "$SCRIPT_DIR/start-audio.sh" \
        "$SCRIPT_DIR/space/generate_random.py" \
        "$SCRIPT_DIR/space/tui.py"
    mkdir -p "$SCRIPT_DIR/presets" "$SCRIPT_DIR/recordings"

    if [[ ! -f "$SCRIPT_DIR/patch.scd" ]]; then
        if [[ -f "$SCRIPT_DIR/presets/deep_void.scd" ]]; then
            cp "$SCRIPT_DIR/presets/deep_void.scd" "$SCRIPT_DIR/patch.scd"
            echo "  Created patch.scd from presets/deep_void.scd"
        else
            echo "  WARNING: patch.scd missing and presets/deep_void.scd not found"
        fi
    else
        echo "  patch.scd already exists (left untouched)"
    fi

    if [[ "$AUDIO_PLATFORM" == "termux" ]]; then
        if [[ ! -x /usr/bin/env ]] && [[ "${LD_PRELOAD:-}" != *termux-exec* ]]; then
            echo "  Tip (Termux): /usr/bin/env is not directly available in this shell."
            echo "    If ./random.sh shows 'bad interpreter', enable termux-exec or run: bash ./random.sh"
        fi
    else
        if [[ "$AUDIO_STACK" != "pipewire" ]] && command -v id >/dev/null 2>&1; then
            if ! id -nG 2>/dev/null | tr ' ' '\n' | grep -qx "audio"; then
                echo "  Tip (Linux): You are not in the 'audio' group. For low-latency ALSA JACK:"
                echo "    sudo usermod -aG audio \"\$USER\"   (then log out & back in)"
            fi
        fi
    fi
    echo ""
fi

# --- Step 4: Verification / self-check ---
echo "Running self-checks..."
FAILS=0

check_bin() {
    local name="$1"
    local required="${2:-1}"
    if command -v "$name" >/dev/null 2>&1; then
        local ver=""
        case "$name" in
            bash)    ver="$(bash --version | head -n 1)" ;;
            python3) ver="$(python3 --version 2>&1)" ;;
            sclang)  ver="$(sclang -v 2>&1 | head -n 1 || true)" ;;
            scsynth) ver="$(scsynth -v 2>&1 | head -n 1 || true)" ;;
            jackd)   ver="$(jackd --version 2>&1 | head -n 1 || true)" ;;
            pw-jack) ver="$(command -v pw-jack)" ;;
            *)       ver="$(command -v "$name")" ;;
        esac
        printf "  [OK]   %-10s %s\n" "$name" "$ver"
    elif [[ "$required" -eq 1 ]]; then
        printf "  [FAIL] %-10s not found\n" "$name"
        FAILS=$((FAILS + 1))
    else
        printf "  [WARN] %-10s not found (optional)\n" "$name"
    fi
}

check_bin bash 1
check_bin python3 1
check_bin sclang 1
check_bin scsynth 1

if [[ "$AUDIO_PLATFORM" == "linux" ]] && [[ "$AUDIO_STACK" == "pipewire" ]]; then
    if command -v pw-jack >/dev/null 2>&1; then
        check_bin pw-jack 1
    else
        check_bin jackd 1
    fi
    check_bin jack_lsp 0
else
    check_bin jackd 1
    check_bin jack_lsp 0
fi

if EDITOR_FOUND="$(audio_pick_editor 2>/dev/null)"; then
    printf "  [OK]   %-10s %s\n" "editor" "$EDITOR_FOUND"
else
    printf "  [WARN] %-10s none found (needed for ./edit.sh)\n" "editor"
fi

# Verify Python generator
if command -v python3 >/dev/null 2>&1; then
    if python3 "$SCRIPT_DIR/space/generate_random.py" --seed 4242 >/dev/null; then
        echo "  [OK]   generator  space/generate_random.py --seed 4242"
    else
        echo "  [FAIL] generator  space/generate_random.py failed"
        FAILS=$((FAILS + 1))
    fi
fi

# Verify SuperCollider syntax compilation of engine.scd and patch.scd
if command -v sclang >/dev/null 2>&1; then
    TMP_BASE="$(audio_tmp_dir)"
    TMP_CHECK="$TMP_BASE/audio_as_code_check_$$.scd"
    trap 'rm -f "$TMP_CHECK"' EXIT

    ENGINE_ESC="${SCRIPT_DIR}/space/engine.scd"
    PATCH_ESC="${SCRIPT_DIR}/patch.scd"

    cat >"$TMP_CHECK" <<EOF
(
var fails = 0;
var checkFile = { |path, label|
    var src, compiled;
    if (File.exists(path).not) {
        ("CHECK_MISSING: " ++ label ++ " (" ++ path ++ ")").postln;
        fails = fails + 1;
    } {
        src = File.readAllString(path);
        compiled = thisProcess.interpreter.compile(src);
        if (compiled.isNil) {
            ("CHECK_FAIL: " ++ label).postln;
            fails = fails + 1;
        } {
            ("CHECK_OK: " ++ label).postln;
        };
    };
};
checkFile.value("${ENGINE_ESC}", "space/engine.scd");
if (File.exists("${PATCH_ESC}")) {
    checkFile.value("${PATCH_ESC}", "patch.scd");
};
if (fails > 0) { 1.exit; } { 0.exit; };
)
EOF

    if sclang "$TMP_CHECK" >/dev/null 2>&1; then
        echo "  [OK]   compile    space/engine.scd & patch.scd"
    else
        echo "  [FAIL] compile    sclang failed to compile space/engine.scd or patch.scd"
        sclang "$TMP_CHECK" || true
        FAILS=$((FAILS + 1))
    fi
    rm -f "$TMP_CHECK"
    trap - EXIT
fi

echo ""
if [[ "$FAILS" -gt 0 ]]; then
    echo "Setup finished with $FAILS error(s). Run ./install.sh after fixing the missing items above." >&2
    exit 1
fi

echo "Ready! Quick start:"
echo "  ./tui.sh                           # Live studio TUI (Up/Dn field, Lt/Rt adjust, r/l/s)"
echo "  ./random.sh                        # Live seed surfer (Enter=next, m=mood, s=save, e=edit)"
echo "  ./edit.sh                          # Open patch.scd with live hot-reload"
echo "  ./play.sh presets/deep_void.scd    # Listen to a preset"
echo "  ./render.sh 60 my_drift            # Render 60s to recordings/my_drift.wav"
if [[ "$AUDIO_PLATFORM" == "linux" ]]; then
    echo ""
    echo "Linux audio overrides (optional env vars or .env file):"
    echo "  AUDIO_BACKEND=auto|pipewire|jack   JACK_DRIVER=alsa|dummy   JACK_DEVICE=hw:0"
fi
