#!/usr/bin/env bash
# install.sh - install occ (OpenCode Go → Claude Code bridge)
set -e

echo "=== occ installer ==="
echo

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
INSTALL_BIN="$HOME/.local/bin"
INSTALL_DATA="$HOME/.local/share/occ"
SERVICE_DIR="$HOME/.config/systemd/user"

mkdir -p "$INSTALL_BIN" "$INSTALL_DATA" "$SERVICE_DIR"

# Copy proxy
cp "$SCRIPT_DIR/proxy.py" "$INSTALL_DATA/proxy.py"
chmod +x "$INSTALL_DATA/proxy.py"

# Symlink launcher
ln -sf "$SCRIPT_DIR/occ" "$INSTALL_BIN/occ"
chmod +x "$INSTALL_BIN/occ"

# Install systemd service
sed "s|%h/.local/share/occ|$HOME/.local/share/occ|g" "$SCRIPT_DIR/occ-proxy.service" > "$SERVICE_DIR/occ-proxy.service"
systemctl --user daemon-reload
systemctl --user enable occ-proxy

echo
echo "Install complete."
echo

# Prompt for API key
if [[ -f "$INSTALL_DATA/apikey" ]]; then
    echo "API key already set."
else
    echo -n "Enter your OpenCode Go/Zen API key: "
    read -r KEY
    if [[ -n "$KEY" ]]; then
        echo "$KEY" > "$INSTALL_DATA/apikey"
        chmod 600 "$INSTALL_DATA/apikey"
        echo "Key saved."
    else
        echo "Skipped. Set it later with:  occ key sk-..."
    fi
fi

# Start the proxy
systemctl --user start occ-proxy 2>/dev/null && echo "Proxy started." || echo "Proxy will start on next login."

echo
echo "Add to your PATH if not already there:"
echo "  export PATH=\"\$HOME/.local/bin:\$PATH\""
echo
echo "Usage:"
echo "  occ minimax-m3          # launch Claude Code with MiniMax M3"
echo "  occ qwen3.7-plus        # launch with Qwen 3.7 Plus"
echo "  occ minimax-m3 -p \"hi\"  # one-shot prompt"
echo "  occ status               # health check"
echo "  occ key sk-...           # set/update API key"
