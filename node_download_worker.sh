#!/bin/bash

# Arguments
CHUNK_FILE=$1
REDIS_HOST=$2

if [ -z "$CHUNK_FILE" ]; then
    echo "Usage: $0 <chunk_file> [redis_host]"
    exit 1
fi

BASE_DIR="/opt/dlami/nvme/sreevatsa.s/scraped_data/archive_pdfs"
mkdir -p "$BASE_DIR"

# Initialize conda
if [ -f "$HOME/miniconda/etc/profile.d/conda.sh" ]; then
    source "$HOME/miniconda/etc/profile.d/conda.sh"
elif [ -f "$HOME/miniconda3/etc/profile.d/conda.sh" ]; then
    source "$HOME/miniconda3/etc/profile.d/conda.sh"
else
    eval "$(conda shell.bash hook)"
fi

conda activate sreevatsa_test

echo "Starting distributed download worker for chunk: $CHUNK_FILE"
echo "Saving to: $BASE_DIR"

# Use xargs to run 10 parallel download streams per node
# Bypassing the 'ia' tool to avoid metadata API rate limits
cat "$CHUNK_FILE" | xargs -n 1 -P 10 -I {} bash -c "
    source \"$HOME/miniconda/etc/profile.d/conda.sh\" || true
    conda activate sreevatsa_test || true
    REDIS_HOST=\"$REDIS_HOST\" python ~/download_single_item.py {} \"$BASE_DIR\"
"

echo "Download chunk $CHUNK_FILE completed."
