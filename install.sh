#!/usr/bin/env bash
# Instala o wifi-task-icon para o usuário atual (sem sudo) e ativa no login.
set -euo pipefail

AQUI="$(cd "$(dirname "$0")" && pwd)"
LIB="${XDG_DATA_HOME:-$HOME/.local/share}/wifi-task-icon/app"
BIN="$HOME/.local/bin"
AUTOSTART="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"

falta=()
command -v nmcli >/dev/null || falta+=("network-manager")
command -v iw >/dev/null || falta+=("iw")
command -v notify-send >/dev/null || falta+=("libnotify-bin")
/usr/bin/python3 - <<'EOF' 2>/dev/null || falta+=("python3-gi gir1.2-ayatanaappindicator3-0.1")
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("AyatanaAppIndicator3", "0.1")
from gi.repository import Gtk, AyatanaAppIndicator3
EOF
if [ ${#falta[@]} -gt 0 ]; then
    echo "Faltam dependências. No Ubuntu/Debian:"
    echo "  sudo apt install ${falta[*]}"
    exit 1
fi

mkdir -p "$LIB" "$BIN" "$AUTOSTART" "$APPS"
rm -rf "$LIB/wifi_task_icon"
cp -r "$AQUI/src/wifi_task_icon" "$LIB/"
find "$LIB" -name __pycache__ -prune -exec rm -rf {} +

cat > "$BIN/wifi-task-icon" <<EOF
#!/bin/sh
PYTHONPATH="$LIB" exec /usr/bin/python3 -m wifi_task_icon "\$@"
EOF
chmod +x "$BIN/wifi-task-icon"

sed "s|@BIN@|$BIN|" "$AQUI/packaging/wifi-task-icon.desktop" > "$APPS/wifi-task-icon.desktop"
cp "$APPS/wifi-task-icon.desktop" "$AUTOSTART/wifi-task-icon.desktop"

echo "Instalado em $BIN/wifi-task-icon (abre sozinho no próximo login)."
if [ "${1:-}" != "--sem-iniciar" ]; then
    pkill -f '^/usr/bin/python3 -m wifi_task_icon' 2>/dev/null || true
    (setsid "$BIN/wifi-task-icon" >/dev/null 2>&1 < /dev/null &)
    echo "Iniciado."
fi
case "${XDG_CURRENT_DESKTOP:-}" in
    *GNOME*) echo "No GNOME o ícone só aparece com a extensão AppIndicator (já vem ativa no Ubuntu)." ;;
esac
