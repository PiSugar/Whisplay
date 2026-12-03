"""Identify a PiSugar HAT from its EEPROM vendor and product ID."""
from pathlib import Path
import struct
import subprocess

DEFAULT_MODEL = "auto"
WHISPLAY_MODEL = "whisplay"
WHISPLAY_JOY_MODEL = "whisplay-joy"
PRODUCT_MODELS = {1: WHISPLAY_MODEL, 2: "whisplay-plus", 3: WHISPLAY_JOY_MODEL}


def model_from_vendor_id(vendor, product_id):
    if vendor.lower() == b"pisugar":
        return PRODUCT_MODELS.get(product_id, WHISPLAY_MODEL)
    return WHISPLAY_MODEL


def vendor_atom_model(record):
    """Decode the first (vendor) atom in a HAT v1 or HAT+ v2 EEPROM."""
    if len(record) < 44 or record[:4] != b"R-Pi" or record[4] not in (1, 2):
        return WHISPLAY_MODEL
    kind, index, size = struct.unpack_from("<HHI", record, 12)
    vendor_len, product_len = record[40:42]
    end = 20 + size
    if (kind, index) != (1, 0) or size != 24 + vendor_len + product_len or end > len(record):
        return WHISPLAY_MODEL
    crc = 0
    for byte in record[12:end-2]:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xa001 if crc & 1 else 0)
    if crc != int.from_bytes(record[end-2:end], "little"):
        return WHISPLAY_MODEL
    return model_from_vendor_id(record[42:42 + vendor_len], int.from_bytes(record[36:38], "little"))


def detect_hat_model(dt=Path("/proc/device-tree"), adapters=Path("/sys/class/i2c-adapter")):
    try:
        if (dt / "hat").is_dir():
            vendor = (dt / "hat/vendor").read_bytes().rstrip(b"\0")
            product_id = int((dt / "hat/product_id").read_bytes().rstrip(b"\0"), 0)
            return model_from_vendor_id(vendor, product_id)
        # The Lyra overlay dedicates this adapter to the EEPROM on pins 27/28.
        for adapter in adapters.glob("i2c-*"):
            if adapter.resolve().parent.name == "whisplay-hat-id":
                bus = adapter.name.split("-", 1)[1]
                result = subprocess.run(
                    ["i2ctransfer", "-y", bus, "w2@0x50", "0", "0", "r560"],
                    capture_output=True, text=True, check=True, timeout=3,
                )
                return vendor_atom_model(bytes(int(x, 16) for x in result.stdout.split()))
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return WHISPLAY_MODEL


def resolve_model(model=DEFAULT_MODEL):
    configured = str(model).strip().lower()
    if configured in PRODUCT_MODELS.values():
        return configured
    return detect_hat_model()
