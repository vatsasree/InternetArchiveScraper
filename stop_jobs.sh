#!/bin/bash

NODES_FILE="/home/sreevatsa.s/nodes.txt"
SSH_USER="sreevatsa.s"   # <-- change this if needed

if [ ! -f "$NODES_FILE" ]; then
    echo "Error: $NODES_FILE not found."
    exit 1
fi

echo "Stopping all download and split workers across all nodes..."

while read -r node_name node_ip; do
    # skip empty / malformed lines
    [[ -z "$node_name" || -z "$node_ip" ]] && continue

    echo "Stopping jobs on $node_name ($node_ip)..."

    ssh -o StrictHostKeyChecking=no "${SSH_USER}@${node_ip}" << 'EOF'
        echo "Active sessions:"
        tmux ls 2>/dev/null || echo "No tmux sessions"

        tmux kill-session -t ia_download 2>/dev/null
        tmux kill-session -t ia_split 2>/dev/null

        echo "After kill:"
        tmux ls 2>/dev/null || echo "No tmux sessions left"
EOF

done < "$NODES_FILE"

echo "========================================================="
echo "All workers have been paused!"
echo "========================================================="