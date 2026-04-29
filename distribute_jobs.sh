#!/bin/bash

# Define paths and files
IDS_FILE="all_archive_ids.txt"
NODES_FILE="/home/sreevatsa.s/nodes.txt"
CHUNK_PREFIX="chunk_id_"

if [ ! -f "$IDS_FILE" ]; then
    echo "Error: $IDS_FILE not found in current directory."
    exit 1
fi

if [ ! -f "$NODES_FILE" ]; then
    echo "Error: $NODES_FILE not found."
    exit 1
fi

# 1. Start Redis on current host (preserve if already running)
if [ "$(docker inspect -f '{{.State.Running}}' archive_redis 2>/dev/null)" = "true" ]; then
    echo "Redis container 'archive_redis' is already running. Preserving progress data..."
else
    echo "Spinning up fresh Redis container..."
    docker rm -f archive_redis 2>/dev/null
    docker run -d --name archive_redis -p 6379:6379 redis
    if [ $? -ne 0 ]; then
        echo "Failed to start Redis container. Make sure Docker is running."
        exit 1
    fi
fi

# Get current host IP to pass to workers (uses hostname -I and picks the first one, adjust if needed)
HOST_IP=$(hostname -I | awk '{print $1}')
echo "Redis is running on $HOST_IP:6379"

# 2. Split IDs
# First count how many lines to distribute
TOTAL_LINES=$(wc -l < "$IDS_FILE")
NUM_NODES=$(awk 'END {print NR}' "$NODES_FILE")

echo "Splitting $TOTAL_LINES IDs across $NUM_NODES nodes..."
rm -f ${CHUNK_PREFIX}*
# Split evenly by lines
split -d -a 2 -n l/$NUM_NODES "$IDS_FILE" "$CHUNK_PREFIX"

# 3. Distribute and Execute
NODE_INDEX=0

while read -r node_name node_ip; do
    if [ -z "$node_name" ] || [ -z "$node_ip" ]; then
        continue
    fi

    # Format the chunk index to match split output (00, 01, ..., 31)
    CHUNK_EXT=$(printf "%02d" $NODE_INDEX)
    CHUNK_FILE="${CHUNK_PREFIX}${CHUNK_EXT}"

    if [ ! -f "$CHUNK_FILE" ]; then
        echo "Warning: No chunk file $CHUNK_FILE found for $node_name. Skipping."
        continue
    fi

    echo "Deploying to $node_name ($node_ip) with $CHUNK_FILE..."

    # scp the files over
    scp -o StrictHostKeyChecking=no "$CHUNK_FILE" node_download_worker.sh node_split_worker.py download_single_item.py "$node_ip:~/"

    # ssh and run via tmux
    ssh -o StrictHostKeyChecking=no "$node_ip" << EOF
        # Ensure tmux is installed (optional but good practice)
        
        # Kill previous sessions if they exist
        tmux kill-session -t ia_download 2>/dev/null
        tmux kill-session -t ia_split 2>/dev/null
        
        # Start download worker in tmux
        tmux new-session -d -s ia_download "bash ~/node_download_worker.sh ~/$CHUNK_FILE $HOST_IP; read -p 'Done. Press enter.'"
        
        # Start split worker in tmux, activating conda inline
        tmux new-session -d -s ia_split "
            if [ -f \"\$HOME/miniconda/etc/profile.d/conda.sh\" ]; then
                source \"\$HOME/miniconda/etc/profile.d/conda.sh\"
            elif [ -f \"\$HOME/miniconda3/etc/profile.d/conda.sh\" ]; then
                source \"\$HOME/miniconda3/etc/profile.d/conda.sh\"
            else
                eval \"\\\$(conda shell.bash hook)\"
            fi
            conda activate sreevatsa_test
            REDIS_HOST=$HOST_IP python ~/node_split_worker.py; read -p 'Done. Press enter.'
        "
EOF

    NODE_INDEX=$((NODE_INDEX + 1))
    
done < "$NODES_FILE"

echo "========================================================="
echo "Deployment Complete!"
echo "All $NUM_NODES nodes have been initialized."
echo "You can monitor progress by running: python monitor.py"
echo "========================================================="
