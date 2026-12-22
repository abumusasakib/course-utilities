#!/usr/bin/env python3
"""
Memos Remote SQLite Runner
Executes batch or single memo upsert directly into SQLite database on remote Linux host (Orange Pi).

Usage on remote host:
    python3 memos_remote_runner.py --payload /tmp/memos_sync_payload.json --db /opt/memos/data/memos_prod.db

Tags: when a memo already exists, the tag line it currently has (the hashtag-only line
right under the "# Title" heading) is KEPT, and only the rest of the memo is updated.
Tags passed explicitly to the sync (payload item "explicit_tags") are added to that line.
A memo that does not exist yet gets the tag line the sync generated. Pass --replace-tags
to get the old behaviour, where the generated tag line replaces the existing one.
"""

import sys
import os
import re
import json
import uuid
import time
import sqlite3
import argparse


TAG_LINE_RE = re.compile(r'^(\s*#[^\s#]+)+\s*$')
TAG_RE = re.compile(r'#[^\s#]+')


def find_tag_line(lines):
    """Index of the hashtag-only line directly under the heading (blank lines skipped), else None."""
    i = 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines) and TAG_LINE_RE.match(lines[i]):
        return i
    return None


def merge_tags(existing: str, incoming: str, explicit_tags=None) -> str:
    """Return `incoming` with the tag line of `existing` kept.

    - existing memo has no tag line: `incoming` is returned unchanged.
    - explicit_tags (e.g. "#CSE907 #midterm") that the existing line lacks are appended to it.
    """
    e_lines = existing.split("\n")
    e_idx = find_tag_line(e_lines)
    if e_idx is None:
        return incoming

    keep = e_lines[e_idx].strip()
    if explicit_tags:
        have = set(TAG_RE.findall(keep))
        extra = [t for t in dict.fromkeys(TAG_RE.findall(explicit_tags)) if t not in have]
        if extra:
            keep = keep + " " + " ".join(extra)

    n_lines = incoming.split("\n")
    n_idx = find_tag_line(n_lines)
    if n_idx is not None:
        n_lines[n_idx] = keep
    elif n_lines[1:2] == [""]:
        n_lines[2:2] = [keep, ""]
    else:
        n_lines[1:1] = ["", keep, ""]
    return "\n".join(n_lines)


def tags_payload(content: str):
    """Hashtags found in the memo text, and the JSON payload Memos stores for them."""
    tag_matches = re.findall(r'(?:^|\s)#([a-zA-Z0-9_\u4e00-\u9fa5]+)', content)
    tags = list(dict.fromkeys(tag_matches))
    return tags, json.dumps({"tags": tags, "property": {}}, ensure_ascii=False)


def execute_sync(payload_file: str, db_path: str, replace_tags: bool = False):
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
        explicit_tags = item.get('explicit_tags')

        # Find the memo this note maps to: by id if given, else by exact "# Title" heading.
        if target_id is not None:
            cur.execute("SELECT id, content FROM memo WHERE id = ?", (target_id,))
        else:
            cur.execute("SELECT id, content FROM memo WHERE row_status = 'NORMAL' AND substr(content, 1, ?) = ? AND substr(content, ?, 1) = char(10)", (len('# ' + title), '# ' + title, len('# ' + title) + 1))
        row = cur.fetchone()

        if row:
            memo_id, existing = row
            kept = False
            if not replace_tags:
                merged = merge_tags(existing, content, explicit_tags)
                kept = merged != content
                content = merged
            tags, payload = tags_payload(content)
            cur.execute('''
                UPDATE memo SET content = ?, payload = ?, updated_ts = ? WHERE id = ?
            ''', (content, payload, now, memo_id))
            note = " [kept existing tags]" if kept else ""
            if target_id is not None:
                print(f"Updated memo ID {memo_id} ({title}){note}")
            else:
                print(f"Updated: {title} (ID: {memo_id}, Tags: {tags}){note}")
        elif target_id is not None:
            print(f"Warning: no memo with ID {target_id} ({title}); nothing updated")
        else:
            tags, payload = tags_payload(content)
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
    parser.add_argument("--replace-tags", action="store_true",
                        help="Replace the tag line of existing memos with the generated one (old behaviour)")
    args = parser.parse_args()

    execute_sync(args.payload, args.db, replace_tags=args.replace_tags)


if __name__ == "__main__":
    main()
