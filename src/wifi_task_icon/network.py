"""Wi-Fi state readers (iw, nmcli, ip, ping). No GTK dependency."""

import re
import subprocess


def sh(*cmd, timeout=20):
    try:
        return subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=timeout).stdout
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return ""


def short(bssid):
    """Last two octets of the BSSID, enough to tell the APs of one network apart."""
    return bssid[-5:].upper() if bssid else "--"


def channel_of(freq_mhz):
    f = int(freq_mhz)
    if 2412 <= f <= 2472:
        return (f - 2407) // 5
    if f == 2484:
        return 14
    if 5000 <= f <= 5900:
        return (f - 5000) // 5
    if 5955 <= f <= 7115:
        return (f - 5950) // 5
    return 0


def dbm_to_pct(dbm):
    """Same rough scale NetworkManager uses: -100 dBm = 0 %, -50 dBm = 100 %."""
    return min(100, max(0, 2 * (int(dbm) + 100)))


def classify(loss, rtt, limits=(1, 30, 5, 150)):
    """'green' / 'yellow' / 'red' from packet loss (%) and RTT (ms) to the gateway."""
    loss_ok, rtt_ok, loss_warn, rtt_warn = limits
    if rtt is None or loss >= 20:
        return "red"
    if loss < loss_ok and rtt < rtt_ok:
        return "green"
    if loss < loss_warn and rtt < rtt_warn:
        return "yellow"
    return "red"


def bars(signal_pct):
    return 0 if signal_pct is None else min(4, max(1, round(signal_pct / 25)))


# ---------------------------------------------------------------- parsers
def parse_iw_link(text):
    m = re.search(r"Connected to ([0-9a-fA-F:]{17})", text)
    if not m:
        return None
    info = {"bssid": m.group(1).upper()}
    for key, rx in (
        ("ssid", r"SSID: (.*)"),
        ("freq", r"freq: ([\d.]+)"),
        ("signal_dbm", r"signal: (-?\d+)"),
        ("rx_mbit", r"rx bitrate: ([\d.]+)"),
        ("tx_mbit", r"tx bitrate: ([\d.]+)"),
    ):
        mm = re.search(rx, text)
        info[key] = mm.group(1).strip() if mm else ""
    info["channel"] = channel_of(float(info["freq"])) if info["freq"] else 0
    return info


def split_nmcli(line):
    """Split a `nmcli -t` line, honouring ':' escaped as '\\:'."""
    return [p.replace("\\:", ":").replace("\\\\", "\\") for p in re.split(r"(?<!\\):", line)]


def parse_nmcli_aps(text, ssids):
    """Output of `nmcli -t -f BSSID,SSID,CHAN,SIGNAL dev wifi list` → {bssid: ap}."""
    aps = {}
    for line in text.splitlines():
        parts = split_nmcli(line)
        if len(parts) < 4 or parts[1] not in ssids:
            continue
        bssid = parts[0].upper()
        aps[bssid] = {"bssid": bssid, "ssid": parts[1], "channel": int(parts[2] or 0), "signal": int(parts[3] or 0)}
    return aps


def parse_ping(text, default_sent):
    """Output of `ping -q` → (sent, received, avg_rtt_ms, max_rtt_ms)."""
    m = re.search(r"(\d+) packets transmitted, (\d+) received", text)
    if not m:
        return default_sent, 0, None, None
    sent, received = int(m.group(1)), int(m.group(2))
    r = re.search(r"= [\d.]+/([\d.]+)/([\d.]+)/", text)
    return sent, received, (float(r.group(1)) if r else None), (float(r.group(2)) if r else None)


# ---------------------------------------------------------------- system
def wifi_interface():
    for line in sh("nmcli", "-t", "-f", "DEVICE,TYPE", "dev").splitlines():
        dev, _, kind = line.partition(":")
        if kind == "wifi":
            return dev
    return None


def current_link(dev):
    return parse_iw_link(sh("iw", "dev", dev, "link"))


def gateway(dev):
    for line in sh("ip", "route", "show", "default", "dev", dev).splitlines():
        p = line.split()
        if "via" in p:
            return p[p.index("via") + 1]
    return None


def ping(target, n=5):
    out = sh("ping", "-n", "-q", "-c", str(n), "-i", "0.2", "-W", "1", target, timeout=15)
    return parse_ping(out, n)


def list_aps(dev, ssids, rescan):
    out = sh(
        "nmcli",
        "-t",
        "-f",
        "BSSID,SSID,CHAN,SIGNAL",
        "dev",
        "wifi",
        "list",
        "ifname",
        dev,
        "--rescan",
        "yes" if rescan else "no",
        timeout=40,
    )
    return parse_nmcli_aps(out, ssids)


def active_profile(dev):
    """Name of the NetworkManager profile active on the device (may differ from the SSID)."""
    for line in sh("nmcli", "-t", "-f", "NAME,DEVICE", "con", "show", "--active").splitlines():
        parts = split_nmcli(line)
        if len(parts) >= 2 and parts[1] == dev:
            return parts[0]
    return None


def locked_bssid(profile):
    if not profile:
        return None
    out = sh("nmcli", "-g", "802-11-wireless.bssid", "con", "show", "id", profile).strip()
    return out.replace("\\", "").upper() or None


def lock_bssid(profile, bssid):
    """Set (or clear, with bssid=None) the profile's fixed BSSID and reconnect.

    `nmcli con up ... ap BSSID` is not enough: NetworkManager hands only the SSID
    to wpa_supplicant, which goes back to whichever AP it prefers. With
    802-11-wireless.bssid set on the profile it stays on the requested AP until
    the lock is removed.
    Returns (ok, error_message).
    """
    mod = subprocess.run(
        ["nmcli", "con", "modify", "id", profile, "802-11-wireless.bssid", bssid or ""],
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if mod.returncode != 0:
        return False, f"could not change the profile: {mod.stderr.strip()}"
    up = subprocess.run(["nmcli", "con", "up", "id", profile], check=False, capture_output=True, text=True, timeout=90)
    if up.returncode != 0:
        return False, up.stderr.strip()
    return True, ""
