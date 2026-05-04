"""
Step 2: Folder scan + OCR test on 10 random images.
Run this before building the full pipeline to verify:
- how many files exist and their dimensions
- that GPU/CUDA is working
- OCR quality on real screenshots
- realistic per-image timing and full run estimate
"""
import time
import random
from pathlib import Path
from PIL import Image
import torch
import easyocr

SCREENSHOTS_DIR = Path(r"Z:\screenshots_all")
SAMPLE_OCR_SIZE = 10
SAMPLE_DIMS_SIZE = 50
EXTENSIONS = {".jpg", ".jpeg", ".png"}


def discover():
    print("=" * 60)
    print("STEP 1: Folder scan")
    print("=" * 60)

    if not SCREENSHOTS_DIR.exists():
        print(f"ERROR: Folder {SCREENSHOTS_DIR} does not exist.")
        return None

    files = [
        p for p in SCREENSHOTS_DIR.rglob("*")
        if p.is_file() and p.suffix.lower() in EXTENSIONS
    ]

    if not files:
        print("ERROR: No .jpg/.jpeg/.png files found.")
        return None

    total_bytes = sum(p.stat().st_size for p in files)
    folders = {p.parent for p in files}

    print(f"Files:            {len(files):,}")
    print(f"Total size:       {total_bytes / 1024**3:.2f} GB")
    print(f"Avg file size:    {total_bytes / len(files) / 1024:.0f} KB")
    print(f"Folders with files: {len(folders)}")

    # Sample dimensions
    print(f"\nChecking dimensions of {SAMPLE_DIMS_SIZE} random images...")
    samples = random.sample(files, min(SAMPLE_DIMS_SIZE, len(files)))
    widths, heights = [], []
    for p in samples:
        try:
            with Image.open(p) as img:
                widths.append(img.width)
                heights.append(img.height)
        except Exception as e:
            print(f"  WARNING {p.name}: {e}")

    if widths:
        print(f"Width  px:  min={min(widths)}, avg={sum(widths)//len(widths)}, max={max(widths)}")
        print(f"Height px:  min={min(heights)}, avg={sum(heights)//len(heights)}, max={max(heights)}")
        if max(heights) > 5000:
            print("WARNING: Very tall images detected - chunking may be needed.")

    return files


def test_ocr(files):
    print("\n" + "=" * 60)
    print("STEP 2: OCR test")
    print("=" * 60)

    gpu = torch.cuda.is_available()
    if gpu:
        print(f"GPU: {torch.cuda.get_device_name(0)}")
    else:
        print("WARNING: GPU not available - OCR will run on CPU (much slower).")

    print("\nLoading EasyOCR models (first run downloads ~150 MB)...")
    reader = easyocr.Reader(["pl", "en"], gpu=gpu)
    print("Models loaded.\n")

    samples = random.sample(files, min(SAMPLE_OCR_SIZE, len(files)))
    times = []

    for i, p in enumerate(samples, 1):
        print(f"--- {i}/{len(samples)}: {p.name} ---")
        try:
            with Image.open(p) as img:
                print(f"  Dimensions: {img.width}x{img.height}")
        except Exception as e:
            print(f"  WARNING: Cannot open image ({e}), skipping.")
            continue

        start = time.time()
        results = reader.readtext(str(p))
        elapsed = time.time() - start
        times.append(elapsed)

        text = " ".join(r[1] for r in results)
        preview = text[:250] + ("..." if len(text) > 250 else "")
        print(f"  Time: {elapsed:.2f}s | Fragments: {len(results)}")
        print(f"  Text: {preview if preview else '(none)'}\n")

    if times:
        avg = sum(times) / len(times)
        print("=" * 60)
        print(f"Avg time per image:  {avg:.2f}s")
        print(f"Estimated full run:  {avg * len(files) / 3600:.1f}h for {len(files):,} files")


if __name__ == "__main__":
    files = discover()
    if files:
        test_ocr(files)
