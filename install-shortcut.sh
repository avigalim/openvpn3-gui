#!/bin/bash
# Creates (or removes with --remove) an application menu entry for OpenVPN 3 GUI.
set -e

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
DESKTOP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
DESKTOP_FILE="$DESKTOP_DIR/openvpn3-gui.desktop"

if [ "$1" = "--remove" ]; then
    rm -f "$DESKTOP_FILE"
    echo "Removed $DESKTOP_FILE"
    exit 0
fi

if [ ! -x "$APP_DIR/myenv/bin/python" ]; then
    echo "Virtualenv not found. Run the Setup steps in the README first." >&2
    exit 1
fi

mkdir -p "$DESKTOP_DIR"
cat > "$DESKTOP_FILE" <<DESKTOP
[Desktop Entry]
Type=Application
Name=OpenVPN 3
Comment=VPN connection manager
Exec="$APP_DIR/openvpn3-gui.sh"
Icon=network-vpn
Terminal=false
Categories=Network;
StartupWMClass=openvpn3-gui
DESKTOP

command -v update-desktop-database >/dev/null && update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true
echo "Created $DESKTOP_FILE"
echo "Look for \"OpenVPN 3\" in your application menu."
