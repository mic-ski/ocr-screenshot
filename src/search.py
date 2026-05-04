"""
Search the OCR index.

Examples:
    python src/search.py "nginx config"          # AND (both words must appear)
    python src/search.py "nginx OR apache"        # OR
    python src/search.py "config*"                # prefix match
    python src/search.py '"nginx config"'         # exact phrase
    python src/search.py "bitcoin" --limit 20
"""

import argparse
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src import config
from src.db import search

# ANSI codes - work in VS Code terminal and Windows Terminal
_BOLD   = "\033[1m"
_YELLOW = "\033[1;33m"
_RESET  = "\033[0m"


def _highlight(snippet: str) -> str:
    """Replace FTS5 <mark> tags with yellow terminal highlighting."""
    return snippet.replace("<mark>", _YELLOW).replace("</mark>", _RESET)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Search OCR-indexed screenshots.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("query", help="Search query (FTS5 syntax)")
    parser.add_argument("--limit", type=int, default=10, metavar="N",
                        help="Max results to show (default: 10)")
    parser.add_argument("--db", type=Path, default=config.DB_PATH,
                        help="Path to database file")
    args = parser.parse_args()

    try:
        results = search(args.db, args.query, args.limit)
    except sqlite3.OperationalError as exc:
        print(f"Query error: {exc}", file=sys.stderr)
        print("Tip: wrap phrases in double quotes, use * for prefix match.", file=sys.stderr)
        sys.exit(1)

    if not results:
        print("No results.")
        return

    for i, row in enumerate(results, 1):
        dims    = f"{row['width']}x{row['height']}" if row["width"] else "?x?"
        rank    = f"{row['rank']:.2f}"
        snippet = _highlight(row["snippet"])
        print(f"{_BOLD}[{i}]{_RESET} rank={rank}  {row['path']}  ({dims})")
        print(f"    {snippet}")
        print()

    print(f"{len(results)} result(s)  |  query: {args.query!r}  |  --limit {args.limit}")


if __name__ == "__main__":
    main()
