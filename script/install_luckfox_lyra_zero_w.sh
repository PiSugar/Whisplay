#!/usr/bin/env bash
# Ubuntu/Debian installer for Luckfox Lyra Zero W, vendor RK3506 Linux 6.1.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SOUNDCARD_DIR="${WHISPLAY_SOUNDCARD_DIR:-$PROJECT_ROOT/audio/whisplay-soundcard}"

die() { echo "[X] $*" >&2; exit 1; }
[[ "${EUID:-$(id -u)}" -eq 0 ]] || die 'Run as root (use sudo).'
model="$(tr -d '\0' </proc/device-tree/model 2>/dev/null || true)"
compat="$(tr '\0' '\n' </proc/device-tree/compatible 2>/dev/null || true)"
if [[ "${model,,}" != *"luckfox lyra zero w"* ]] &&
   ! echo "$compat" | grep -Eqi 'luckfox[, -](lyra-zero-w|rk3506b-luckfox-lyra-zero-w)|luckfox-lyra-zero-w'; then
    die 'This installer only supports Luckfox Lyra Zero W.'
fi
command -v apt-get >/dev/null || die 'Use the SDK integration instructions for Buildroot images (see README).'
[[ -n "${WHISPLAY_DTB:-}" && -f "$WHISPLAY_DTB" && ! -L "$WHISPLAY_DTB" ]] ||
    die 'Set WHISPLAY_DTB to the boot .dtb file loaded by U-Boot; see README for SDK/FIT images.'
[[ -d "/lib/modules/$(uname -r)/build" ]] ||
    die 'Install prepared kernel headers matching the running Luckfox BSP at /lib/modules/$(uname -r)/build first.'
[[ -f "$SOUNDCARD_DIR/scripts/install.sh" ]] || die 'Unified sound card source is missing.'

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y python3-libgpiod python3-spidev python3-pil python3-pygame \
    i2c-tools device-tree-compiler alsa-utils libasound2-plugins sox make gcc kmod

# Resolve every overlay reference before installing a module or changing boot files.
bash "$SOUNDCARD_DIR/scripts/install-luckfox-overlay.sh" \
    "$SOUNDCARD_DIR/src/dts/whisplay-soundcard-luckfox-lyra-zero-w.dts" --check
export WHISPLAY_DTB
WHISPLAY_PLATFORM=luckfox_lyra_zero_w bash "$SOUNDCARD_DIR/scripts/install.sh"
echo 'Installation complete. Reboot, then run: sudo bash example/run_test.sh'
echo 'Verify audio with: aplay -l; arecord -l; amixer -c whisplaysound controls'
