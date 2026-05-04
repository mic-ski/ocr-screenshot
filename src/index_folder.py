import time
from pathlib import Path

from PIL import Image
from tqdm import tqdm

from . import config
from .db import init_db, get_processed_paths, insert_file
from .filters import is_no_text
from .ocr_engine import EasyOCREngine


def _collect_files(input_dir: Path) -> list[Path]:
    """Return sorted list of supported image files in input_dir (flat folder, not recursive)."""
    return sorted(
        p for p in input_dir.iterdir()
        if p.is_file() and p.suffix.lower() in config.SUPPORTED_EXTENSIONS
    )


def _image_size(path: Path) -> tuple[int | None, int | None]:
    """Read image dimensions without decoding pixel data."""
    try:
        with Image.open(path) as img:
            return img.size  # (width, height)
    except Exception:
        return None, None


def _base_record(path: Path, size_bytes: int | None, width, height) -> dict:
    """Fields common to every record variant."""
    return {
        "path":       str(path),
        "filename":   path.name,
        "ext":        path.suffix.lower(),
        "size_bytes": size_bytes,
        "width":      width,
        "height":     height,
    }


def index_folder(
    input_dir: Path = config.INPUT_DIR,
    db_path:   Path = config.DB_PATH,
    engine=None,
) -> None:
    """Full pipeline: scan → OCR → filter → save. Safe to interrupt and resume."""

    init_db(db_path)

    print(f"Scanning {input_dir} ...")
    all_files = _collect_files(input_dir)
    print(f"Found {len(all_files)} image files.")

    # One DB query for all processed paths - avoids per-file connections
    processed = get_processed_paths(db_path)
    pending   = [f for f in all_files if str(f) not in processed]
    skipped   = len(all_files) - len(pending)

    if skipped:
        print(f"{skipped} already processed, {len(pending)} remaining.")
    if not pending:
        print("Nothing to do.")
        return

    if engine is None:
        print("Loading OCR engine (first model load takes ~10 s) ...")
        engine = EasyOCREngine()

    counts = {"done": 0, "no_text": 0, "error": 0}

    with tqdm(total=len(pending), unit="img", dynamic_ncols=True) as pbar:
        for file_path in pending:
            pbar.set_description(file_path.name[:45])
            pbar.set_postfix(counts, refresh=False)

            try:
                size_bytes    = file_path.stat().st_size
                width, height = _image_size(file_path)

                t0       = time.perf_counter()
                blocks   = engine.read(str(file_path))
                duration = time.perf_counter() - t0

                base = _base_record(file_path, size_bytes, width, height)

                if is_no_text(blocks):
                    insert_file(db_path, {
                        **base,
                        "status":               "no_text",
                        "engine":               "easyocr",
                        "avg_conf":             None,
                        "text_len":             None,
                        "raw_text":             None,
                        "fragments_count":      len(blocks),
                        "ocr_duration_seconds": duration,
                        "error_msg":            None,
                    })
                    counts["no_text"] += 1

                else:
                    raw_text = "\n".join(b["text"] for b in blocks)
                    avg_conf = sum(b["confidence"] for b in blocks) / len(blocks)
                    insert_file(db_path, {
                        **base,
                        "status":               "done",
                        "engine":               "easyocr",
                        "avg_conf":             avg_conf,
                        "text_len":             len(raw_text),
                        "raw_text":             raw_text,
                        "fragments_count":      len(blocks),
                        "ocr_duration_seconds": duration,
                        "error_msg":            None,
                    })
                    counts["done"] += 1

            except Exception as exc:
                try:
                    size_bytes = file_path.stat().st_size
                except Exception:
                    size_bytes = None
                insert_file(db_path, {
                    **_base_record(file_path, size_bytes, None, None),
                    "status":               "error",
                    "engine":               "easyocr",
                    "avg_conf":             None,
                    "text_len":             None,
                    "raw_text":             None,
                    "fragments_count":      None,
                    "ocr_duration_seconds": None,
                    "error_msg":            str(exc),
                })
                counts["error"] += 1
                # Log to console so errors are visible above the progress bar
                tqdm.write(f"ERROR {file_path.name}: {exc}")

            pbar.update(1)

    print(
        f"\nFinished. done={counts['done']}  no_text={counts['no_text']}  "
        f"errors={counts['error']}  skipped={skipped}  total={len(all_files)}"
    )


if __name__ == "__main__":
    index_folder()
