
#!/bin/bash

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
CLOUDFLARED="$(command -v cloudflared)"
LOCAL_URL="http://127.0.0.1:5001"

echo "======================================"
echo " AI Job Assistant - Cloudflare Tunnel"
echo "======================================"

if [ -z "$CLOUDFLARED" ]; then
    echo "ERROR: cloudflared is not installed."
    exit 1
fi

cd "$PROJECT_DIR" || exit 1

echo ""
echo "Checking Flask API..."

if ! curl -fsS "$LOCAL_URL/health"; then
    echo ""
    echo "ERROR: Flask API is not responding."
    echo "Check the notification API LaunchAgent."
    exit 1
fi

echo ""

if pgrep -f 'cloudflared tunnel --url http://127.0.0.1:5001' >/dev/null; then
    echo "A Flask Cloudflare Tunnel is already running."
    exit 0
fi

echo "Starting Cloudflare Quick Tunnel..."
echo "Keep this Terminal window open."
echo "Press Ctrl+C to stop the tunnel."

exec "$CLOUDFLARED" tunnel --url "$LOCAL_URL"
