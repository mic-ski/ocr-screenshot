import sqlite3
from pathlib import Path


def init_db(db_path: Path) -> None:
    """Create the database schema if it doesn't exist yet."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.executescript("""
        PRAGMA journal_mode = WAL;

        CREATE TABLE IF NOT EXISTS files (
            id                   INTEGER PRIMARY KEY AUTOINCREMENT,
            path                 TEXT UNIQUE NOT NULL,
            filename             TEXT NOT NULL,
            ext                  TEXT,
            size_bytes           INTEGER,
            width                INTEGER,
            height               INTEGER,
            status               TEXT NOT NULL DEFAULT 'pending',
            engine               TEXT,
            avg_conf             REAL,
            text_len             INTEGER,
            raw_text             TEXT,
            fragments_count      INTEGER,
            ocr_duration_seconds REAL,
            error_msg            TEXT,
            processed_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX IF NOT EXISTS idx_files_path   ON files(path);
        CREATE INDEX IF NOT EXISTS idx_files_status ON files(status);

        CREATE VIRTUAL TABLE IF NOT EXISTS files_fts USING fts5(
            raw_text,
            content='files',
            content_rowid='id',
            tokenize='unicode61 remove_diacritics 2'
        );

        -- Keep FTS5 in sync: insert
        CREATE TRIGGER IF NOT EXISTS files_ai AFTER INSERT ON files
            WHEN new.status = 'done' BEGIN
                INSERT INTO files_fts(rowid, raw_text) VALUES (new.id, new.raw_text);
            END;

        -- Keep FTS5 in sync: delete
        CREATE TRIGGER IF NOT EXISTS files_ad AFTER DELETE ON files BEGIN
            INSERT INTO files_fts(files_fts, rowid, raw_text)
                VALUES ('delete', old.id, old.raw_text);
        END;

        -- Keep FTS5 in sync: update
        CREATE TRIGGER IF NOT EXISTS files_au AFTER UPDATE ON files
            WHEN new.status = 'done' BEGIN
                INSERT INTO files_fts(files_fts, rowid, raw_text)
                    VALUES ('delete', old.id, old.raw_text);
                INSERT INTO files_fts(rowid, raw_text) VALUES (new.id, new.raw_text);
            END;
    """)
    con.commit()
    con.close()


def get_processed_paths(db_path: Path) -> set[str]:
    """Return paths of all files with a terminal status (done/no_text/error)."""
    con = sqlite3.connect(db_path)
    rows = con.execute(
        "SELECT path FROM files WHERE status IN ('done', 'no_text', 'error')"
    ).fetchall()
    con.close()
    return {row[0] for row in rows}


def is_processed(db_path: Path, file_path: str) -> bool:
    """Return True if the file already has a terminal status (done/no_text/error)."""
    con = sqlite3.connect(db_path)
    row = con.execute(
        "SELECT status FROM files WHERE path = ?", (file_path,)
    ).fetchone()
    con.close()
    return row is not None and row[0] in ("done", "no_text", "error")


def insert_file(db_path: Path, record: dict) -> None:
    """
    Insert or replace a file record.

    Required keys: path, filename, ext, size_bytes, width, height, status.
    Optional keys: engine, avg_conf, text_len, raw_text, fragments_count,
                   ocr_duration_seconds, error_msg.
    """
    columns = [
        "path", "filename", "ext", "size_bytes", "width", "height",
        "status", "engine", "avg_conf", "text_len", "raw_text",
        "fragments_count", "ocr_duration_seconds", "error_msg",
    ]
    values = [record.get(col) for col in columns]
    placeholders = ", ".join("?" * len(columns))
    col_names = ", ".join(columns)
    # INSERT OR REPLACE so re-runs overwrite previous attempts
    sql = f"INSERT OR REPLACE INTO files ({col_names}) VALUES ({placeholders})"
    con = sqlite3.connect(db_path)
    con.execute(sql, values)
    con.commit()
    con.close()


def search(db_path: Path, query: str, limit: int = 10) -> list[dict]:
    """
    Full-text search using FTS5. Returns ranked results with file path and snippet.

    snippet() args: table, highlight col index, open tag, close tag, ellipsis, tokens per fragment.
    """
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    sql = """
        SELECT
            f.path,
            f.filename,
            f.width,
            f.height,
            fts.rank,
            snippet(files_fts, 0, '<mark>', '</mark>', '...', 20) AS snippet
        FROM files_fts fts
        JOIN files f ON f.id = fts.rowid
        WHERE files_fts MATCH ?
        ORDER BY fts.rank
        LIMIT ?
    """
    rows = con.execute(sql, (query, limit)).fetchall()
    con.close()
    return [dict(row) for row in rows]
