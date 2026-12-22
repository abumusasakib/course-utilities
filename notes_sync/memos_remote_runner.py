#!/usr/bin/env python3
"""
Memos Remote SQLite Runner
Executes batch or single memo upsert directly into SQLite database on remote Linux host (Orange Pi).

Usage on remote host:
    python3 memos_remote_runner.py --payload /tmp/memos_sync_payload.json --db /opt/memos/data/memos_prod.db
"""

import sys
import os
import re
import json
import uuid
import time
import sqlite3
import argparse


def execute_sync(payload_file: str, db_path: str):
    if not os.path.exists(payload_file):
        raise FileNotFoundError(f"Payload file not found: {payload_file}")
    if not os.path.exists(db_path):
        raise FileNotFoundError(f"SQLite database not found: {db_path}")

    with open(payload_file, "r", encoding="utf-8") as f:
        items = json.load(f)

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    for item in items:
        now = int(time.time())
        content = item['content']
        title = item['title']
        target_id = item.get('memo_id')

        # Extract hashtag metadata
        tag_matches = re.findall(r'(?:^|\s)#([a-zA-Z0-9_\u4e00-\u9fa5]+)', content)
        tags = list(dict.fromkeys(tag_matches))
        payload = json.dumps({"tags": tags, "property": {}}, ensure_ascii=False)

        if target_id is not None:
            cur.execute('''
                UPDATE memo SET content = ?, payload = ?, updated_ts = ? WHERE id = ?
            ''', (content, payload, now, target_id))
            print(f"Updated memo ID {target_id} ({title})")
        else:
            cur.execute("SELECT id FROM memo WHERE row_status = 'NORMAL' AND substr(content, 1, ?) = ? AND substr(content, ?, 1) = char(10)", (len('# ' + title), '# ' + title, len('# ' + title) + 1))
            row = cur.fetchone()
            if row:
                cur.execute('''
                    UPDATE memo SET content = ?, payload = ?, updated_ts = ? WHERE id = ?
                ''', (content, payload, now, row[0]))
                print(f"Updated: {title} (ID: {row[0]}, Tags: {tags})")
            else:
                uid = uuid.uuid4().hex[:16]
                cur.execute('''
                    INSERT INTO memo (uid, creator_id, created_ts, updated_ts, row_status, content, visibility, pinned, payload)
                    VALUES (?, 1, ?, ?, 'NORMAL', ?, 'PRIVATE', 0, ?)
                ''', (uid, now, now, content, payload))
                print(f"Inserted: {title} (UID: {uid}, Tags: {tags})")

    conn.commit()
    conn.close()


def main():
    parser = argparse.ArgumentParser(description="Memos Remote SQLite Ingestion Runner")
    parser.add_argument("--payload", required=True, help="Path to JSON payload file")
    parser.add_argument("--db", required=True, help="Path to memos SQLite database (e.g. memos_prod.db)")
    args = parser.parse_args()

    execute_sync(args.payload, args.db)


if __name__ == "__main__":
    main()
