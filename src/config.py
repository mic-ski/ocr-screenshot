from pathlib import Path

# Paths
PROJECT_ROOT = Path(r"C:\VSCODE\ocr-screenshot")
INPUT_DIR    = Path(r"Z:\screenshots_all")
DB_PATH      = PROJECT_ROOT / "data" / "ocr_index.db"

# OCR
OCR_LANGUAGES = ["pl", "en"]
OCR_GPU       = True

# No-text filter thresholds
MIN_TEXT_LENGTH    = 15    # minimum total character count
MIN_LETTER_TOKENS  = 2     # minimum tokens containing at least one letter
MIN_AVG_CONFIDENCE = 0.35  # minimum average OCR confidence (0.0-1.0)

# Processing
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png"}
