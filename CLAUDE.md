# OCR Screenshots - Project Context

> File for Claude Code. Contains full project context, decisions made, implementation plan, and conventions. **Read this file first** before doing any work on the project.

---

## Project Goal

Local searchable database for text from **20-30 thousand website screenshots** (PNG/JPG). OCR done locally (privacy + zero cost), full-text search by words and phrases. Document languages: **Polish + English**. Search output: list of files containing the query + context snippets.

**This is NOT:** a project for extracting structured data (invoices, dates, amounts). Just simple keyword/phrase search over text.

---

## User Profile

- Beginner programmer, but comfortable with VS Code and the terminal
- Works with Claude as an assistant (chat + Claude Code)
- Native Polish speaker, but **prefers English for all project work, code, and Claude Code communication**
- Wants concrete instructions and explanation of decisions ("why A, not B")
- Windows 11

---

## Hardware and OS

- **GPU:** NVIDIA RTX 3080, **10 GB VRAM** (driver 591.86, CUDA 12.x)
- **OS:** Windows 11
- **Python:** 3.11.9 in venv (system also has 3.13, but **we do NOT use it** - PyTorch/EasyOCR have documented bugs there like `ModuleNotFoundError: No module named 'torch.backends'`)

---

## Tech Stack

| Component | Choice | Why |
|-----------|--------|-----|
| OCR | **EasyOCR** | Simple Windows install, good Polish support, GPU out-of-the-box, sufficient for clean screenshots |
| Database | **SQLite + FTS5** | Zero server config, single file, built into Python, BM25 ranking, snippet/highlight built-in |
| FTS5 tokenizer | `unicode61 remove_diacritics 2` | Normalizes Polish characters (ą→a, ł→l) - searching "lazienka" finds "łazienkę" |
| Language | **Python 3.11** | Most stable for ML libraries in 2026 |
| Environment | **venv** (built-in) | Simple, no external tooling |
| Progress bar | `tqdm` | Standard |
| Images | `Pillow (PIL)` | Standard, used by EasyOCR anyway |

### Rejected options (don't revisit without good reason)

- **PaddleOCR** - theoretically better benchmarks, but PaddlePaddle setup on Windows is painful. **Plan B** if EasyOCR gives weak results.
- **Tesseract** - weaker than deep learning OCR in 2026, worse Polish handling. Acceptable as a comparison/fallback.
- **VLMs (Qwen2.5-VL, Moondream)** - 5-30× slower than OCR, project doesn't need image understanding, just text.
- **Mistral OCR API ($30 for 30k pages)** - excellent quality and low cost, but everything sent to cloud (privacy) + API key handling. **Plan C** if local OCR can't keep up.
- **PostgreSQL / Meilisearch / Typesense** - overkill for 30k documents, require a separate server.
- **Python 3.13** - known issues with PyTorch + EasyOCR on Windows 11.

---

## Project Setup

### Locations

- **Project:** `C:\VSCODE\ocr-screenshot`
- **venv:** `C:\VSCODE\ocr-screenshot\.venv` (Python 3.11.9)
- **Input data:** `Z:\screenshots_all` (single flat folder, **28,225 files**, 67.46 GB)
- **File stats:** avg 2,506 KB/file · width 750-1334px (avg 1045) · height 750-2532px (avg 2041)
- **No chunking needed:** max height 2532px, well within EasyOCR limits
- **Database:** `C:\VSCODE\ocr-screenshot\data\ocr_index.db`

### Project Structure

```
ocr-screenshot/
├── data/
│   └── ocr_index.db
├── src/
│   ├── config.py           # central config: paths, thresholds, OCR language list
│   ├── db.py               # init_db, is_processed, insert_file, search
│   ├── ocr_engine.py       # OCREngine base class + EasyOCREngine implementation
│   ├── filters.py          # no_text heuristics
│   ├── index_folder.py     # main pipeline: scan → OCR → filter → save
│   └── search.py           # CLI search tool
├── 01_discover_and_test.py # one-off script: folder scan + OCR test on 10 images
├── requirements.txt
└── CLAUDE.md
```

### Installed packages

```
torch              # CUDA 12.4 build
torchvision        # CUDA 12.4 build
easyocr
pillow
tqdm
```

PyTorch install command:
```powershell
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124
pip install easyocr pillow tqdm
```

### venv activation (Windows PowerShell)

In VS Code terminal it activates automatically after selecting the interpreter. Manual:
```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell throws an execution policy error: `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` (one-time).

---

## Implementation Plan

- [x] **Step 1:** Environment setup (Python 3.11, venv, packages, CUDA verification)
- [x] **Step 2:** `01_discover_and_test.py` - folder scan + OCR test on 10 images
- [ ] **Step 3:** `src/config.py` + `src/db.py` + `src/filters.py` + `src/ocr_engine.py` ← **CURRENT STEP**
- [ ] **Step 4:** `src/index_folder.py` - full pipeline with checkpointing and tqdm
- [ ] **Step 5:** Full run - one evening, expected ~5h for 28,225 files on RTX 3080
- [ ] **Step 6:** `src/search.py` - CLI search tool

---

## Database Schema

```sql
-- Main table - one record per file
CREATE TABLE files (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    path            TEXT UNIQUE NOT NULL,   -- full path, unique key
    filename        TEXT NOT NULL,
    ext             TEXT,
    size_bytes      INTEGER,
    width           INTEGER,
    height          INTEGER,
    status          TEXT NOT NULL DEFAULT 'pending',
                    -- pending | done | no_text | error
    engine          TEXT,                   -- 'easyocr' | 'tesseract' | etc.
    avg_conf        REAL,                   -- average OCR confidence (0.0-1.0)
    text_len        INTEGER,                -- character count of extracted text
    raw_text        TEXT,                   -- full extracted text (NULL for no_text)
    fragments_count INTEGER,                -- number of bounding boxes detected
    ocr_duration_seconds REAL,
    error_msg       TEXT,                   -- populated only when status='error'
    processed_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_files_path   ON files(path);
CREATE INDEX idx_files_status ON files(status);

-- FTS5 with external content - text stored in `files`, FTS5 only holds the index
-- NOTE: we do NOT duplicate text into FTS5 (unlike some tutorials suggest)
CREATE VIRTUAL TABLE files_fts USING fts5(
    raw_text,
    content='files',
    content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);

-- Sync triggers - keep files_fts in sync with files table
CREATE TRIGGER files_ai AFTER INSERT ON files
    WHEN new.status = 'done' BEGIN
        INSERT INTO files_fts(rowid, raw_text) VALUES (new.id, new.raw_text);
    END;

CREATE TRIGGER files_ad AFTER DELETE ON files BEGIN
    INSERT INTO files_fts(files_fts, rowid, raw_text)
        VALUES ('delete', old.id, old.raw_text);
END;

CREATE TRIGGER files_au AFTER UPDATE ON files
    WHEN new.status = 'done' BEGIN
        INSERT INTO files_fts(files_fts, rowid, raw_text)
            VALUES ('delete', old.id, old.raw_text);
        INSERT INTO files_fts(rowid, raw_text) VALUES (new.id, new.raw_text);
    END;
```

---

## OCREngine Abstraction

OCR backend must be a swappable module. Do NOT hardcode EasyOCR calls in the pipeline directly.

```python
# src/ocr_engine.py

class OCREngine:
    """Base class for OCR backends. Swap EasyOCR for Tesseract or PaddleOCR
    by implementing this interface - no changes needed in index_folder.py."""

    def read(self, image_path: str) -> list[dict]:
        """
        Returns list of detected text blocks:
        [{"text": str, "confidence": float, "bbox": list}, ...]
        Empty list if nothing detected.
        """
        raise NotImplementedError


class EasyOCREngine(OCREngine):
    def __init__(self, languages=None, gpu=True):
        import easyocr
        self.reader = easyocr.Reader(
            languages or ["pl", "en"],
            gpu=gpu
        )

    def read(self, image_path: str) -> list[dict]:
        results = self.reader.readtext(image_path)
        return [
            {"text": text, "confidence": conf, "bbox": bbox}
            for bbox, text, conf in results
        ]
```

Future engines to add when needed: `TesseractEngine`, `PaddleOCREngine`.

---

## No-text Heuristics

Images that contain no useful text (icons, charts, decorative images) should be flagged as `no_text` and NOT indexed in FTS5. This avoids bloating the DB and wasting search time.

**Mark as `no_text` if ANY of the following:**

```python
# src/filters.py

import re

def is_no_text(blocks: list[dict]) -> bool:
    """Returns True if OCR output contains no useful text."""

    # 1. Nothing detected at all
    if not blocks:
        return True

    full_text = " ".join(b["text"] for b in blocks)

    # 2. Too short to be meaningful
    if len(full_text.strip()) < 15:
        return True

    # 3. Fewer than 2 tokens containing letters
    letter_tokens = [t for t in full_text.split() if re.search(r'[a-zA-ZąćęłńóśźżĄĆĘŁŃÓŚŹŻ]', t)]
    if len(letter_tokens) < 2:
        return True

    # 4. Average confidence too low
    avg_conf = sum(b["confidence"] for b in blocks) / len(blocks)
    if avg_conf < 0.35:
        return True

    return False
```

**Examples of `no_text` results:**
- `KR7A23`, `12345`, `AB-123-CD`, `OK`, `12 44 55`

**Examples that pass:**
- `forum historyczne`, `bitcoin wallet recovery`, `jak skonfigurowac nginx`

Thresholds (15 chars, 2 letter tokens, 0.35 confidence) can be tuned after reviewing the test run output.

---

## config.py - Central Configuration

All hardcoded values go in `src/config.py`. Never scatter magic numbers across files.

```python
# src/config.py
from pathlib import Path

# Paths
PROJECT_ROOT    = Path(r"C:\VSCODE\ocr-screenshot")
INPUT_DIR       = Path(r"Z:\screenshots_all")
DB_PATH         = PROJECT_ROOT / "data" / "ocr_index.db"

# OCR
OCR_LANGUAGES   = ["pl", "en"]   # add "de" etc. only if needed after testing
OCR_GPU         = True

# No-text filter thresholds
MIN_TEXT_LENGTH      = 15       # minimum character count
MIN_LETTER_TOKENS    = 2        # minimum tokens containing letters
MIN_AVG_CONFIDENCE   = 0.35     # minimum average OCR confidence

# Processing
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png"}
```

---

## Code Conventions

- **Language:** all code, comments, variable names, docstrings, log messages **in English**
- **Windows paths:** use `pathlib.Path` with raw strings: `Path(r"Z:\screenshots_all")`
- **File filter:** extensions from `config.SUPPORTED_EXTENSIONS` (lowercase compare)
- **Encoding:** everything UTF-8, SQLite default is UTF-8 too
- **Logging:** `print()` for now, switch to proper logging when needed
- **Error handling:** each file in its own `try/except` - one broken image must not kill the batch. Set `status='error'`, log `error_msg`, continue.
- **Resumability:** **always** check `is_processed(path)` before processing. Full run must be interruptible and resumable.
- **Comments:** short and concrete, only where the *why* is non-obvious
- **Naming:** snake_case for functions/variables (PEP 8)
- **No magic numbers:** all thresholds live in `config.py`

---

## Search CLI - Planned Interface

```bash
python src/search.py "search phrase"         # AND by default
python src/search.py "tofu" --limit 20
python src/search.py "react hook*"           # prefix match
python src/search.py "trip OR vacation"      # OR operator
```

Output format (per result):
```
[1] rank=-2.31  Z:\screenshots_all\foo\bar.png  (1920x4500)
    ...context before <mark>phrase</mark> context after...
```

Use `snippet()` and `highlight()` from FTS5.

---

## Known Limitations and Pitfalls

- **Very tall screenshots (>5000 px height):** EasyOCR may run into memory issues or quality drop. If present in data - chunk into 2000-3000 px stripes with ~100 px overlap so text on boundaries isn't lost.
- **VRAM 10 GB:** plenty for EasyOCR (~2 GB). Don't instantiate multiple `EasyOCREngine` objects.
- **First inference is slower** (CUDA warm-up) - normal, not a bug.
- **FTS5 has no Polish stemmer:** "biegać" won't find "biega". Acceptable for this project. If ever needed - add `pystempel` preprocessing and a stemmed column.
- **Full run time:** ~0.63s/image on RTX 3080 (measured) → **~5h for 28,225 files**. **Always checkpoint.**
- **Z:\ is likely an external drive** - check it doesn't sleep mid-run (Windows power settings → disable drive sleep).
- **Landscape screenshots (1334x750 etc.)** often return 0 fragments - correctly caught by `no_text` filter.
- **Chunking NOT needed** - max observed height 2532px, EasyOCR handles this fine.

---

## What the User Wants in Responses

- Concrete steps, not generic advice
- Explanation of **why** decisions are made (alternatives, tradeoffs)
- Code blocks ready to paste, verified for Windows
- Brief comments in code (in English)
- After completing a task: short summary + "what next?" question
- No emoji spam, no corporate filler

---

## Working Method

At the start of every session, before writing any code:

1. Read `CLAUDE.md` for full project context
2. Create (or update) `TASKS.md` in the project root with a detailed checklist for the current step
3. For each task write a brief note on what it does and why
4. Check off items as you complete them, add a short comment when done
5. Keep `TASKS.md` updated throughout the session

`TASKS.md` is a living work log - it changes every session. `CLAUDE.md` is permanent project context - only update it when decisions or facts change.

Example `TASKS.md` structure:
```markdown
# Step 3 - Tasks

## src/config.py
- [x] Define PROJECT_ROOT, INPUT_DIR, DB_PATH
      ✓ Used pathlib.Path, all paths in one place
- [x] Define OCR_LANGUAGES, OCR_GPU
      ✓ ['pl', 'en'] confirmed sufficient from test run
- [ ] Define no-text filter thresholds

## src/db.py
- [ ] init_db() - create tables and triggers
...
```

---

## Communication

- **Language:** **English** - all responses, code, comments, commit messages
- **Tone:** concrete, friendly, no over-simplification - user knows VS Code and terminal
- Always explain non-obvious things (new libraries, less common concepts)
- If you spot a pitfall or a better alternative - say it, don't stay silent

---

## Next Step To Do

**Step 3 (current): Implement the four `src/` modules in order**

Each module depends on the previous one - build in this sequence:

1. `src/config.py` - all paths and thresholds (no dependencies)
2. `src/db.py` - database init, insert, search (imports config)
3. `src/filters.py` - no_text heuristics (imports config)
4. `src/ocr_engine.py` - OCREngine base + EasyOCREngine (imports config)

Create `data/` folder first:
```powershell
mkdir C:\VSCODE\ocr-screenshot\data
mkdir C:\VSCODE\ocr-screenshot\src
```

After step 3, verify with a quick smoke test before building the pipeline:
```python
# quick manual test in Python REPL or a scratch script
from src.db import init_db
from src.ocr_engine import EasyOCREngine
from src.filters import is_no_text
from src import config

init_db(config.DB_PATH)
engine = EasyOCREngine(config.OCR_LANGUAGES, config.OCR_GPU)
blocks = engine.read(r"Z:\screenshots_all\<any_file>.png")
print(is_no_text(blocks))
print(blocks[:3])
```

Then step 4: `src/index_folder.py` - full pipeline using all four modules.
