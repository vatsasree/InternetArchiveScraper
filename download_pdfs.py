import os
import requests
from bs4 import BeautifulSoup
import internetarchive as ia
import fitz  # PyMuPDF
from concurrent.futures import ThreadPoolExecutor, as_completed

# Base directory for saving PDFs
BASE_DIR = "/opt/dlami/nvme/sreevatsa.s/scraped_data"

def split_pdf_to_images(local_filename, pages_folder):
    print(f"Splitting {local_filename} into images...")
    try:
        doc = fitz.open(local_filename)
        for i, page in enumerate(doc):
            pix = page.get_pixmap(dpi=150)  # rendering page to an image
            page_filename = os.path.join(pages_folder, f"page_{i+1}.png")
            if not os.path.exists(page_filename):
                pix.save(page_filename)
        print(f"Successfully split into {len(doc)} images for {os.path.basename(local_filename)}.")
    except Exception as e:
        print(f"Failed to split PDF {local_filename}: {e}")

def download_and_split(url, base_dir=BASE_DIR):
    try:
        # Extract filename
        filename = url.split('/')[-1].split('?')[0]
        if not filename.lower().endswith('.pdf'):
            filename += '.pdf'
        
        name_without_ext = os.path.splitext(filename)[0]
        
        # Create parent folder for the PDF
        pdf_folder = os.path.join(base_dir, name_without_ext)
        os.makedirs(pdf_folder, exist_ok=True)
        
        # Paths
        local_filename = os.path.join(pdf_folder, filename)
        pages_folder = os.path.join(pdf_folder, "pages")
        os.makedirs(pages_folder, exist_ok=True)
        
        if os.path.exists(local_filename):
            print(f"Already downloaded: {local_filename}")
        else:
            print(f"Downloading {url} to {local_filename}...")
            # Download
            with requests.get(url, stream=True, timeout=60) as r:
                r.raise_for_status()
                with open(local_filename, 'wb') as f:
                    for chunk in r.iter_content(chunk_size=8192):
                        f.write(chunk)
                        
        # Split PDF into images
        split_pdf_to_images(local_filename, pages_folder)
            
    except Exception as e:
        print(f"Failed to process {url}: {e}")

def process_links_in_parallel(links, max_workers=8):
    print(f"Starting parallel processing for {len(links)} items with {max_workers} workers...")
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(download_and_split, url): url for url in links}
        for future in as_completed(futures):
            url = futures[future]
            try:
                future.result()
            except Exception as e:
                print(f"Unhandled error for {url}: {e}")

def download_vedpuran():
    print("Starting VedPuran download...")
    # Check if a text file with links is present in the same directory
    links_file = os.path.join(os.path.dirname(__file__), "vedpuran.txt")
    if os.path.exists(links_file):
        with open(links_file, "r") as f:
            pdf_links = [line.strip() for line in f if line.strip()]
        print(f"Loaded {len(pdf_links)} links from vedpuran.txt")
    else:
        url = "https://vedpuran.net/2011/10/21/ved_puran/"
        try:
            response = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'})
            soup = BeautifulSoup(response.content, 'html.parser')
            links = soup.find_all('a', href=True)
            pdf_links = list(set([link['href'] for link in links if link['href'].lower().endswith('.pdf')]))
            print(f"Found {len(pdf_links)} PDF links on VedPuran.")
        except Exception as e:
            print(f"VedPuran scraping failed: {e}")
            return
            
    process_links_in_parallel(pdf_links)

def process_archive_item(item_identifier):
    print(f"Processing archive.org item: {item_identifier}")
    try:
        item_dir = os.path.join(BASE_DIR, "archive_pdfs", item_identifier)
        ia.download(item_identifier, formats=['Text PDF', 'Additional Text PDF', 'Image Container PDF'], destdir=os.path.join(BASE_DIR, "archive_pdfs"), ignore_existing=True)
        
        # Split downloaded PDFs into images
        if os.path.exists(item_dir):
            for root, dirs, files in os.walk(item_dir):
                for file in files:
                    if file.lower().endswith('.pdf'):
                        pdf_path = os.path.join(root, file)
                        pdf_name_no_ext = os.path.splitext(file)[0]
                        # Create pages folder specifically for this PDF to avoid clashes
                        pages_folder = os.path.join(root, f"{pdf_name_no_ext}_pages")
                        os.makedirs(pages_folder, exist_ok=True)
                        split_pdf_to_images(pdf_path, pages_folder)
    except Exception as e:
        print(f"Failed to process archive.org item {item_identifier}: {e}")

def download_archive_org():
    print("Starting Archive.org download... WARNING: This can be a massive amount of data.")
    query = 'mediatype:"texts" AND language:(Marathi OR Urdu OR Tamil OR Hindi OR Sanskrit OR Telugu OR Bengali OR Kannada OR Gujarati OR Oriya OR Malayalam OR Punjabi OR Assamese OR Sindhi OR Manipuri OR Kashmiri OR Khasi)'
    search = ia.search_items(query)
    
    identifiers = []
    for item in search:
        identifiers.append(item['identifier'])
        if len(identifiers) >= 10:
            print("Reached 10 items limit for Archive.org. Remove the limit in code if needed.")
            break
            
    print(f"Starting parallel processing for {len(identifiers)} Archive.org items...")
    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = {executor.submit(process_archive_item, ident): ident for ident in identifiers}
        for future in as_completed(futures):
            ident = futures[future]
            try:
                future.result()
            except Exception as e:
                print(f"Unhandled error for Archive item {ident}: {e}")

def download_gitapress():
    print("Starting Gita Press download...")
    url = "https://gitapress.org/ebook/free?srsltid=AfmBOoqSfNjUFWbo63K0_yD1BbcXhcgAjSnkvSo7c9ZYCb5D2-Ty5a47"
    try:
        response = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'})
        soup = BeautifulSoup(response.content, 'html.parser')
        links = soup.find_all('a', href=True)
        pdf_links = list(set([link['href'] for link in links if link['href'].lower().endswith('.pdf')]))
        print(f"Found {len(pdf_links)} direct PDF links on Gitapress main page.")
        
        fixed_links = []
        for pdf_url in pdf_links:
            if not pdf_url.startswith('http'):
                pdf_url = 'https://gitapress.org' + pdf_url
            fixed_links.append(pdf_url)
            
        process_links_in_parallel(fixed_links)
    except Exception as e:
        print(f"Gitapress scraping failed: {e}")

if __name__ == "__main__":
    # download_vedpuran()
    download_archive_org()
    # download_gitapress()
