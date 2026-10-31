#!/usr/bin/env python3
"""
Thread & History Search Utility
Extracts insights, prompts, code snippets, and configuration parameters
from local assistant thread databases (such as Codex SQLite histories) or text dumps.

Features:
- Search SQLite thread item databases by keyword/regex
- Dump a specific thread's messages chronologically
- Extract code blocks, file references, tokens, or URLs matching patterns
- Search within text logs / conversation transcripts

Usage Examples:
    # Search codex thread history database for keywords
    python thread_search.py db-search --db ~/.codex/thread_history_1.sqlite --query "inkstone"

    # Dump full conversation for a thread ID
    python thread_search.py dump-thread --db ~/.codex/thread_history_1.sqlite --thread-id 01a13df7... --output thread.txt

    # Scan a text transcript for URLs or credentials
    python thread_search.py scan-text file.txt --pattern "https?://[^\s]+"
"""

import os
import sys
import json
import re
import argparse
import sqlite3
from typing import List, Optional


def search_sqlite_history(db_path: str, query: str, limit: int = 25):
    if not os.path.exists(db_path):
        sys.exit(f"Database not found: {db_path}")

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [t[0] for t in cur.fetchall()]

    print(f"Searching for '{query}' across tables in {db_path}...")
    target_table = "thread_items" if "thread_items" in tables else tables[0]

    cur.execute(f"PRAGMA table_info({target_table})")
    cols = [c[1] for c in cur.fetchall()]

    text_cols = [c for c in cols if any(k in c.lower() for k in ["json", "text", "content", "message"])]
    id_col = "thread_id" if "thread_id" in cols else cols[0]

    if not text_cols:
        sys.exit(f"No suitable text/JSON column found in table {target_table}")

    col_target = text_cols[0]
    sql = f"SELECT {id_col}, {col_target} FROM {target_table} WHERE {col_target} LIKE ? LIMIT ?"
    cur.execute(sql, (f"%{query}%", limit))
    rows = cur.fetchall()

    print(f"Found {len(rows)} record(s) matching '{query}':")
    seen_threads = set()
    for row in rows:
        tid = row[0]
        seen_threads.add(tid)
        raw_val = str(row[1])
        idx = raw_val.lower().find(query.lower())
        snippet = raw_val[max(0, idx - 40):min(len(raw_val), idx + 80)].replace("\n", " ")
        print(f"- [Thread: {tid}] ...{snippet}...")

    print(f"\nUnique thread IDs ({len(seen_threads)}):")
    for tid in sorted(seen_threads):
        print(f"  {tid}")


def dump_thread_items(db_path: str, thread_id: str, output_file: str):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT item_json FROM thread_items WHERE thread_id = ? ORDER BY created_at_ms ASC", (thread_id,))
    rows = cur.fetchall()

    with open(output_file, "w", encoding="utf-8") as out:
        for r in rows:
            try:
                data = json.loads(r[0])
                role = data.get("role") or data.get("type", "UNKNOWN")
                content = data.get("content") or data.get("text") or json.dumps(data)
                out.write(f"\n=== {role.upper()} ===\n{content}\n")
            except Exception:
                out.write(f"\n=== RAW ===\n{r[0]}\n")

    print(f"Exported {len(rows)} message items for thread {thread_id} to {output_file}")


def scan_patterns(file_path: str, pattern: str, max_matches: int = 30):
    if not os.path.exists(file_path):
        sys.exit(f"File not found: {file_path}")

    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        text = f.read()

    regex = re.compile(pattern, re.IGNORECASE)
    matches = regex.findall(text)
    unique_matches = list(dict.fromkeys(matches))

    print(f"Found {len(unique_matches)} unique pattern match(es):")
    for m in unique_matches[:max_matches]:
        print(f"- {str(m).strip()[:160]}")


def main():
    parser = argparse.ArgumentParser(description="AI Assistant Thread and Conversation History Miner")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Subcommand: db-search
    s_p = subparsers.add_parser("db-search", help="Search SQLite thread database")
    s_p.add_argument("--db", default=os.path.expanduser("~/.codex/thread_history_1.sqlite"), help="Path to SQLite DB")
    s_p.add_argument("--query", required=True, help="Search keyword")
    s_p.add_argument("--limit", type=int, default=20)

    # Subcommand: dump-thread
    d_p = subparsers.add_parser("dump-thread", help="Dump all turns of a thread to text")
    d_p.add_argument("--db", default=os.path.expanduser("~/.codex/thread_history_1.sqlite"), help="Path to SQLite DB")
    d_p.add_argument("--thread-id", required=True, help="Thread UUID")
    d_p.add_argument("--output", required=True, help="Output .txt file")

    # Subcommand: scan-text
    sc_p = subparsers.add_parser("scan-text", help="Scan text file with regular expression")
    sc_p.add_argument("file", help="Path to text or transcript file")
    sc_p.add_argument("--pattern", required=True, help="Regex pattern")

    args = parser.parse_args()

    if args.command == "db-search":
        search_sqlite_history(args.db, args.query, args.limit)
    elif args.command == "dump-thread":
        dump_thread_items(args.db, args.thread_id, args.output)
    elif args.command == "scan-text":
        scan_patterns(args.file, args.pattern)


if __name__ == "__main__":
    main()
