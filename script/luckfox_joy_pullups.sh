#!/bin/sh
# Stock Lyra RK3506 Buildroot GPIO driver does not implement GPIO bias requests.
# Run before the daemon when the configured HAT is a Whisplay Joy.
set -eu
tr -d '\000' < /proc/device-tree/model | grep -qi 'Luckfox Lyra Zero W' || exit 1
cmp -s /proc/device-tree/pinctrl/rockchip,ioc1 /proc/device-tree/syscon@ff660000/phandle || exit 1

# IOC1 bank 1 pull fields use two bits per GPIO. The upper halfword is the
# write-enable mask. Only the five switch inputs are modified.
devmem 0xff660214 32 0x00c00040  # GPIO1_B3, down
devmem 0xff660218 32 0x00f00050  # GPIO1_C2/C3, right/center
devmem 0xff66021c 32 0x003c0014  # GPIO1_D1/D2, left/up
