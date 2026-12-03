#!/usr/bin/env python3
"""Use persistent wpa_supplicant storage on stock Lyra Buildroot."""
import os
import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile

interfaces = Path("/etc/network/interfaces.d/wlan0")
hook = Path("/etc/network/if-pre-up.d/wpa-conf.sh")
launcher = Path("/etc/network/if-up.d/wpasupplicant")
config = Path("/etc/wpa_supplicant.conf")
backups = Path("/var/backups/whisplay-network")
runtime = "/var/run/wpa_supplicant/wpa_supplicant.conf"
guard = '[ "$IF_WPA_CONF" = "$WPA_CONF" ] && exit 0'
anchor = '[ -r "$WPA_CONF" ] || exit 0'


def replace(path, contents, mode):
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(contents)
            tmp.flush()
            os.fchmod(tmp.fileno(), mode)
            os.fsync(tmp.fileno())
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


settings = interfaces.read_text()
script = hook.read_text()
start = launcher.read_text()
if anchor not in script or 'WPA_SUP_BIN=' not in start:
    raise SystemExit("Expected stock Buildroot wpa_supplicant hooks")
if not any(line.split() in (["wpa-conf", runtime], ["wpa-conf", str(config)]) for line in settings.splitlines()):
    raise SystemExit("Custom wlan0 configuration; keep its existing storage settings")

backups.mkdir(mode=0o700, parents=True, exist_ok=True)
for path in (hook, interfaces, launcher):
    old = path.with_name(path.name + ".before-whisplay")
    if old.exists():
        old.replace(backups / old.name)
    elif not (backups / old.name).exists():
        shutil.copy2(path, backups / old.name)

if config.is_symlink() and os.readlink(config) == str(config):
    # A previous installer left an executable copy of the unguarded vendor hook.
    saved = backups / config.name
    if not saved.is_file():
        saved = config.with_name(config.name + ".whisplay-backup")
    replace(config, saved.read_bytes(), 0o600)
if config.is_symlink() or not config.is_file():
    raise SystemExit("Expected a regular persistent wpa_supplicant configuration")
config.chmod(0o600)
if not (backups / config.name).exists():
    replace(backups / config.name, config.read_bytes(), 0o600)
if guard not in script:
    replace(hook, script.replace(anchor, anchor + "\n" + guard, 1).encode(), hook.stat().st_mode & 0o777)
if "\numask 077\n" not in start:
    replace(launcher, start.replace("WPA_SUP_BIN=", "umask 077\nWPA_SUP_BIN=", 1).encode(), launcher.stat().st_mode & 0o777)
lines = settings.splitlines(keepends=True)
updated = "".join(line.replace(runtime, str(config)) if line.split() == ["wpa-conf", runtime] else line for line in lines)
if updated != settings:
    replace(interfaces, updated.encode(), interfaces.stat().st_mode & 0o777)
