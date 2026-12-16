#!/usr/bin/env python3
"""
Inkstone Client Utility
Reusable tool to interact with Inkstone Cloudflare Worker via its standard /mcp RPC endpoint.

Features:
- List notes with tag, folder, and pagination filters
- Read full notes or outline headers
- Create notes with optional frontmatter tags & folders
- Prepend/Append tags to existing notes
- Organize notes into folders (or bulk move)
- Folder management: list, create, delete/promote

Usage Examples:
    python inkstone_client.py --url https://inkstone.xxx.workers.dev --key ink_xxx list --limit 20
    python inkstone_client.py folders
    python inkstone_client.py create-folder "CSE905"
    python inkstone_client.py create "Lecture 1" --file note.md --tags "CSE905,lecture-notes" --folder-id <ID>
"""

import os
import sys
import json
import uuid
import argparse
import urllib.request
import urllib.error
from typing import List, Optional, Dict, Any


class InkstoneClient:
    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    def call_tool(self, name: str, arguments: dict) -> Any:
        url = f"{self.base_url}/mcp"
        payload = {
            "jsonrpc": "2.0",
            "id": int(uuid.uuid4().int % 1000000),
            "method": "tools/call",
            "params": {
                "name": name,
                "arguments": arguments
            }
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": "2025-03-26",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) InkstoneClient/1.0"
        }
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req) as resp:
                text = resp.read().decode("utf-8")
                # Parse JSON or SSE
                if text.startswith("event:"):
                    for line in text.split("\n"):
                        if line.startswith("data: "):
                            parsed = json.loads(line[6:])
                            break
                    else:
                        parsed = {}
                else:
                    parsed = json.loads(text)

                if "error" in parsed:
                    raise RuntimeError(f"Inkstone RPC Error: {parsed['error']}")

                result = parsed.get("result", {})
                content_list = result.get("content", [])
                if content_list and "text" in content_list[0]:
                    try:
                        return json.loads(content_list[0]["text"])
                    except Exception:
                        return content_list[0]["text"]
                return result
        except urllib.error.HTTPError as e:
            err_msg = e.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"Inkstone HTTP {e.code}: {err_msg}")

    def list_notes(self, limit: int = 50, fetch_all: bool = True) -> List[Dict[str, Any]]:
        notes = []
        cursor = None
        while True:
            args = {"limit": min(limit, 50)}
            if cursor:
                args["cursor"] = cursor
            res = self.call_tool("list_notes", args)
            if isinstance(res, dict):
                batch = res.get("notes", [])
                notes.extend(batch)
                cursor = res.get("next_cursor")
                if not fetch_all or not cursor or (limit and len(notes) >= limit):
                    break
            else:
                break
        return notes[:limit] if limit and not fetch_all else notes

    def get_note(self, note_id: str) -> Dict[str, Any]:
        return self.call_tool("read_note", {"note_id": note_id})

    def create_note(self, title: str, content: str, folder_id: Optional[str] = None) -> Dict[str, Any]:
        args = {
            "title": title,
            "content": content,
            "operation_id": f"create-{uuid.uuid4().hex[:12]}"
        }
        if folder_id:
            args["folder_id"] = folder_id
        return self.call_tool("create_note", args)

    def edit_note(self, note_id: str, expected_rev: int, operation: str, text: str, old_text: Optional[str] = None, title: Optional[str] = None) -> Dict[str, Any]:
        args = {
            "note_id": note_id,
            "expected_rev": expected_rev,
            "operation": operation,
            "text": text,
            "operation_id": f"edit-{uuid.uuid4().hex[:12]}"
        }
        if title is not None:
            args["title"] = title
        if operation == "replace" and old_text is not None:
            args["old_text"] = old_text
        return self.call_tool("edit_note", args)

    def update_note(self, note_id: str, content: str, title: Optional[str] = None, folder_id: Optional[str] = None) -> Dict[str, Any]:
        note = self.get_note(note_id)
        cur_rev = note.get("rev", 1)
        res = self.edit_note(
            note_id=note_id,
            expected_rev=cur_rev,
            operation="replace_all",
            text=content,
            title=title
        )
        if folder_id:
            try:
                new_rev = res.get("note", {}).get("rev", cur_rev + 1)
                self.organize_note(note_id=note_id, expected_rev=new_rev, folder_id=folder_id)
            except Exception as e:
                print(f"Warning: organize_note for {note_id} returned {e}")
        return res

    def list_attachments(self, limit: int = 50) -> List[Dict[str, Any]]:
        res = self.call_tool("list_attachments", {"limit": limit})
        return res.get("attachments", []) if isinstance(res, dict) else []

    def upload_attachment(self, file_path: str, filename: Optional[str] = None, note_id: Optional[str] = None) -> Dict[str, Any]:
        import mimetypes, base64
        fname = filename or os.path.basename(file_path)
        mime, _ = mimetypes.guess_type(fname)
        if not mime:
            mime = "image/png" if fname.lower().endswith(".png") else ("image/jpeg" if fname.lower().endswith((".jpg", ".jpeg")) else "application/octet-stream")
        with open(file_path, "rb") as f:
            b64_data = base64.b64encode(f.read()).decode("utf-8")
        args = {
            "filename": fname,
            "mime": mime,
            "data": b64_data,
            "operation_id": f"upload-{uuid.uuid4().hex[:12]}"
        }
        if note_id:
            args["note_id"] = note_id
        return self.call_tool("upload_attachment", args)


    def organize_note(self, note_id: str, expected_rev: int, folder_id: Optional[str] = None) -> Dict[str, Any]:
        args = {
            "note_id": note_id,
            "expected_rev": expected_rev,
            "folder_id": folder_id,
            "operation_id": f"move-{uuid.uuid4().hex[:12]}"
        }
        return self.call_tool("organize_note", args)

    def list_folders(self) -> List[Dict[str, Any]]:
        res = self.call_tool("list_folders", {})
        return res.get("folders", []) if isinstance(res, dict) else []

    def get_note_properties(self, note_id: str) -> Dict[str, Any]:
        return self.call_tool("get_note_properties", {"note_id": note_id})

    def update_note_properties(self, note_id: str, expected_rev: int, properties: Dict[str, Any]) -> Dict[str, Any]:
        args = {
            "note_id": note_id,
            "expected_rev": expected_rev,
            "properties": properties,
            "operation_id": f"prop-{uuid.uuid4().hex[:12]}"
        }
        return self.call_tool("update_note_properties", args)


    def create_folder(self, name: str, parent_id: Optional[str] = None) -> Dict[str, Any]:
        args = {
            "name": name,
            "operation_id": f"folder-{uuid.uuid4().hex[:12]}"
        }
        if parent_id:
            args["parent_id"] = parent_id
        return self.call_tool("create_folder", args)


def main():
    parser = argparse.ArgumentParser(description="Inkstone Client Utility")
    parser.add_argument("--url", default=os.getenv("INKSTONE_URL", "https://inkstone.retail-tech.workers.dev"), help="Inkstone URL")
    parser.add_argument("--key", default=os.getenv("INKSTONE_API_KEY", "your_inkstone_api_key_here"), help="Inkstone Key")

    subparsers = parser.add_subparsers(dest="command", required=True)

    # Subcommand: list
    list_p = subparsers.add_parser("list", help="List notes")
    list_p.add_argument("--limit", type=int, default=20)

    # Subcommand: folders
    subparsers.add_parser("folders", help="List all folders")

    # Subcommand: create-folder
    cf_p = subparsers.add_parser("create-folder", help="Create folder")
    cf_p.add_argument("name", help="Folder name")
    cf_p.add_argument("--parent-id", default=None, help="Parent folder ID")

    # Subcommand: create
    create_p = subparsers.add_parser("create", help="Create a new note")
    create_p.add_argument("title", help="Note title")
    create_p.add_argument("--file", help="Path to markdown file")
    create_p.add_argument("--content", help="Inline markdown text content")
    create_p.add_argument("--tags", help="Comma-separated tags (e.g. 'CSE905,lecture-notes')")
    create_p.add_argument("--folder-id", help="Destination folder ID")

    # Subcommand: tag
    tag_p = subparsers.add_parser("tag", help="Prepend YAML tags to an existing note")
    tag_p.add_argument("note_id", help="Target note ID")
    tag_p.add_argument("tags", help="Comma-separated tags")

    # Subcommand: move
    move_p = subparsers.add_parser("move", help="Move note to a folder")
    move_p.add_argument("note_id", help="Target note ID")
    move_p.add_argument("folder_id", help="Target folder ID (or 'root' to unfile)")
    # Subcommand: deduplicate
    dedup_p = subparsers.add_parser("deduplicate", help="Detect and move duplicate notes to Trash folder")
    dedup_p.add_argument("--dry-run", action="store_true", help="Report duplicates without moving")

    args = parser.parse_args()

    client = InkstoneClient(args.url, args.key)

    if args.command == "list":
        notes = client.list_notes(limit=args.limit)
        print(f"Found {len(notes)} notes:")
        for n in notes:
            tags = ", ".join(n.get("tags", []))
            print(f"- [{n['id']}] (rev {n.get('rev', 1)}) {n.get('title') or '(Untitled)'} {f'[Tags: {tags}]' if tags else ''}")

    elif args.command == "folders":
        folders = client.list_folders()
        print(f"Found {len(folders)} folders:")
        for f in folders:
            parent = f" -> Parent: {f['parent_id']}" if f.get("parent_id") else ""
            print(f"- [{f['id']}] {f.get('path') or f.get('name')}{parent}")

    elif args.command == "create-folder":
        folder = client.create_folder(args.name, parent_id=args.parent_id)
        print(f"Created folder '{folder.get('name')}' with ID: {folder.get('id')}")

    elif args.command == "create":
        content = ""
        if args.file:
            if not os.path.exists(args.file):
                sys.exit(f"File {args.file} not found")
            with open(args.file, "r", encoding="utf-8") as f:
                content = f.read()
        elif args.content:
            content = args.content

        if args.tags:
            tag_list = [t.strip().lstrip("#") for t in args.tags.split(",") if t.strip()]
            tag_str = ", ".join(tag_list)
            frontmatter = f"---\ntags: [{tag_str}]\n---\n\n"
            content = frontmatter + content

        res = client.create_note(title=args.title, content=content, folder_id=args.folder_id)
        print("Note created successfully:", res.get("id"))

    elif args.command == "tag":
        note = client.get_note(args.note_id)
        cur_rev = note.get("rev", 1)
        tag_list = [t.strip().lstrip("#") for t in args.tags.split(",") if t.strip()]
        tag_str = ", ".join(tag_list)
        prepend_text = f"---\ntags: [{tag_str}]\n---\n\n"
        client.edit_note(note_id=args.note_id, expected_rev=cur_rev, operation="prepend", text=prepend_text)
        print(f"Successfully tagged note {args.note_id} with [{tag_str}]")

    elif args.command == "move":
        note = client.get_note(args.note_id)
        cur_rev = note.get("rev", 1)
        folder = None if args.folder_id.lower() == "root" else args.folder_id
        client.organize_note(note_id=args.note_id, expected_rev=cur_rev, folder_id=folder)
        print(f"Successfully moved note {args.note_id} to folder {folder or '(root)'}")

    elif args.command == "deduplicate":
        all_notes = client.list_notes()
        folders = {f["id"]: f.get("name") for f in client.list_folders()}
        trash_id = next((fid for fid, name in folders.items() if name.lower() == "trash"), None)
        title_groups = {}
        for n in all_notes:
            t = n.get("title", "").strip()
            if not t:
                continue
            title_groups.setdefault(t, []).append(n)
        
        dup_count = 0
        for title, group in title_groups.items():
            if len(group) > 1:
                dup_count += len(group) - 1
                print(f"Duplicate found for '{title}': {len(group)} instances")
                # Keep the first note (or one with folder_id), trash the others
                target = next((x for x in group if x.get("folder_id") and x.get("folder_id") != trash_id), group[0])
                for item in group:
                    if item["id"] == target["id"]:
                        print(f"  [KEEP]  {item['id']} (rev {item.get('rev', 1)})")
                    else:
                        print(f"  [TRASH] {item['id']} (rev {item.get('rev', 1)})")
                        if not args.dry_run and trash_id:
                            try:
                                client.organize_note(item["id"], item.get("rev", 1), folder_id=trash_id)
                                print(f"    Moved {item['id']} to Trash")
                            except Exception as e:
                                print(f"    Failed to move {item['id']}: {e}")
        if dup_count == 0:
            print("No duplicates detected.")
        else:
            print(f"Processed {dup_count} duplicate note(s).")


if __name__ == "__main__":
    main()
