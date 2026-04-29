import os
import time
import sys

try:
    import redis
except ImportError:
    print("Please install redis: pip install redis")
    sys.exit(1)

REDIS_HOST = os.environ.get("REDIS_HOST", "localhost")
REDIS_PORT = int(os.environ.get("REDIS_PORT", 6379))

def main():
    try:
        r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0, decode_responses=True)
        r.ping()
    except Exception as e:
        print(f"Failed to connect to Redis at {REDIS_HOST}:{REDIS_PORT}: {e}")
        print("Ensure the redis container is running.")
        sys.exit(1)

    print(f"Connected to Redis at {REDIS_HOST}:{REDIS_PORT}")
    print("Monitoring progress (press Ctrl+C to exit)...\n")

    try:
        while True:
            total_downloaded = r.get("total_pdfs_downloaded") or 0
            download_scard = r.scard("download_completed_ids") or 0
            
            total_split = r.get("total_pdfs_split") or 0
            split_scard = r.scard("split_completed_ids") or 0
            
            total_images = r.get("total_images_generated") or 0
            
            # Clear screen
            os.system('cls' if os.name == 'nt' else 'clear')
            
            print("========================================")
            print("    IA PDF SCRAPING DASHBOARD")
            print("========================================")
            print(f"Total PDFs Downloaded         : {total_downloaded} (Unique: {download_scard})")
            print(f"Total PDFs Split Successfully : {total_split} (Unique: {split_scard})")
            print(f"Total Images Generated        : {total_images}")
            print("========================================")
            
            time.sleep(2)
    except KeyboardInterrupt:
        print("\nExiting monitor.")

if __name__ == "__main__":
    main()
