"""
Entry point for the full OCR indexing run.

Usage:
    python run_indexer.py

The pipeline is resumable: interrupt with Ctrl+C at any time and re-run.
Already-processed files are skipped automatically.
"""

from src.index_folder import index_folder

if __name__ == "__main__":
    index_folder()
