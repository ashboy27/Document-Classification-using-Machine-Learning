import os
import json
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

OCR_URL = "http://139.59.28.55:8000/ocr"
FOLDER = "test_document"

def collect_files(folder):
    file_paths = []
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if os.path.isfile(path) and name.lower().endswith("image.png"):
            file_paths.append(path)
    return file_paths

def send_request(path):
    name = os.path.basename(path)

    with open(path, "rb") as handle:
        files = [("files", (name, handle, "application/octet-stream"))]
        data = [("file_ids", name)]

        resp = requests.post(OCR_URL, files=files, data=data, timeout=120)
        resp.raise_for_status()

        return name, resp.json()

def main():
    file_paths = collect_files(FOLDER)
    if not file_paths:
        print("No files found.")
        return

    max_workers = 3  # IMPORTANT for your VPS (do NOT increase blindly)

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [executor.submit(send_request, path) for path in file_paths]

        for future in as_completed(futures):
            try:
                name, result = future.result()
                print(f"\n--- {name} ---")
                print(json.dumps(result, indent=2, ensure_ascii=False))
            except Exception as e:
                print("FAILED:", str(e))

if __name__ == "__main__":
    main()