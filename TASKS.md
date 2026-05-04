# Step 3 - Tasks

## Setup
- [x] Create data/ directory
- [x] Create src/ directory

## src/config.py
- [x] Define PROJECT_ROOT, INPUT_DIR, DB_PATH using pathlib
- [x] Define OCR_LANGUAGES, OCR_GPU
- [x] Define no-text filter thresholds (MIN_TEXT_LENGTH, MIN_LETTER_TOKENS, MIN_AVG_CONFIDENCE)
- [x] Define SUPPORTED_EXTENSIONS

## src/db.py
- [x] init_db() - create files table, FTS5 virtual table, indexes, triggers
- [x] is_processed() - check if path already in DB (enables resumability)
- [x] insert_file() - insert or update a file record
- [x] search() - FTS5 full-text search with snippet and rank

## src/filters.py
- [x] is_no_text() - heuristic check: empty, too short, too few letter tokens, low confidence

## src/ocr_engine.py
- [x] OCREngine base class with read() interface
- [x] EasyOCREngine implementation wrapping easyocr.Reader
- [x] __init__.py to make src/ a package

## Verification
- [x] Quick smoke test: import all modules, init DB, FTS search, all is_no_text cases
      ✓ All assertions passed

## src/db.py - addendum
- [x] get_processed_paths() - load all terminal-status paths into a set at startup
      ✓ Needed by index_folder to avoid 28k individual DB connections

## src/index_folder.py
- [x] _collect_files() - scan flat directory, filter by SUPPORTED_EXTENSIONS
      ✓ Uses iterdir() + suffix.lower() - handles mixed case (b.PNG etc.)
- [x] index_folder() - main pipeline with tqdm, checkpointing, per-file error handling
      ✓ get_processed_paths() at startup avoids 28k per-file DB connections
      ✓ tqdm.write() for errors so they print above the progress bar
- [x] if __name__ == "__main__" entry point

## run_indexer.py (project root)
- [x] Convenience launcher: `python run_indexer.py`
