#!/usr/bin/env bash
# Installs wifi-task-icon for the current user (no sudo) and starts it at login.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
LIB="${XDG_DATA_HOME:-$HOME/.local/share}/wifi-task-icon/app"
BIN="$HOME/.local/bin"
AUTOSTART="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"

missing=()
command -v nmcli >/dev/null || missing+=("network-manager")
command -v iw >/dev/null || missing+=("iw")
command -v notify-send >/dev/null || missing+=("libnotify-bin")
/usr/bin/python3 - <<'EOF' 2>/dev/null || missing+=("python3-gi gir1.2-ayatanaappindicator3-0.1")
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("AyatanaAppIndicator3", "0.1")
from gi.repository import Gtk, AyatanaAppIndicator3
EOF
if [ ${#missing[@]} -gt 0 ]; then
    echo "Missing dependencies. On Ubuntu/Debian:"
    echo "  sudo apt install ${missing[*]}"
    exit 1
fi

mkdir -p "$LIB" "$BIN" "$AUTOSTART" "$APPS"
rm -rf "$LIB/wifi_task_icon"
cp -r "$HERE/src/wifi_task_icon" "$LIB/"
find "$LIB" -name __pycache__ -prune -exec rm -rf {} +

cat > "$BIN/wifi-task-icon" <<EOF
#!/bin/sh
PYTHONPATH="$LIB" exec /usr/bin/python3 -m wifi_task_icon "\$@"
EOF
chmod +x "$BIN/wifi-task-icon"

sed "s|@BIN@|$BIN|" "$HERE/packaging/wifi-task-icon.desktop" > "$APPS/wifi-task-icon.desktop"
cp "$APPS/wifi-task-icon.desktop" "$AUTOSTART/wifi-task-icon.desktop"

echo "Installed at $BIN/wifi-task-icon (starts by itself at next login)."
case "${1:-}" in
    --no-start | --sem-iniciar) ;;
    *)
        pkill -f '^/usr/bin/python3 -m wifi_task_icon' 2>/dev/null || true
        (setsid "$BIN/wifi-task-icon" >/dev/null 2>&1 < /dev/null &)
        echo "Started."
        ;;
esac
case "${XDG_CURRENT_DESKTOP:-}" in
    *GNOME*) echo "On GNOME the icon only shows up with the AppIndicator extension (enabled by default on Ubuntu)." ;;
esac
