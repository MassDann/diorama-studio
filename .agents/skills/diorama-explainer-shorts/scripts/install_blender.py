import os, sys, requests, zipfile

DEST_DIR = r"C:\Code\remo\.blender"
ZIP_URL = "https://download.blender.org/release/Blender4.2/blender-4.2.4-windows-x64.zip"
ZIP_FILE = r"C:\Code\remo\.blender\blender.zip"

os.makedirs(DEST_DIR, exist_ok=True)

if not os.path.exists(os.path.join(DEST_DIR, "blender.exe")):
    # Check if inside subfolder
    for root, dirs, files in os.walk(DEST_DIR):
        if "blender.exe" in files:
            print(f"Blender already found at: {os.path.join(root, 'blender.exe')}")
            sys.exit(0)

    print(f"Downloading Blender 4.2 LTS from {ZIP_URL}...")
    r = requests.get(ZIP_URL, stream=True, timeout=30)
    total = int(r.headers.get("content-length", 0))
    dl = 0
    with open(ZIP_FILE, "wb") as f:
        for chunk in r.iter_content(chunk_size=1024*1024):
            if chunk:
                f.write(chunk)
                dl += len(chunk)
                if total > 0 and dl % (10 * 1024 * 1024) < 1024 * 1024:
                    print(f"Downloaded {dl / (1024*1024):.1f} MB / {total / (1024*1024):.1f} MB ({dl*100/total:.1f}%)")

    print("Extracting Blender...")
    with zipfile.ZipFile(ZIP_FILE, "r") as z:
        z.extractall(DEST_DIR)
    
    if os.path.exists(ZIP_FILE):
        os.remove(ZIP_FILE)
    print("Blender extraction completed!")
else:
    print("Blender already installed!")
