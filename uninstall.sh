#!/usr/bin/env bash
# Remove o wifi-task-icon. Use --tudo para apagar também histórico e configuração.
set -euo pipefail

DADOS="${XDG_DATA_HOME:-$HOME/.local/share}/wifi-task-icon"
CONF="${XDG_CONFIG_HOME:-$HOME/.config}/wifi-task-icon"

pkill -f '^/usr/bin/python3 -m wifi_task_icon' 2>/dev/null || true
rm -f "$HOME/.local/bin/wifi-task-icon" \
      "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/wifi-task-icon.desktop" \
      "${XDG_DATA_HOME:-$HOME/.local/share}/applications/wifi-task-icon.desktop"
rm -rf "$DADOS/app" "$DADOS/icons"

if [ "${1:-}" = "--tudo" ]; then
    rm -rf "$DADOS" "$CONF"
    echo "Removido, incluindo histórico e nomes dos APs."
else
    echo "Removido. Histórico mantido em $DADOS e nomes em $CONF (use --tudo para apagar)."
fi
echo "Se algum AP ficou travado, rode: nmcli con modify id <perfil> 802-11-wireless.bssid \"\" && nmcli con up id <perfil>"
