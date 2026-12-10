"""Tray icon (AppIndicator) and measurement loop."""

import statistics
import threading
import time
from collections import deque

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("AyatanaAppIndicator3", "0.1")
from gi.repository import AyatanaAppIndicator3 as AppIndicator
from gi.repository import GLib, Gtk

from . import network
from .history import CSV_PATH, DATA_DIR, History, load_config, load_names, migrate_legacy_files, save_names
from .icons import generate_icons, icon

ICONS_DIR = DATA_DIR / "icons"
DOT = {"green": "🟢", "yellow": "🟡", "red": "🔴", "gray": "⚪"}


def notify(title, msg, icon_name="network-wireless"):
    network.sh("notify-send", "-a", "wifi-task-icon", "-i", icon_name, title, msg)


class App:
    def __init__(self, ssids=None):
        migrate_legacy_files()
        self.cfg = load_config()
        if ssids:
            self.cfg["ssids"] = ssids
        generate_icons(ICONS_DIR)
        self.names = load_names()
        self.history = History(days=self.cfg["history_days"])
        self.dev = network.wifi_interface()
        self.link = None
        self.last = None  # (loss, avg_rtt, max_rtt) of the latest measurement
        self.recent = deque(maxlen=6)
        self.aps = {}
        self.cycle = 0
        self.last_bssid = None  # last AP seen (survives disconnections)
        self.profile = None
        self.locked = None
        self.lock = threading.Lock()
        self.wake = threading.Event()

        self.ind = AppIndicator.Indicator.new(
            "wifi-task-icon", icon(ICONS_DIR, "gray", 0), AppIndicator.IndicatorCategory.HARDWARE
        )
        self.ind.set_status(AppIndicator.IndicatorStatus.ACTIVE)
        self.ind.set_title("Wi-Fi: quality per AP")
        self.build_menu()
        threading.Thread(target=self.loop, daemon=True).start()

    # --- helpers ---
    def tracked_ssids(self):
        """Tracked SSIDs: the configured ones or, if none, the current network."""
        if self.cfg["ssids"]:
            return set(self.cfg["ssids"])
        return {self.link["ssid"]} if self.link and self.link.get("ssid") else set()

    def label(self, bssid):
        n = self.names.get(bssid)
        return f"{n} ({network.short(bssid)})" if n else network.short(bssid)

    # --- measurement loop (thread) ---
    def loop(self):
        while True:
            try:
                self.measure()
            except Exception as e:  # noqa: BLE001 — never take the icon down
                print("measurement error:", repr(e), flush=True)
            GLib.idle_add(self.update_ui)
            self.wake.wait(self.cfg["interval"])
            self.wake.clear()

    def measure(self):
        if not self.dev:
            self.dev = network.wifi_interface()
            return

        link = network.current_link(self.dev)
        previous = self.last_bssid
        if link and link["bssid"] != previous:
            self.last_bssid = link["bssid"]
            if previous:
                self.recent.clear()
                print(f"{time.strftime('%H:%M:%S')} AP change {previous} -> {link['bssid']}", flush=True)
                notify("Wi-Fi: AP change", f"{self.label(previous)} → {self.label(link['bssid'])}")
        profile = network.active_profile(self.dev) if link else self.profile
        locked = network.locked_bssid(profile)

        with self.lock:
            self.link, self.profile, self.locked = link, profile, locked
        ssids = self.tracked_ssids()

        aps = network.list_aps(self.dev, ssids, rescan=self.cycle % self.cfg["scan_every"] == 0) if ssids else {}
        self.cycle += 1

        last = None
        if link and link["ssid"] in ssids:
            gw = network.gateway(self.dev)
            if gw:
                sent, received, avg, mx = network.ping(gw, self.cfg["pings"])
                last = (100 * (sent - received) / sent, avg, mx)
                self.recent.append((sent, received, avg))
                self.history.record(
                    {
                        "ts": f"{time.time():.0f}",
                        "bssid": link["bssid"],
                        "ssid": link["ssid"],
                        "channel": link["channel"],
                        "signal_dbm": link["signal_dbm"],
                        "rx_mbit": link["rx_mbit"],
                        "tx_mbit": link["tx_mbit"],
                        "sent": sent,
                        "received": received,
                        "rtt_avg_ms": f"{avg:.1f}" if avg is not None else "",
                        "rtt_max_ms": f"{mx:.1f}" if mx is not None else "",
                    }
                )
        with self.lock:
            self.aps = aps
            self.last = last

    # --- UI (GTK thread) ---
    def quality_now(self):
        if not self.recent:
            return None, None, "gray"
        sent = sum(r[0] for r in self.recent)
        received = sum(r[1] for r in self.recent)
        rtts = [r[2] for r in self.recent if r[2] is not None]
        loss = 100 * (sent - received) / sent
        rtt = statistics.median(rtts) if rtts else None
        return loss, rtt, network.classify(loss, rtt)

    def update_ui(self):
        with self.lock:
            link, last, locked = self.link, self.last, self.locked
        _loss, _rtt, color = self.quality_now()
        if not link:
            self.ind.set_icon_full(icon(ICONS_DIR, "gray", 0), "Disconnected")
            self.ind.set_label("no Wi-Fi", "")
        else:
            pct = network.dbm_to_pct(link["signal_dbm"] or -100)
            self.ind.set_icon_full(icon(ICONS_DIR, color, network.bars(pct)), f"AP {link['bssid']}")
            txt = ("🔒" if locked else "") + (self.names.get(link["bssid"]) or network.short(link["bssid"]))
            if last and last[1] is not None:
                txt += f" {last[1]:.0f}ms"
            elif last:
                txt += " no reply"
            self.ind.set_label(txt, "")
        self.build_menu()
        return False

    def add_item(self, menu, text, cb=None, sensitive=True, tooltip=None):
        it = Gtk.MenuItem(label=text)
        it.set_sensitive(sensitive)
        if cb:
            it.connect("activate", cb)
        if tooltip:
            it.set_tooltip_text(tooltip)
        menu.append(it)
        return it

    def build_menu(self):
        menu = Gtk.Menu()
        with self.lock:
            link, last, aps, locked = self.link, self.last, dict(self.aps), self.locked

        if link:
            loss, rtt, color = self.quality_now()
            self.add_item(
                menu,
                f"Connected: {self.label(link['bssid'])}  ·  {link['ssid']}  ·  channel {link['channel']}",
                sensitive=False,
            )
            self.add_item(
                menu,
                f"Signal {link['signal_dbm']} dBm  ·  ↓{link['rx_mbit']} ↑{link['tx_mbit']} Mbit/s",
                sensitive=False,
            )
            if loss is not None:
                ptxt = f"{rtt:.0f} ms" if rtt is not None else "no reply"
                maxtxt = f" (latest: max {last[2]:.0f} ms)" if last and last[2] is not None else ""
                self.add_item(
                    menu,
                    f"{DOT[color]} Gateway ping (last minute): {ptxt}, loss {loss:.0f}%{maxtxt}",
                    sensitive=False,
                )
        else:
            self.add_item(menu, "No Wi-Fi connection", sensitive=False)
        if locked:
            self.add_item(menu, f"🔒 Locked to {self.label(locked)} (roaming off)", sensitive=False)

        menu.append(Gtk.SeparatorMenuItem())
        ssids = self.tracked_ssids()
        caption = ", ".join(sorted(ssids)) if ssids else "(no network)"
        self.add_item(menu, f"APs of {caption} (click to lock to it):", sensitive=False)
        everything = dict(aps)
        for b in self.history.by_ap:  # include APs with history that are out of range now
            if self.history.ssid_of.get(b) not in ssids:
                continue
            everything.setdefault(b, {"bssid": b, "ssid": "", "channel": 0, "signal": None})
        for ap in sorted(everything.values(), key=lambda a: -(a["signal"] if a["signal"] is not None else -1)):
            b = ap["bssid"]
            s = self.history.summary(b)
            mark = "▶ " if link and link["bssid"] == b else "    "
            signal = f"{ap['signal']}%" if ap["signal"] is not None else "out of range"
            channel = f"ch {ap['channel']}" if ap["channel"] else ""
            if s:
                med = f"{s['median']:.0f}" if s["median"] is not None else "–"
                p90 = f"{s['p90']:.0f}" if s["p90"] is not None else "–"
                hist = f"{DOT[s['color']]} median {med} ms · p90 {p90} ms · loss {s['loss']:.1f}% · {s['n']} samples"
            else:
                hist = "⚪ no history"
            visible = ap["signal"] is not None
            self.add_item(
                menu,
                f"{mark}{self.label(b)}  {channel}  {signal}  —  {hist}",
                (lambda _w, bb=b: self.connect_to(bb)) if visible else None,
                sensitive=visible,
                tooltip=b,
            )

        menu.append(Gtk.SeparatorMenuItem())
        self.add_item(menu, "Refresh now (scan)", self.force_scan)
        if link:
            self.add_item(menu, "Name the current AP…", lambda _w, bb=link["bssid"]: self.rename_ap(bb))
        self.add_item(
            menu,
            "Back to automatic roaming" + (" (unlock)" if locked else ""),
            lambda _w: self.connect_to(None),
            sensitive=bool(locked),
        )
        self.add_item(menu, "Open measurements spreadsheet", lambda _w: network.sh("xdg-open", str(CSV_PATH)))
        self.add_item(menu, "Quit", lambda _w: Gtk.main_quit())
        menu.show_all()
        self.ind.set_menu(menu)

    # --- actions ---
    def force_scan(self, _w=None):
        self.cycle = 0
        self.wake.set()

    def connect_to(self, bssid):
        def run():
            profile = self.profile
            if not profile:
                notify("Wi-Fi", "Could not find the active connection profile.", "dialog-error")
                return
            notify("Wi-Fi", f"Switching to {self.label(bssid)}…" if bssid else "Going back to automatic roaming…")
            ok, error = network.lock_bssid(profile, bssid)
            current = (network.current_link(self.dev) or {}).get("bssid")
            if not ok:
                msg = f"Failed: {error}"
            elif bssid and current != bssid:
                msg = f"Asked for {self.label(bssid)} but connected to {self.label(current)}"
            else:
                msg = f"Connected to {self.label(current)}" + (" (locked)" if bssid else " (automatic roaming)")
            notify("Wi-Fi", msg, "network-wireless" if ok else "dialog-error")
            self.recent.clear()
            self.wake.set()

        threading.Thread(target=run, daemon=True).start()

    def rename_ap(self, bssid):
        d = Gtk.Dialog(title=f"Name of AP {bssid}", flags=0)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK)
        e = Gtk.Entry(text=self.names.get(bssid, ""), activates_default=True)
        e.set_placeholder_text("e.g. Room 3, Kitchen, Reception")
        d.set_default_response(Gtk.ResponseType.OK)
        d.get_content_area().add(e)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            n = e.get_text().strip()
            if n:
                self.names[bssid] = n
            else:
                self.names.pop(bssid, None)
            save_names(self.names)
        d.destroy()
        self.update_ui()


def run(ssids=None):
    App(ssids)
    Gtk.main()
