import os
import time
import glob
import fitz  # PyMuPDF
import redis
import shutil
from concurrent.futures import ProcessPoolExecutor, as_completed

BASE_DIR = "/opt/dlami/nvme/sreevatsa.s/scraped_data/archive_pdfs"
REDIS_HOST = os.environ.get("REDIS_HOST", "localhost")
REDIS_PORT = int(os.environ.get("REDIS_PORT", 6379))

def get_redis_client():
    try:
        return redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0, decode_responses=True)
    except Exception as e:
        print(f"Warning: Could not connect to Redis at {REDIS_HOST}:{REDIS_PORT}: {e}")
        return None

def process_pdf(pdf_path):
    """
    Splits the PDF into images, moves the PDF to the root of archive_pdfs as <identifier>.pdf,
    and saves images to <identifier>/pages/page_N.png
    """
    # Expected pdf_path from `ia download`: BASE_DIR/<identifier>/<filename>.pdf
    # Or it could already be moved. Let's handle it carefully.
    
    dirname = os.path.dirname(pdf_path)
    identifier = os.path.basename(dirname)
    
    # If the PDF is already in the root BASE_DIR, skip or handle differently
    if dirname == BASE_DIR:
        identifier = os.path.splitext(os.path.basename(pdf_path))[0]
        final_pdf_path = pdf_path
        pages_folder = os.path.join(BASE_DIR, identifier, "pages")
    else:
        # Move the PDF to the requested structure: BASE_DIR/<identifier>.pdf
        final_pdf_path = os.path.join(BASE_DIR, f"{identifier}.pdf")
        
        # Don't overwrite if for some reason it exists, though it shouldn't
        if not os.path.exists(final_pdf_path):
            shutil.move(pdf_path, final_pdf_path)
        else:
            final_pdf_path = pdf_path # Just process from current location if conflict
            
        pages_folder = os.path.join(BASE_DIR, identifier, "pages")

    os.makedirs(pages_folder, exist_ok=True)
    
    r = get_redis_client()
    if r and r.sismember("split_completed_ids", identifier):
        print(f"[{identifier}] Already processed according to Redis. Skipping.")
        return identifier, 0
        
    print(f"[{identifier}] Splitting {final_pdf_path} into images...")
    num_pages = 0
    try:
        doc = fitz.open(final_pdf_path)
        num_pages = len(doc)
        for i, page in enumerate(doc):
            pix = page.get_pixmap(dpi=150)
            page_filename = os.path.join(pages_folder, f"page_{i+1}.png")
            if not os.path.exists(page_filename):
                pix.save(page_filename)
                
        print(f"[{identifier}] Successfully split into {num_pages} images.")
        
        # Update Redis
        if r:
            r.sadd("split_completed_ids", identifier)
            r.incr("total_pdfs_split")
            r.incrby("total_images_generated", num_pages)
            
    except Exception as e:
        print(f"[{identifier}] Failed to split PDF: {e}")
        
    return identifier, num_pages

def main():
    print(f"Starting PDF Split Worker. Monitoring: {BASE_DIR}")
    print(f"Connecting to Redis at {REDIS_HOST}:{REDIS_PORT}")
    
    os.makedirs(BASE_DIR, exist_ok=True)
    
    # Use ProcessPoolExecutor for CPU-bound rendering
    max_workers = os.cpu_count() or 8
    print(f"Using {max_workers} CPU cores for splitting.")
    
    while True:
        # Find all PDFs. ia download puts them in subdirectories: BASE_DIR/*/*.pdf
        pdf_files = glob.glob(os.path.join(BASE_DIR, "*", "*.pdf"))
        
        # Also check root just in case: BASE_DIR/*.pdf
        root_pdfs = glob.glob(os.path.join(BASE_DIR, "*.pdf"))
        
        all_pdfs = pdf_files + root_pdfs
        
        # Filter out PDFs we've already processed via Redis
        r = get_redis_client()
        pending_pdfs = []
        for pdf in all_pdfs:
            # Determine identifier
            dirname = os.path.dirname(pdf)
            if dirname == BASE_DIR:
                identifier = os.path.splitext(os.path.basename(pdf))[0]
            else:
                identifier = os.path.basename(dirname)
                
            if not r or not r.sismember("split_completed_ids", identifier):
                pending_pdfs.append(pdf)
                
        if not pending_pdfs:
            time.sleep(10)
            continue
            
        print(f"Found {len(pending_pdfs)} new PDFs to process.")
        
        with ProcessPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(process_pdf, pdf): pdf for pdf in pending_pdfs}
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as e:
                    print(f"Unhandled exception in worker: {e}")
                    
        time.sleep(5)

if __name__ == "__main__":
    main()
