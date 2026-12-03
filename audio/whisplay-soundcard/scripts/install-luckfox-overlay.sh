#!/usr/bin/env bash
# Merge the vendor RK3506 overlay into an explicitly selected boot DTB.
# Do not guess a raw boot/FIT partition: SDK images must integrate it offline.
set -euo pipefail

dtb="${WHISPLAY_DTB:-}"
[[ -n "$dtb" && -f "$dtb" && ! -L "$dtb" ]] || {
    echo 'Set WHISPLAY_DTB to the regular boot .dtb file actually loaded by U-Boot.' >&2
    echo 'For FIT/raw boot partition images, integrate the overlay in the SDK instead.' >&2
    exit 1
}
case "$(fdtget -t s "$dtb" / compatible)" in
    *rockchip,rk3506*) ;;
    *) echo "Not an RK3506 DTB: $dtb" >&2; exit 1 ;;
esac
work_dir="$(mktemp -d)"
trap 'rm -rf "$work_dir"' EXIT
base="$dtb"

ensure_stock_symbol() {
    local symbol="$1" node="$2"
    if ! fdtget -t s "$base" /__symbols__ "$symbol" >/dev/null 2>&1; then
        if ! fdtget -t x "$base" "$node" phandle >/dev/null 2>&1; then
            echo "Stock Lyra DTB is missing the phandle for $node ($symbol)." >&2
            exit 1
        fi
        fdtput -t s "$base" /__symbols__ "$symbol" "$node"
    fi
}

# The vendor Buildroot DTB has the hardware nodes for SPI and I2C but may
# omit symbols and the SAI1 controller. Prepare a copy before merging.
if [[ "$(fdtget -t s "$dtb" / model 2>/dev/null || true)" == "Luckfox Lyra Zero W" ]]; then
    base="$work_dir/lyra.dtb"
    cp "$dtb" "$base"
    if ! fdtget -p "$base" /__symbols__ >/dev/null 2>&1; then
        fdtput -c "$base" /__symbols__
    fi
    ensure_stock_symbol gpio1 /pinctrl/gpio@ff870000
    ensure_stock_symbol pinctrl /pinctrl
    ensure_stock_symbol pcfg_pull_none /pinctrl/pcfg-pull-none
    if fdtget -t s "$base" /__symbols__ sai1 >/dev/null 2>&1 ||
        fdtget -p "$base" /sai@ff310000 >/dev/null 2>&1; then
        ensure_stock_symbol sai1 /sai@ff310000
    else
        ensure_stock_symbol cru /clock-controller@ff9a0000
        ensure_stock_symbol dmac1 /dma-controller@ff008000
        if [[ "$(fdtget -t u "$base" / '#address-cells')" != 1 ||
              "$(fdtget -t u "$base" / '#size-cells')" != 1 ||
              "$(fdtget -t u "$base" /dma-controller@ff008000 '#dma-cells')" != 5 ]]; then
            echo 'Unexpected address or DMA cell layout in the vendor RK3506 DTB.' >&2
            exit 1
        fi
        dts_dir="$(dirname "$1")"
        dtc -@ -Wno-interrupts_property -I dts -O dtb -o "$work_dir/sai1.dtbo" \
            "$dts_dir/whisplay-soundcard-luckfox-lyra-zero-w-sai1.dts"
        fdtoverlay -i "$base" -o "$work_dir/lyra-sai1.dtb" "$work_dir/sai1.dtbo"
        base="$work_dir/lyra-sai1.dtb"
    fi
fi

for symbol in pinctrl pcfg_pull_none sai1; do
    fdtget -t s "$base" /__symbols__ "$symbol" >/dev/null || {
        echo "DTB missing symbol $symbol; rebuild the vendor DTB with -@." >&2
        exit 1
    }
done

dtc -@ -I dts -O dtb -o "$work_dir/whisplay.dtbo" "$1"
fdtoverlay -i "$base" -o "$work_dir/merged.dtb" "$work_dir/whisplay.dtbo"
if [[ "${2:-}" == "--check" ]]; then
    echo "Luckfox DTB overlay merge verified: $dtb"
    exit 0
fi

# Keep the original for manual recovery. Re-installation merges into the
# current DTB so unrelated changes since the first install are retained.
[[ -e "${dtb}.whisplay-backup" ]] || cp -p "$dtb" "${dtb}.whisplay-backup"
staged="$(mktemp "${dtb}.whisplay.XXXXXX")"
trap 'rm -rf "$work_dir"; rm -f "$staged"' EXIT
cp -p "$dtb" "$staged"
cat "$work_dir/merged.dtb" >"$staged"
mv -f "$staged" "$dtb"
echo "Installed Luckfox overlay into $dtb (backup: ${dtb}.whisplay-backup)"
