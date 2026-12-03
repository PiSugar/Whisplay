#!/bin/sh
[ -n "${BASH_VERSION:-}" ] || exec bash "$0" "$@"
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

detect_platform() {
  local model=""
  local compat=""
  local release=""
  local boot_env=""
  local sdio_device=""
  [[ -r /etc/orangepi-release ]] && release="$(cat /etc/orangepi-release 2>/dev/null || true)"
  [[ -r /boot/orangepiEnv.txt ]] && boot_env="$(cat /boot/orangepiEnv.txt 2>/dev/null || true)"
  if [[ -r /proc/device-tree/model ]]; then
    model="$(tr -d '\0' < /proc/device-tree/model 2>/dev/null || true)"
  fi
  if [[ -r /proc/device-tree/compatible ]]; then
    compat="$(tr '\0' '\n' < /proc/device-tree/compatible 2>/dev/null || true)"
  fi

  if [[ "${model,,}" == *"luckfox lyra zero w"* ]] || \
     echo "$compat" | grep -Eqi 'luckfox[, -](lyra-zero-w|rk3506b-luckfox-lyra-zero-w)|luckfox-lyra-zero-w'; then
    echo "luckfox_lyra_zero_w"
    return 0
  fi

  # The commonly used MQ Quad Orange Pi 3.0.8 image identifies itself as an
  # OrangePi Zero2. Its onboard RTL8723DS (SDIO device 024c:d723) provides the
  # reliable distinction from a real Zero2 before platform dispatch.
  for sdio_device in /sys/bus/sdio/devices/*/device; do
    if [[ -r "$sdio_device" ]] && grep -qi '^0xd723$' "$sdio_device"; then
      echo "mangopi_mq_quad"
      return 0
    fi
  done

  if echo "$release" | grep -qi '^BOARD=orangepizero3w$' || \
      echo "$boot_env" | grep -qi 'orangepi-zero3w\.dtb'; then
    echo "orangepi_zero3w"
    return 0
  fi
  if [[ "$model" == *"Raspberry Pi"* ]]; then
    echo "raspberry_pi"
    return 0
  fi
  if [[ "$model" == *"OrangePi Zero2 W"* ]] || \
      echo "$compat" | grep -qi "xunlong,orangepi-zero2w"; then
    echo "orangepi_zero2w"
    return 0
  fi
  if [[ "${model^^}" == *"MQ-QUAD"* ]] || \
      echo "$compat" | grep -qi "mangopi.*mq.*quad\|widora.*mq.*quad"; then
    echo "mangopi_mq_quad"
    return 0
  fi
  if echo "$compat" | grep -qi "cubie-a7z"; then
    echo "radxa_cubie_a7z"
    return 0
  fi
  if [[ "$model" == *"Radxa"* ]] || echo "$compat" | grep -qi "radxa"; then
    echo "radxa_zero3w"
    return 0
  fi
  return 1
}

platform="$(detect_platform || true)"
case "$platform" in
  luckfox_lyra_zero_w)
    exec bash "$SCRIPT_DIR/script/install_luckfox_lyra_zero_w.sh" "$@"
    ;;
  raspberry_pi)
    exec bash "$SCRIPT_DIR/script/install_raspberry_pi.sh" "$@"
    ;;
  radxa_zero3w)
    exec bash "$SCRIPT_DIR/script/install_radxa_zero3w.sh" "$@"
    ;;
  radxa_cubie_a7z)
    exec bash "$SCRIPT_DIR/script/install_radxa_cubie_a7z.sh" "$@"
    ;;
  orangepi_zero2w)
    exec bash "$SCRIPT_DIR/script/install_orangepi_zero2w.sh" "$@"
    ;;
  orangepi_zero3w)
    exec bash "$SCRIPT_DIR/script/install_orangepi_zero3w.sh" "$@"
    ;;
  mangopi_mq_quad)
    exec bash "$SCRIPT_DIR/script/install_mangopi_mq_quad.sh" "$@"
    ;;
  *)
    echo "Unsupported or unknown platform."
    echo "Use one of these manually if needed:"
    echo "  script/install_luckfox_lyra_zero_w.sh"
    echo "  script/install_raspberry_pi.sh"
    echo "  script/install_radxa_zero3w.sh"
    echo "  script/install_radxa_cubie_a7z.sh"
    echo "  script/install_orangepi_zero2w.sh"
    echo "  script/install_orangepi_zero3w.sh"
    echo "  script/install_mangopi_mq_quad.sh"
    exit 1
    ;;
esac
