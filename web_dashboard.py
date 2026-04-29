import os
from flask import Flask, jsonify, render_template
import redis

app = Flask(__name__)

REDIS_HOST = os.environ.get("REDIS_HOST", "localhost")
REDIS_PORT = int(os.environ.get("REDIS_PORT", 6379))

def get_redis_client():
    try:
        return redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0, decode_responses=True)
    except Exception as e:
        print(f"Redis connection error: {e}")
        return None

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/stats')
def stats():
    r = get_redis_client()
    if not r:
        return jsonify({
            "error": "Could not connect to Redis",
            "total_downloaded": 0,
            "unique_downloaded": 0,
            "total_split": 0,
            "unique_split": 0,
            "total_images": 0
        }), 500

    try:
        total_downloaded = int(r.get("total_pdfs_downloaded") or 0)
        download_scard = int(r.scard("download_completed_ids") or 0)
        total_split = int(r.get("total_pdfs_split") or 0)
        split_scard = int(r.scard("split_completed_ids") or 0)
        total_images = int(r.get("total_images_generated") or 0)
        
        return jsonify({
            "total_downloaded": total_downloaded,
            "unique_downloaded": download_scard,
            "total_split": total_split,
            "unique_split": split_scard,
            "total_images": total_images
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
