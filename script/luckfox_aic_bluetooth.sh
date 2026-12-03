#!/bin/sh
# Bind only the Bluetooth control interface on the Lyra Zero W's AIC8800DC.
set -eu
case "${1:-start}" in
    start) "$0" bind >>/var/log/whisplay-aic-bt.log 2>&1 & exit 0 ;;
    bind) ;;
    *) exit 0 ;;
esac
if [ ! -d /sys/class/misc/uhid ] && [ -f /opt/whisplay/hardware/uhid.ko ]; then
    insmod /opt/whisplay/hardware/uhid.ko
fi
root=/sys/bus/usb
for attempt in $(seq 1 25); do
    # The AIC Wi-Fi driver uploads shared firmware asynchronously at boot.
    # Binding BT first prevents wlan0 from probing on the stock image.
    if [ ! -d /sys/class/net/wlan0 ]; then sleep 1; continue; fi
    for iface in "$root"/devices/*:1.0; do
        device=${iface%:1.0}
        [ "$(cat "$device/idVendor" 2>/dev/null)" = a69c ] || continue
        [ "$(cat "$device/idProduct" 2>/dev/null)" = 88dc ] || continue
        [ "$(cat "$iface/bInterfaceClass")" = e0 ] || continue
        driver=$(basename "$(readlink "$iface/driver" || true)")
        [ "$driver" != aic_btusb ] || exit 0
        [ -z "$driver" ] || [ "$driver" = btusb ] || exit 1
        [ -d "$root/drivers/aic_btusb" ] || insmod /lib/modules/aic_btusb.ko
        [ "$(basename "$(readlink "$iface/driver" || true)")" != aic_btusb ] || exit 0
        name=${iface##*/}
        if [ "$driver" = btusb ]; then echo "$name" > "$root/drivers/btusb/unbind"; fi
        if echo "$name" > "$root/drivers/aic_btusb/bind"; then exit 0; fi
        if [ "$driver" = btusb ]; then echo "$name" > "$root/drivers/btusb/bind"; fi
        exit 1
    done
    sleep 1
done
echo "AIC8800DC Bluetooth interface unavailable" >&2
exit 1
