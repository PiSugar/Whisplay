"""Wi-Fi control for Buildroot systems running standalone wpa_supplicant."""
import hashlib
import os
import re
import socket
import tempfile
import time
from contextlib import contextmanager


CONTROL = "/var/run/wpa_supplicant/wlan0"


@contextmanager
def control():
    with tempfile.TemporaryDirectory(prefix="whisplay-wpa-") as directory:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
            sock.bind(os.path.join(directory, "client"))
            sock.connect(CONTROL)
            sock.settimeout(5)
            yield sock


def request(sock, command):
    sock.send(command.encode())
    result = sock.recv(65535).decode(errors="replace").rstrip("\n")
    if result.startswith("FAIL") or result == "UNKNOWN COMMAND":
        # SET_NETWORK may contain credentials.
        raise RuntimeError(f"WiFi {command.split()[0]}: {result}")
    return result


def status(sock):
    return dict(line.split("=", 1) for line in request(sock, "STATUS").splitlines() if "=" in line)


def ssid_bytes(value):
    escapes = {b'n': b'\n', b'r': b'\r', b't': b'\t', b'e': b'\x1b'}
    def unescape(match):
        code = match[1]
        if code.startswith(b'x') and len(code) == 3:
            return bytes.fromhex(code[1:].decode())
        return escapes.get(code, code)
    return re.sub(rb'\\(x[0-9a-fA-F]{2}|.)', unescape, value.encode())


def scan():
    with control() as sock, control() as events:
        request(events, "ATTACH")
        try:
            request(sock, "SCAN")
        except RuntimeError as exc:
            if "FAIL-BUSY" not in str(exc):
                raise
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            events.settimeout(max(.01, deadline - time.monotonic()))
            try:
                event = events.recv(8192)
            except socket.timeout:
                break
            if b"CTRL-EVENT-SCAN-RESULTS" in event:
                break
        state = status(sock)
        current = state.get("bssid") if state.get("wpa_state") == "COMPLETED" else None
        found = {}
        for line in request(sock, "SCAN_RESULTS").splitlines()[1:]:
            fields = line.split("\t", 4)
            if len(fields) != 5 or not fields[4]:
                continue
            bssid, _, dbm, flags, escaped = fields
            raw = ssid_bytes(escaped)
            try:
                name = raw.decode("utf-8")
                signal = max(0, min(100, 2 * (int(dbm) + 100)))
            except (UnicodeError, ValueError):
                continue
            if "PSK" in flags:
                security = "WPA-PSK"
            elif "SAE" in flags:
                security = "WPA3-SAE"
            elif "OWE" in flags:
                security = "OWE"
            elif any(x in flags for x in ("WPA", "RSN", "WEP", "EAP", "IEEE8021X", "DPP", "WAPI", "OSEN")):
                security = "unsupported"
            else:
                security = "OPEN"
            active = bssid == current
            row = dict(ssid=name, signal=signal, security=security, active=active,
                       ipv4=state.get("ip_address", "") if active else "")
            if name not in found or (active, signal) > (found[name]["active"], found[name]["signal"]):
                found[name] = row
        return list(found.values())


def connect(ssid, security, password):
    with control() as sock:
        initial = status(sock)
        profiles = [line.split("\t", 3) for line in request(sock, "LIST_NETWORKS").splitlines()[1:]]
        profiles = [p for p in profiles if len(p) == 4 and p[0].isdigit()]
        enabled = {p[0] for p in profiles if "[DISABLED]" not in p[3]}
        network = next((p[0] for p in profiles if ssid_bytes(p[1]) == ssid.encode()), None)
        if not password and initial.get("wpa_state") == "COMPLETED" and ssid_bytes(initial.get("ssid", "")) == ssid.encode():
            return
        new = network is None or bool(password)
        if new:
            if security == "WPA-PSK":
                if re.fullmatch(r"[0-9a-fA-F]{64}", password):
                    key = password
                elif 8 <= len(password.encode()) <= 63:
                    key = hashlib.pbkdf2_hmac("sha1", password.encode(), ssid.encode(), 4096, 32).hex()
                else:
                    raise ValueError("Enter an 8-63 byte WiFi password")
                settings = {"key_mgmt": "WPA-PSK", "psk": key}
            elif security == "WPA3-SAE" and password and not any(ord(c)<32 for c in password):
                settings = {"key_mgmt": "SAE", "ieee80211w": "2", "sae_password": f'"{password}"'}
            elif security in ("OPEN", "OWE"):
                settings = {"key_mgmt": "NONE" if security == "OPEN" else "OWE"}
            else:
                raise ValueError("WiFi security or credential unsupported")
            network = request(sock, "ADD_NETWORK")
        try:
            if new:
                for field, value in {"ssid": ssid.encode().hex(), **settings}.items():
                    request(sock, f"SET_NETWORK {network} {field} {value}")
            request(sock, f"SELECT_NETWORK {network}")
            deadline = time.monotonic() + 25
            while time.monotonic() < deadline:
                current = status(sock)
                if current.get("id") == network and current.get("wpa_state") == "COMPLETED":
                    break
                time.sleep(.3)
            else:
                raise RuntimeError("WiFi association timed out")
            for other in enabled - {network}:
                request(sock, f"ENABLE_NETWORK {other}")
            request(sock, "SAVE_CONFIG")
        except Exception:
            if new:
                request(sock, f"REMOVE_NETWORK {network}")
            previous = initial.get("id")
            if previous in enabled:
                request(sock, f"SELECT_NETWORK {previous}")
            for other in enabled:
                request(sock, f"ENABLE_NETWORK {other}")
            if not new and network not in enabled:
                request(sock, f"DISABLE_NETWORK {network}")
            raise
