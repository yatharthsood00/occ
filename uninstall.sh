#!/usr/bin/env bash
# uninstall.sh - remove occ
set -e

echo "=== occ uninstaller ==="

systemctl --user stop occ-proxy 2>/dev/null || true
systemctl --user disable occ-proxy 2>/dev/null || true
rm -f "$HOME/.config/systemd/user/occ-proxy.service"
systemctl --user daemon-reload

rm -f "$HOME/.local/bin/occ"
rm -rf "$HOME/.local/share/occ"

echo "Uninstalled."
