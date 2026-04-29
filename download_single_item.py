import sys
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import os
import re

try:
    import redis
except ImportError:
    redis = None

if len(sys.argv) < 3:
    print("Usage: python download_single_item.py <identifier> <dest_dir>")
    sys.exit(1)

REDIS_HOST = os.environ.get("REDIS_HOST", "localhost")
REDIS_PORT = int(os.environ.get("REDIS_PORT", 6379))

def get_redis_client():
    if not redis:
        return None
    try:
        return redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0, decode_responses=True)
    except Exception:
        return None

identifier = sys.argv[1]
base_dir = sys.argv[2]
dest = os.path.join(base_dir, f"{identifier}.pdf")

r = get_redis_client()

def mark_success():
    if r:
        if not r.sismember("download_completed_ids", identifier):
            r.sadd("download_completed_ids", identifier)
            r.incr("total_pdfs_downloaded")

if os.path.exists(dest):
    mark_success()
    sys.exit(0)

# Configure a robust session with automatic retries and backoff
session = requests.Session()
retries = Retry(
    total=10,
    backoff_factor=1.5,
    status_forcelist=[429, 500, 502, 503, 504],
    allowed_methods=["GET"]
)
adapter = HTTPAdapter(max_retries=retries)
session.mount("http://", adapter)
session.mount("https://", adapter)
session.headers.update({
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.5',
    'Connection': 'keep-alive'
})

# The directory listing page for the item
url = f"https://archive.org/download/{identifier}/"

try:
    response = session.get(url, timeout=30)
    response.raise_for_status()
    
    # Simple regex to find the first .pdf link in the directory listing
    # href="something.pdf"
    matches = re.findall(r'href="([^"]+\.pdf)"', response.text, re.IGNORECASE)
    
    if not matches:
        print(f"Failed: {identifier}. No PDF file found in directory listing.")
        sys.exit(1)
        
    # We take the first PDF found
    pdf_name = matches[0]
    
    # Construct the direct download URL
    pdf_url = f"https://archive.org/download/{identifier}/{pdf_name}"
    print(f"Downloading {identifier} -> {pdf_name}...")
    
    # Stream the download
    r_download = session.get(pdf_url, stream=True, timeout=60)
    r_download.raise_for_status()
    
    with open(dest, 'wb') as f:
        for chunk in r_download.iter_content(chunk_size=8192):
            if chunk:
                f.write(chunk)
                
    mark_success()
    print(f"Success: {identifier}")
except Exception as e:
    print(f"Failed: {identifier}. Error: {e}")
    # Clean up partial files
    if os.path.exists(dest):
        os.remove(dest)
    sys.exit(1)
