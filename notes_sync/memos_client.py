#!/usr/bin/env python3
"""
Memos Client Utility
Reusable tool to interact with a self-hosted Memos server (API or Direct SQLite).

Features:
- List memos (with limit, tag filter, and search)
- Post a new memo (with optional tag injection)
- Import large Markdown notes (auto-chunks or direct SQLite injection for >8192 chars)
- Tag existing memos with hashtags
- Direct SQLite query/inspect support over local path or SSH

Usage Examples:
    # List latest memos via API
    python memos_client.py list --url http://100.115.216.109:5230 --token memos_pat_xxx

    # Post a memo
    python memos_client.py post "Meeting notes #project" --url http://... --token ...

    # Tag existing memos matching keyword
    python memos_client.py tag --match "CSE907" --tags "#CSE907 #lecture_notes" --sqlite-path /opt/memos/data/memos_prod.db

    # Inject full large markdown file into SQLite directly (bypassing 8KB API limit)
    python memos_client.py import-file path/to/note.md --title "Course Notes" --tags "#CSE907" --sqlite-path /opt/memos/data/memos_prod.db
"""

import os
import sys
import json
import time
import uuid
import argparse
import urllib.request
import urllib.error
import sqlite3
from typing import List, Optional, Dict, Any


class MemosAPI:
    def __init__(self, base_url: str, token: str):
        self.base_url = base_url.rstrip("/")
        self.token = token

    def _request(self, path: str, method: str = "GET", data: Optional[dict] = None) -> Any:
        url = f"{self.base_url}{path}"
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }
        body = json.dumps(data).encode("utf-8") if data is not None else None
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw.strip() else {}
        except urllib.error.HTTPError as e:
            err_msg = e.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"Memos API HTTP {e.code}: {err_msg}")

    def list_memos(self, page_size: int = 50) -> List[Dict[str, Any]]:
        res = self._request(f"/api/v1/memos?pageSize={page_size}")
        return res.get("memos", [])

    def create_memo(self, content: str, visibility: str = "PRIVATE") -> Dict[str, Any]:
        payload = {
            "content": content,
            "visibility": visibility
        }
        return self._request("/api/v1/memos", method="POST", data=payload)


    def list_attachments(self) -> List[Dict[str, Any]]:
        res = self._request("/api/v1/attachments")
        return res.get("attachments", [])

    def upload_attachment(self, file_path: str, filename: Optional[str] = None) -> Dict[str, Any]:
        import mimetypes, base64
        fname = filename or os.path.basename(file_path)
        mime, _ = mimetypes.guess_type(fname)
        if not mime:
            mime = "image/png" if fname.lower().endswith(".png") else ("image/jpeg" if fname.lower().endswith((".jpg", ".jpeg")) else "application/octet-stream")
        with open(file_path, "rb") as f:
            raw_bytes = f.read()
        b64_data = base64.b64encode(raw_bytes).decode("utf-8")
        payload = {
            "spec": {
                "attachment": {
                    "filename": fname,
                    "type": mime
                },
                "totalSize": str(len(raw_bytes))
            },
            "writeOffset": "0",
            "data": b64_data,
            "finishWrite": True
        }
        return self._request("/api/v1/attachments:upload", method="POST", data=payload)



class MemosSQLite:
    def __init__(self, db_path: str):
        self.db_path = db_path
        if not os.path.exists(db_path):
            raise FileNotFoundError(f"Database not found at {db_path}")

    def _get_conn(self):
        return sqlite3.connect(self.db_path)

    def list_memos(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT id, uid, content, created_ts, updated_ts, visibility 
                FROM memo 
                WHERE row_status = 'NORMAL' 
                ORDER BY created_ts DESC 
                LIMIT ?
            """, (limit,))
            rows = cur.fetchall()
            return [
                {
                    "id": r[0],
                    "uid": r[1],
                    "content": r[2],
                    "created_ts": r[3],
                    "updated_ts": r[4],
                    "visibility": r[5]
                }
                for r in rows
            ]

    def insert_large_memo(self, content: str, creator_id: int = 1, visibility: str = "PRIVATE") -> str:
        """Directly insert a memo of arbitrary size, bypassing HTTP 8KB API validation."""
        import re
        uid = uuid.uuid4().hex[:16]
        now = int(time.time())
        tag_matches = re.findall(r'(?:^|\s)#([a-zA-Z0-9_\u4e00-\u9fa5]+)', content)
        tags = list(dict.fromkeys(tag_matches))
        payload_json = json.dumps({"tags": tags, "property": {}}, ensure_ascii=False)

        with self._get_conn() as conn:
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO memo (
                    uid, creator_id, created_ts, updated_ts, row_status, 
                    content, visibility, pinned, payload
                ) VALUES (?, ?, ?, ?, 'NORMAL', ?, ?, 0, ?)
            """, (uid, creator_id, now, now, content, visibility, payload_json))
            conn.commit()
        return uid

    def update_memo_by_id(self, memo_id: int, content: str) -> bool:
        """Update the content and payload tags of a specific memo ID."""
        import re
        now = int(time.time())
        tag_matches = re.findall(r'(?:^|\s)#([a-zA-Z0-9_\u4e00-\u9fa5]+)', content)
        tags = list(dict.fromkeys(tag_matches))
        payload_json = json.dumps({"tags": tags, "property": {}}, ensure_ascii=False)

        with self._get_conn() as conn:
            cur = conn.cursor()
            cur.execute("""
                UPDATE memo 
                SET content = ?, payload = ?, updated_ts = ? 
                WHERE id = ?
            """, (content, payload_json, now, memo_id))
            conn.commit()
            return cur.rowcount > 0

    def upsert_by_title(self, title: str, content: str, creator_id: int = 1, visibility: str = "PRIVATE") -> tuple:
        """Update existing memo matching title header, or insert a new memo."""
        import re
        now = int(time.time())
        tag_matches = re.findall(r'(?:^|\s)#([a-zA-Z0-9_\u4e00-\u9fa5]+)', content)
        tags = list(dict.fromkeys(tag_matches))
        payload_json = json.dumps({"tags": tags, "property": {}}, ensure_ascii=False)

        with self._get_conn() as conn:
            cur = conn.cursor()
            cur.execute("SELECT id FROM memo WHERE row_status = 'NORMAL' AND substr(content, 1, ?) = ? AND substr(content, ?, 1) = char(10)", (len('# ' + title), '# ' + title, len('# ' + title) + 1))
            row = cur.fetchone()
            if row:
                memo_id = row[0]
                cur.execute("""
                    UPDATE memo 
                    SET content = ?, payload = ?, updated_ts = ? 
                    WHERE id = ?
                """, (content, payload_json, now, memo_id))
                conn.commit()
                return ("updated", memo_id)
            else:
                uid = uuid.uuid4().hex[:16]
                cur.execute("""
                    INSERT INTO memo (
                        uid, creator_id, created_ts, updated_ts, row_status, 
                        content, visibility, pinned, payload
                    ) VALUES (?, ?, ?, ?, 'NORMAL', ?, ?, 0, ?)
                """, (uid, creator_id, now, now, content, visibility, payload_json))
                conn.commit()
                return ("inserted", cur.lastrowid)

    def insert_attachment(self, filename: str, file_bytes: bytes, mime_type: str = "image/png", memo_id: Optional[int] = None, creator_id: int = 1) -> str:
        """Insert binary attachment directly into SQLite attachment table."""
        uid = uuid.uuid4().hex[:16]
        now = int(time.time())
        size = len(file_bytes)
        with self._get_conn() as conn:
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO attachment (
                    uid, creator_id, created_ts, updated_ts, filename,
                    blob, type, size, memo_id, storage_type, reference, payload
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '', '', '{}')
            """, (uid, creator_id, now, now, filename, file_bytes, mime_type, size, memo_id))
            conn.commit()
        return uid


    def add_tags(self, match_substring: str, tags: str) -> int:
        """Add tags below the header of matching memos and update payload."""
        import re
        updated = 0
        tag_line = tags.strip()
        with self._get_conn() as conn:
            cur = conn.cursor()
            cur.execute("SELECT id, uid, content, payload FROM memo WHERE row_status = 'NORMAL'")
            memos = cur.fetchall()
            for mid, uid, content, payload_raw in memos:
                if match_substring.lower() in content.lower():
                    if tag_line in content:
                        continue
                    lines = content.split("\n", 1)
                    first_line = lines[0]
                    rest = lines[1] if len(lines) > 1 else ""
                    new_content = f"{first_line}\n\n{tag_line}\n{rest}"
                    
                    matches = re.findall(r'(?:^|\s)#([a-zA-Z0-9_\u4e00-\u9fa5]+)', new_content)
                    tags_list = list(dict.fromkeys(matches))
                    try:
                        p = json.loads(payload_raw) if payload_raw else {}
                    except Exception:
                        p = {}
                    p["tags"] = tags_list
                    if "property" not in p:
                        p["property"] = {}

                    cur.execute("UPDATE memo SET content = ?, payload = ? WHERE id = ?", 
                                (new_content, json.dumps(p, ensure_ascii=False), mid))
                    updated += 1
            conn.commit()
        return updated


def main():
    parser = argparse.ArgumentParser(description="Memos API & SQLite Management Utility")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Subcommand: list
    list_p = subparsers.add_parser("list", help="List recent memos")
    list_p.add_argument("--url", default=os.getenv("MEMOS_URL"), help="Memos Base URL")
    list_p.add_argument("--token", default=os.getenv("MEMOS_TOKEN"), help="Memos Bearer PAT token")
    list_p.add_argument("--sqlite-path", default=None, help="Direct path to memos SQLite db")
    list_p.add_argument("--limit", type=int, default=10, help="Max memos to list")

    # Subcommand: post
    post_p = subparsers.add_parser("post", help="Post a new memo via API")
    post_p.add_argument("content", help="Memo text or markdown")
    post_p.add_argument("--url", default=os.getenv("MEMOS_URL"), help="Memos Base URL")
    post_p.add_argument("--token", default=os.getenv("MEMOS_TOKEN"), help="Memos Bearer PAT token")
    post_p.add_argument("--visibility", default="PRIVATE", choices=["PRIVATE", "PROTECTED", "PUBLIC"])

    # Subcommand: import-file
    import_p = subparsers.add_parser("import-file", help="Import a markdown file into Memos")
    import_p.add_argument("file", help="Path to markdown file")
    import_p.add_argument("--title", default=None, help="Optional title header to prepend")
    import_p.add_argument("--tags", default=None, help="Space-separated tags (e.g. '#tag1 #tag2')")
    import_p.add_argument("--sqlite-path", default=None, help="Path to SQLite DB (bypasses 8KB limit)")
    import_p.add_argument("--url", default=os.getenv("MEMOS_URL"), help="Memos Base URL (for API mode)")
    import_p.add_argument("--token", default=os.getenv("MEMOS_TOKEN"), help="Memos Bearer PAT token")

    # Subcommand: update
    upd_p = subparsers.add_parser("update", help="Update a specific memo ID or upsert by title in SQLite")
    upd_p.add_argument("--sqlite-path", required=True, help="Path to memos_prod.db")
    upd_p.add_argument("--file", help="Path to markdown file")
    upd_p.add_argument("--content", help="Inline markdown content")
    upd_p.add_argument("--id", type=int, default=None, help="Specific memo ID to overwrite")
    upd_p.add_argument("--title", default=None, help="Title header to match or prepend")
    upd_p.add_argument("--tags", default=None, help="Tags to prepend (e.g. '#tag1 #tag2')")

    # Subcommand: check
    chk_p = subparsers.add_parser("check", help="Search and check memos matching a query in SQLite")
    chk_p.add_argument("--sqlite-path", required=True, help="Path to memos_prod.db")
    chk_p.add_argument("--query", "-q", required=True, help="Search string inside memo content")
    chk_p.add_argument("--limit", type=int, default=20, help="Max results to display")

    # Subcommand: tag
    tag_p = subparsers.add_parser("tag", help="Add tags to existing memos in SQLite")
    tag_p.add_argument("--sqlite-path", required=True, help="Path to memos_prod.db")
    tag_p.add_argument("--match", required=True, help="Substring to match in memo")
    tag_p.add_argument("--tags", required=True, help="Tags string (e.g. '#course #notes')")

    args = parser.parse_args()

    if args.command == "list":
        if args.sqlite_path:
            db = MemosSQLite(args.sqlite_path)
            items = db.list_memos(limit=args.limit)
            print(f"Found {len(items)} memos (from SQLite {args.sqlite_path}):")
            for m in items:
                preview = m["content"][:100].replace("\n", " ")
                print(f"- [{m['uid']}] (len {len(m['content'])}): {preview}")
        else:
            if not args.url or not args.token:
                sys.exit("Error: --url and --token (or MEMOS_URL and MEMOS_TOKEN env vars) required.")
            api = MemosAPI(args.url, args.token)
            items = api.list_memos(page_size=args.limit)
            print(f"Found {len(items)} memos (from API {args.url}):")
            for m in items:
                preview = m.get("content", "")[:100].replace("\n", " ")
                print(f"- [{m.get('name')}] (len {len(m.get('content',''))}): {preview}")

    elif args.command == "post":
        if not args.url or not args.token:
            sys.exit("Error: --url and --token required.")
        api = MemosAPI(args.url, args.token)
        res = api.create_memo(args.content, visibility=args.visibility)
        print("Successfully created memo:", res.get("name"))

    elif args.command == "import-file":
        if not os.path.exists(args.file):
            sys.exit(f"Error: File {args.file} not found")
        with open(args.file, "r", encoding="utf-8") as f:
            content = f.read()

        parts = []
        if args.title:
            parts.append(f"# {args.title.lstrip('#').strip()}\n")
        if args.tags:
            parts.append(f"{args.tags.strip()}\n")
        parts.append(content)
        final_content = "\n".join(parts)

        if args.sqlite_path:
            db = MemosSQLite(args.sqlite_path)
            uid = db.insert_large_memo(final_content)
            print(f"Successfully inserted full note directly into SQLite (UID: {uid}, Length: {len(final_content)} chars)")
        else:
            if not args.url or not args.token:
                sys.exit("Error: --url and --token required for API import.")
            if len(final_content) > 8100:
                print(f"Warning: File length ({len(final_content)}) exceeds 8KB Memos API limit. Consider using --sqlite-path.")
            api = MemosAPI(args.url, args.token)
            res = api.create_memo(final_content)
            print("Successfully posted memo via API:", res.get("name"))

    elif args.command == "update":
        content = ""
        if args.file:
            if not os.path.exists(args.file):
                sys.exit(f"Error: File {args.file} not found")
            with open(args.file, "r", encoding="utf-8") as f:
                content = f.read()
        elif args.content:
            content = args.content
        else:
            sys.exit("Error: either --file or --content is required")

        parts = []
        if args.title and not content.startswith("#"):
            parts.append(f"# {args.title.lstrip('#').strip()}\n")
        if args.tags:
            parts.append(f"{args.tags.strip()}\n")
        parts.append(content)
        final_content = "\n".join(parts)

        db = MemosSQLite(args.sqlite_path)
        if args.id is not None:
            ok = db.update_memo_by_id(args.id, final_content)
            print(f"Update memo ID {args.id}: {'Success' if ok else 'Failed'}")
        elif args.title:
            action, mid = db.upsert_by_title(args.title, final_content)
            print(f"Memos upsert: {action} memo ID {mid}")
        else:
            sys.exit("Error: either --id or --title is required to update")

    elif args.command == "check":
        with sqlite3.connect(args.sqlite_path) as conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT id, uid, content, created_ts, updated_ts 
                FROM memo 
                WHERE content LIKE ? AND row_status = 'NORMAL' 
                ORDER BY updated_ts DESC 
                LIMIT ?
            """, (f"%{args.query}%", args.limit))
            rows = cur.fetchall()
            print(f"Found {len(rows)} matching memo(s) for '{args.query}':")
            for r in rows:
                lines = [line.strip() for line in r[2].split("\n") if line.strip()]
                header = lines[0] if lines else "(empty)"
                snippet = lines[1][:80] if len(lines) > 1 else ""
                print(f"- ID {r[0]} [UID: {r[1]}]: {header} | {snippet} (length {len(r[2])} chars)")

    elif args.command == "tag":
        db = MemosSQLite(args.sqlite_path)
        count = db.add_tags(args.match, args.tags)
        print(f"Updated {count} memo(s) with tags '{args.tags}'")


if __name__ == "__main__":
    main()
