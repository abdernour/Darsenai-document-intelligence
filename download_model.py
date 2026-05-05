import os
import shutil
from huggingface_hub import snapshot_download
from pathlib import Path

# Wipe the broken cache first
cache_dir = Path.home() / ".cache" / "huggingface" / "hub" / "models--zai-org--GLM-OCR"
if cache_dir.exists():
    print("Clearing broken cache directory...")
    try:
        shutil.rmtree(cache_dir, ignore_errors=True)
    except Exception as e:
        print(f"Failed to clear cache: {e}")

print("Starting clean download of GLM-OCR model...")
try:
    path = snapshot_download(
        repo_id="zai-org/GLM-OCR",
        resume_download=False,
        local_files_only=False
    )
    print(f"Successfully downloaded to: {path}")
except Exception as e:
    print(f"Download failed: {e}")
