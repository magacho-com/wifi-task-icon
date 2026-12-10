#!/usr/bin/env bash
# Removes wifi-task-icon. Use --all to also delete history and configuration.
set -euo pipefail

DATA="${XDG_DATA_HOME:-$HOME/.local/share}/wifi-task-icon"
CONF="${XDG_CONFIG_HOME:-$HOME/.config}/wifi-task-icon"

pkill -f '^/usr/bin/python3 -m wifi_task_icon' 2>/dev/null || true
rm -f "$HOME/.local/bin/wifi-task-icon" \
      "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/wifi-task-icon.desktop" \
      "${XDG_DATA_HOME:-$HOME/.local/share}/applications/wifi-task-icon.desktop"
rm -rf "$DATA/app" "$DATA/icons"

case "${1:-}" in
    --all | --tudo)
        rm -rf "$DATA" "$CONF"
        echo "Removed, including history and AP names."
        ;;
    *)
        echo "Removed. History kept in $DATA and names in $CONF (use --all to delete them)."
        ;;
esac
echo "If an AP was left locked, run: nmcli con modify id <profile> 802-11-wireless.bssid \"\" && nmcli con up id <profile>"
