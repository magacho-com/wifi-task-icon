"""Configuration, paths and per-AP measurement history (CSV). No GTK dependency."""

import csv
import json
import os
import statistics
import time
from collections import defaultdict, deque
from pathlib import Path

from .network import classify

_XDG_DATA = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
_XDG_CONF = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
DATA_DIR = _XDG_DATA / "wifi-task-icon"
CONF_DIR = _XDG_CONF / "wifi-task-icon"
CSV_NAME = "measurements.csv"
NAMES_NAME = "names.json"
CSV_PATH = DATA_DIR / CSV_NAME
NAMES_PATH = CONF_DIR / NAMES_NAME
CONFIG_PATH = CONF_DIR / "config.json"

FIELDS = [
    "ts",
    "bssid",
    "ssid",
    "channel",
    "signal_dbm",
    "rx_mbit",
    "tx_mbit",
    "sent",
    "received",
    "rtt_avg_ms",
    "rtt_max_ms",
]

DEFAULTS = {
    "ssids": [],  # empty = follow whichever network you are connected to
    "interval": 10,  # seconds between measurements
    "scan_every": 6,  # cycles between forced scans (6 x 10 s = 1 min)
    "pings": 5,  # gateway pings per measurement
    "history_days": 7,  # days of history used in the statistics
}

# v0.1 wrote files, columns and config keys in Portuguese. Read once, then migrated.
LEGACY_FIELDS = [
    "ts",
    "bssid",
    "ssid",
    "canal",
    "sinal_dbm",
    "rx_mbit",
    "tx_mbit",
    "enviados",
    "recebidos",
    "rtt_med_ms",
    "rtt_max_ms",
]
LEGACY_CONFIG_KEYS = {"intervalo": "interval", "scan_a_cada": "scan_every", "hist_dias": "history_days"}


def migrate_legacy_files(data_dir=DATA_DIR, conf_dir=CONF_DIR):
    """Move v0.1 files (medicoes.csv, nomes.json) to the English names, keeping every row.

    Does nothing when the new file already exists or the old CSV header is not the
    one v0.1 wrote: in both cases there is no safe automatic answer.
    """
    old_csv, new_csv = data_dir / "medicoes.csv", data_dir / CSV_NAME
    if old_csv.exists() and not new_csv.exists():
        with old_csv.open(newline="") as f:  # keep the CRLF that csv wrote
            lines = f.readlines()
        if lines and lines[0].strip() == ",".join(LEGACY_FIELDS):
            lines[0] = ",".join(FIELDS) + "\r\n"
            tmp = new_csv.with_suffix(".tmp")
            tmp.write_text("".join(lines), newline="")
            tmp.replace(new_csv)
            old_csv.unlink()
    old_names, new_names = conf_dir / "nomes.json", conf_dir / NAMES_NAME
    if old_names.exists() and not new_names.exists():
        old_names.replace(new_names)


def load_config():
    cfg = dict(DEFAULTS)
    if CONFIG_PATH.exists():
        try:
            user = json.loads(CONFIG_PATH.read_text())
            cfg.update({LEGACY_CONFIG_KEYS.get(k, k): v for k, v in user.items()})
        except (OSError, ValueError, AttributeError) as e:
            print(f"config.json ignored: {e}", flush=True)
    env = os.environ.get("WTI_SSIDS")
    if env:
        cfg["ssids"] = [s.strip() for s in env.split(",") if s.strip()]
    return cfg


def load_names():
    try:
        return json.loads(NAMES_PATH.read_text())
    except (OSError, ValueError):
        return {}


def save_names(names):
    CONF_DIR.mkdir(parents=True, exist_ok=True)
    NAMES_PATH.write_text(json.dumps(names, indent=2, ensure_ascii=False))


class History:
    def __init__(self, path=CSV_PATH, days=7):
        self.path = Path(path)
        self.by_ap = defaultdict(lambda: deque(maxlen=5000))
        self.ssid_of = {}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            cutoff = time.time() - days * 86400
            with self.path.open() as f:
                for r in csv.DictReader(f):
                    try:
                        if float(r["ts"]) >= cutoff:
                            self._add(r)
                    except (KeyError, TypeError, ValueError):
                        pass
        else:
            with self.path.open("w", newline="") as f:
                csv.writer(f).writerow(FIELDS)

    def _add(self, r):
        self.ssid_of[r["bssid"]] = r.get("ssid", "")
        self.by_ap[r["bssid"]].append(
            (int(r["sent"]), int(r["received"]), float(r["rtt_avg_ms"]) if r["rtt_avg_ms"] else None)
        )

    def record(self, r):
        self._add(r)
        with self.path.open("a", newline="") as f:
            csv.DictWriter(f, FIELDS).writerow(r)

    def summary(self, bssid):
        samples = self.by_ap.get(bssid)
        if not samples:
            return None
        sent = sum(s[0] for s in samples)
        received = sum(s[1] for s in samples)
        rtts = sorted(s[2] for s in samples if s[2] is not None)
        loss = 100 * (sent - received) / sent if sent else 0
        median = statistics.median(rtts) if rtts else None
        p90 = rtts[int(0.9 * (len(rtts) - 1))] if rtts else None
        return {"loss": loss, "median": median, "p90": p90, "n": len(samples), "color": classify(loss, median)}
