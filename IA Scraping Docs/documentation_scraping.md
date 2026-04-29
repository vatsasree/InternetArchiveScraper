# Distributed Archive Scraping Pipeline: Technical Documentation

This document provides a comprehensive technical overview and operational guide for the distributed pipeline designed to scrape, download, and process 1.6 million documents from the Internet Archive (IA) across a 32-node compute cluster.

---

## 1. System Architecture

The system follows a **Master-Worker Architecture** with a centralized state:

- **Master Node (Host)**: Orchestrates job distribution, hosts the centralized Redis database, and serves the monitoring dashboard.
- **Worker Nodes (32 Nodes)**: Perform the heavy lifting—network-bound downloads and CPU-bound PDF-to-image splitting.
- **Centralized State**: A Redis instance ensures that no two nodes work on the same ID and that progress is preserved even if the cluster restarts.

### Architecture Diagram

```mermaid
graph TD
    subgraph MasterNode ["Master Node"]
        direction TB
        Orchestrator[distribute_jobs.sh]
        Redis[(Redis State DB)]
        Dashboard[Web Dashboard - Flask]
        Tunnel[Cloudflare Tunnel]
        
        Orchestrator --> Redis
        Dashboard <--> Redis
        Tunnel <--> Dashboard
    end

    subgraph WorkerNode ["Worker Nodes (x32)"]
        direction TB
        Download[download_single_item.py]
        Splitter[node_split_worker.py]
        Storage[(Local NVMe Storage)]
        
        Download --> Storage
        Splitter --> Storage
    end

    %% Communication Flows
    Orchestrator -- "SCP / SSH" --> WorkerNode
    Download <--> Redis
    Splitter <--> Redis
    
    %% External Data
    Download -- "HTTPS GET" --> IA[Internet Archive]
    
    %% Styling
    style MasterNode fill:#f0f7ff,stroke:#0056b3,stroke-width:2px
    style WorkerNode fill:#f9f9f9,stroke:#333,stroke-width:2px
    style Redis fill:#ffe5e5,stroke:#c00,stroke-width:2px
    style IA fill:#fff,stroke:#333,stroke-dasharray: 5 5
```

---

---

## 2. Technology Stack

### Core Infrastructure
- **Compute**: 32 High-performance vision nodes.
- **Storage**: NVMe local drives on each node for high-speed I/O during PDF splitting.
- **Database**: **Redis (Dockerized)** - Used for atomic counters and distributed sets.
- **Process Management**: **Tmux** - Ensures scripts run in the background and survive SSH disconnections.
- **Communication**: SSH and SCP for remote command execution and file distribution.

### Software Stack
- **Python 3.13**: Primary logic for splitting and downloading.
- **Bash**: Orchestration and worker lifecycle management.
- **Key Libraries**:
  - `PyMuPDF (fitz)`: High-performance PDF-to-Image conversion.
  - `Requests + Urllib3`: Robust downloading with exponential backoff.
  - `Redis-py`: Interface between Python workers and the state database.
  - `Flask`: Powers the real-time web dashboard.
  - `Cloudflared`: Securely tunnels the local dashboard to a public URL.

---

## 3. The Scraping Pipeline

### Phase 1: Identifier Collection
Instead of slow API calls, we use the `ia` CLI tool to bulk-export all target identifiers into a single text file (`all_archive_ids.txt`).

Command: ```ia search 'mediatype:"texts" AND language:(Marathi OR Urdu OR Tamil OR Hindi OR Sanskrit OR Telugu OR Bengali OR Kannada OR Gujarati OR Oriya OR Malayalam OR Punjabi OR Assamese OR Sindhi OR Manipuri OR Kashmiri OR Khasi)' --itemlist > all_archive_ids.txt```

### Phase 2: Orchestration (`distribute_jobs.sh`)
The master script performs the following steps:
1.  **State Initialization**: Starts/Verifies the Redis container.
2.  **Dynamic Sharding**: Counts the available nodes in `nodes.txt` and splits the 1.6M IDs into equal chunks (e.g., 31 or 32 shards).
3.  **Deployment**: `scp`s the worker scripts and the specific ID shard to each worker node.
4.  **Execution**: Launches two parallel `tmux` sessions on every node: one for downloading and one for splitting.

### Phase 3: Robust Downloading (`download_single_item.py`)
This script handles the network-bound phase:
- **Dynamic Scraping**: It bypasses the fragile IA Metadata API. It fetches the HTML directory listing of an item, regex-parses the exact `.pdf` filename, and constructs a direct download link.
- **Fault Tolerance**: Implements a `requests` Session with **Exponential Backoff**. It automatically retries on 429 (Rate Limit) or 50X (Server Error) status codes.
- **Idempotency**: It checks if the file exists on the NVMe drive before starting. If found, it skips the download but still updates Redis to acknowledge completion.

### Phase 4: Image Splitting (`node_split_worker.py`)
This script handles the CPU-intensive phase:
- **Concurrency**: Uses `ProcessPoolExecutor` to utilize all CPU cores on the node.
- **State Check**: Before splitting a PDF, it checks the Redis Set `split_completed_ids`. If the ID is present, it skips the work.
- **Output Structure**:
  - PDF: `/opt/dlami/nvme/sreevatsa.s/scraped_data/archive_pdfs/<id>.pdf`
  - Images: `/opt/dlami/nvme/sreevatsa.s/scraped_data/archive_pdfs/<id>/pages/page_N.png`

---

## 4. Monitoring and Management

### Real-time Dashboard
- **Terminal Monitor**: `python monitor.py` provides a live-updating CLI dashboard.
- **Web Dashboard**: `start_dashboard.sh` launches a Flask app and a Cloudflare Tunnel. This provides a public, mobile-friendly URL with a "Glassmorphism" UI to track progress from anywhere.

### Web Dashboard Preview

![Web Dashboard](docs/images/dashboard.png)

### Cluster Control
- **Resume Capability**: Because workers check Redis and local storage before acting, you can stop and start the cluster at any time. Work is never duplicated.
- **Graceful Stop**: `stop_jobs.sh` loops through all nodes and kills the active tmux sessions, pausing the entire cluster safely.

---

## 5. Operational Guide (Step-by-Step)

### Initial Setup
1.  Ensure `nodes.txt` contains the IP addresses of your 32 nodes.
2.  Generate your list of IDs:
    ```bash
    ia search 'mediatype:"texts" AND ...' --itemlist > all_archive_ids.txt
    ```

### Starting the Cluster
```bash
./distribute_jobs.sh
```

### Viewing the Stats
To see the live web dashboard:
```bash
./start_dashboard.sh
```
*(Copy the `trycloudflare.com` link into your browser).*

### Pausing the Cluster
```bash
./stop_jobs.sh
```

### Skipping Nodes
If a node is full or failing, simply remove its line from `nodes.txt` and restart `./distribute_jobs.sh`. The shards will automatically resize to fit the remaining nodes.
