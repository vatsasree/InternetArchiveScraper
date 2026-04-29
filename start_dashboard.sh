#!/bin/bash

echo "Starting Web Dashboard and Cloudflare Tunnel..."

# Ensure we are in the conda environment
if [ -f "$HOME/miniconda/etc/profile.d/conda.sh" ]; then
    source "$HOME/miniconda/etc/profile.d/conda.sh"
elif [ -f "$HOME/miniconda3/etc/profile.d/conda.sh" ]; then
    source "$HOME/miniconda3/etc/profile.d/conda.sh"
else
    eval "$(conda shell.bash hook)"
fi
conda activate sreevatsa_test

# Install Flask if missing
pip install flask >/dev/null 2>&1

# Download cloudflared if not exists
if [ ! -f "cloudflared" ]; then
    echo "Downloading cloudflared..."
    wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -O cloudflared
    chmod +x cloudflared
fi

# Kill existing dashboard sessions
tmux kill-session -t dashboard 2>/dev/null
tmux kill-session -t cloudflare 2>/dev/null

echo "Starting Flask Backend on port 5000..."
tmux new-session -d -s dashboard "
    if [ -f \"\$HOME/miniconda/etc/profile.d/conda.sh\" ]; then
        source \"\$HOME/miniconda/etc/profile.d/conda.sh\"
    fi
    conda activate sreevatsa_test
    python web_dashboard.py
"

echo "Starting Cloudflare Quick Tunnel..."
rm -f cloudflare.log
tmux new-session -d -s cloudflare "./cloudflared tunnel --url http://localhost:5000 > cloudflare.log 2>&1"

echo "Waiting for Cloudflare to generate URL..."
sleep 5

# Extract the TryCloudflare URL
CF_URL=$(grep -o 'https://[-a-zA-Z0-9]*\.trycloudflare\.com' cloudflare.log | head -n 1)

if [ -z "$CF_URL" ]; then
    echo "Failed to extract Cloudflare URL. You can check the logs by running: tmux attach -t cloudflare"
else
    echo "============================================================"
    echo "✅ LIVE DASHBOARD IS RUNNING!"
    echo "🌐 View it anywhere at: $CF_URL"
    echo "============================================================"
fi
