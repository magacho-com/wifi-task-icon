# wifi-task-icon

Linux tray icon that shows **which access point (AP) you are connected to** and **the quality
of every AP in the network**, so you can find the one that is misbehaving.

On networks with several APs sharing one SSID (offices, for example), "the Wi-Fi is bad" almost
always means "*one* AP is bad". The icon measures latency and packet loss to the gateway every
10 s, records everything per AP, and lets you lock the connection to each AP to compare them.

## What it shows

**In the panel:** signal bars coloured by quality, plus the current AP and the ping, e.g. `11:DD 23ms`.

| Colour | Rule (ping to the gateway, last minute) |
|---|---|
| 🟢 | loss < 1 % and median < 30 ms |
| 🟡 | loss < 5 % and median < 150 ms |
| 🔴 | worse than that, or no reply |

**In the menu:**

- Current AP: channel, signal (dBm), link download/upload rates, ping and loss.
- Every AP of the network, sorted by signal, with the history of the time you spent on each:
  median, p90, % loss and number of samples.
- **Clicking an AP locks the connection to it** (🔒 in the panel). *Back to automatic roaming* unlocks.
- *Name the current AP…* (e.g. "Room 3", "Kitchen"): names replace the BSSID everywhere.
- *Open measurements spreadsheet*: the CSV with every measurement.
- A notification on every AP change, including automatic ones (roaming).

## Requirements

- Linux with NetworkManager, `iw` and `ping`.
- System Python 3 with PyGObject and AyatanaAppIndicator3.
- On GNOME, the AppIndicator extension (enabled by default on Ubuntu). KDE, XFCE, Cinnamon and
  the like show tray icons out of the box.

On Ubuntu/Debian:

```bash
sudo apt install network-manager iw libnotify-bin python3-gi gir1.2-ayatanaappindicator3-0.1
```

## Installation

```bash
git clone https://github.com/magacho-com/wifi-task-icon.git
cd wifi-task-icon
./install.sh
```

Installs for your user only (no `sudo`), under `~/.local`, and starts by itself at login.
To remove it: `./uninstall.sh` (or `./uninstall.sh --all` to delete the history too).

To run without installing:

```bash
PYTHONPATH=src /usr/bin/python3 -m wifi_task_icon
```

## Mapping your APs

1. Spend a few minutes on each AP: click it in the menu and use the computer normally.
2. Give each one a name after its location (*Name the current AP…*).
3. Compare the colours, the p90 and the loss in the menu, or analyse the CSV.
4. When done, click *Back to automatic roaming*. **While locked, the computer does not switch
   APs by itself, even if you move to another room.**

## Configuration

By default it tracks whichever network you are connected to. To pin one or more SSIDs:

```bash
wifi-task-icon --ssid Office --ssid Office-5G
# or
WTI_SSIDS=Office,Office-5G wifi-task-icon
```

Or create `~/.config/wifi-task-icon/config.json` (every key is optional):

```json
{
  "ssids": ["Office"],
  "interval": 10,
  "scan_every": 6,
  "pings": 5,
  "history_days": 7
}
```

| Key | Default | Meaning |
|---|---|---|
| `ssids` | `[]` | tracked SSIDs; empty = the current network |
| `interval` | `10` | seconds between measurements |
| `scan_every` | `6` | cycles between forced scans (6 × 10 s = 1 min). Scans may cause small latency spikes |
| `pings` | `5` | gateway pings per measurement |
| `history_days` | `7` | days of history used in the statistics |

## Files

| Path | Contents |
|---|---|
| `~/.local/share/wifi-task-icon/measurements.csv` | one row per measurement: time, BSSID, SSID, channel, signal, rates, pings, average and max RTT |
| `~/.config/wifi-task-icon/names.json` | the names you gave the APs |
| `~/.config/wifi-task-icon/config.json` | configuration (optional) |

**Upgrading from 0.1:** the first run renames `medicoes.csv` → `measurements.csv` (rewriting only
the header) and `nomes.json` → `names.json`, keeping every row and name. The old config keys
(`intervalo`, `scan_a_cada`, `hist_dias`) are still accepted.

## How it works

- `iw dev <if> link`: current AP, signal and rates.
- `nmcli dev wifi list`: visible APs of the SSID (with `--rescan yes` every `scan_every` cycles).
- `ping` to the default gateway: latency and loss. The gateway is the first hop, so the number
  reflects the Wi-Fi and not the internet.
- **Locking to an AP** sets `802-11-wireless.bssid` on the NetworkManager profile and reconnects.
  The obvious `nmcli con up <profile> ap <BSSID>` does not work: NetworkManager passes only the
  SSID to `wpa_supplicant`, which goes back to whichever AP it prefers.

## Development

```bash
PYTHONPATH=src python3 -m pytest -q
ruff check . && ruff format --check .
```

`network.py` and `history.py` have no GTK dependency and are covered by tests; `app.py` is the UI.

Work is tracked in [GitHub issues](https://github.com/magacho-com/wifi-task-icon/issues).

## License

[MIT](LICENSE)
