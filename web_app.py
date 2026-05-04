"""
Local web UI for OCR screenshot search.

Usage:
    python web_app.py
    Then open http://localhost:5000 in your browser.
"""

import os
import sqlite3
import sys
from pathlib import Path

from flask import Flask, jsonify, render_template, request

sys.path.insert(0, str(Path(__file__).parent))
from src import config
from src.db import search as db_search

app = Flask(__name__)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/search")
def search():
    query = request.args.get("q", "").strip()
    limit = min(int(request.args.get("limit", 20)), 200)
    if not query:
        return jsonify([])
    try:
        results = db_search(config.DB_PATH, query, limit)
    except sqlite3.OperationalError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(results)


@app.route("/open")
def open_file():
    path = request.args.get("path", "").strip()
    if not path or not Path(path).is_file():
        return "File not found", 404
    os.startfile(path)
    return "ok"


if __name__ == "__main__":
    print(f"Database: {config.DB_PATH}")
    print("Open http://localhost:5000 in your browser")
    app.run(host="127.0.0.1", port=5000, debug=False)
