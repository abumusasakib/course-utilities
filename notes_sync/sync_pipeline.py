#!/usr/bin/env python3
"""
Sync Notes Pipeline
Reusable command-line utility to synchronize Markdown notes across local filesystem,
Inkstone, and Memos.

Capabilities:
1. Local Folder -> Inkstone:
   Scans directory for `.md` files and uploads/syncs to Inkstone under a specified folder and tags.
2. Local Folder -> Memos:
   Syncs notes to self-hosted Memos instance (either via REST API or directly via SQLite for large notes).
3. Inkstone -> Memos:
   Fetches notes directly from Inkstone and pushes them into Memos.

Usage:
    python sync_pipeline.py local-to-inkstone --dir "D:/courses/notes" --parent-folder "CSE905" --folder "Lecture Notes" --tags "CSE905,lecture-notes"
    python sync_pipeline.py local-to-memos --dir "D:/courses/notes" --tags "#CSE905 #lecture_notes" --ssh-host 100.115.216.109 --ssh-key ~/.ssh/id_ed25519
"""

import os
import sys
import glob
import argparse
import subprocess
import tempfile
import json
from pathlib import Path
from typing import List, Optional

# Automatically load D:\courses\utilities\.env if present
env_path = Path(__file__).resolve().parent.parent / ".env"
if env_path.exists():
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

try:
    from notes_sync.inkstone_client import InkstoneClient
    from notes_sync.memos_client import MemosAPI, MemosSQLite
    from notes_sync.tag_extractor import extract_topic_tags_from_text
except ImportError:
    from inkstone_client import InkstoneClient
    from memos_client import MemosAPI, MemosSQLite
    from tag_extractor import extract_topic_tags_from_text


import re

def resolve_and_upload_markdown_images_inkstone(content: str, base_dir: str, client: InkstoneClient) -> str:
    """Find local image links in markdown, upload to Inkstone, and rewrite to /api/files/<id>."""
    img_pattern = re.compile(r'!\[([^\]]*)\]\(([^\)]+)\)')
    existing_atts = {a.get("filename"): a.get("id") for a in client.list_attachments(limit=100)}

    def replace_match(match):
        alt_text = match.group(1)
        img_rel_path = match.group(2)
        if img_rel_path.startswith("http://") or img_rel_path.startswith("https://") or img_rel_path.startswith("/api/files/"):
            return match.group(0)
        full_img_path = os.path.normpath(os.path.join(base_dir, img_rel_path))
        if not os.path.exists(full_img_path):
            return match.group(0)
        filename = os.path.basename(full_img_path)
        att_id = existing_atts.get(filename)
        if not att_id:
            print(f"Uploading image '{filename}' to Inkstone...")
            upload_res = client.upload_attachment(full_img_path, filename=filename)
            att_id = upload_res.get("id")
            if att_id:
                existing_atts[filename] = att_id
        if att_id:
            return f"![{alt_text}](/api/files/{att_id})"
        return match.group(0)

    return img_pattern.sub(replace_match, content)


def resolve_and_upload_markdown_images_memos(content: str, base_dir: str, memos_url: str, memos_token: str) -> str:
    """Find local image links in markdown, upload to Memos via REST API, and rewrite to /file/attachments/<uid>/<filename>."""
    img_pattern = re.compile(r'!\[([^\]]*)\]\(([^\)]+)\)')
    try:
        api = MemosAPI(memos_url, memos_token)
        existing_atts = {}
        for att in api.list_attachments():
            fname = att.get("filename")
            name = att.get("name", "")
            uid = name.split("/")[-1] if "/" in name else name
            if fname and uid:
                existing_atts[fname] = uid
    except Exception as e:
        print(f"Warning: could not query Memos attachments: {e}")
        return content

    def replace_match(match):
        alt_text = match.group(1)
        img_rel_path = match.group(2)
        if img_rel_path.startswith("http://") or img_rel_path.startswith("https://") or "/file/attachments/" in img_rel_path:
            return match.group(0)
        full_img_path = os.path.normpath(os.path.join(base_dir, img_rel_path))
        if not os.path.exists(full_img_path):
            return match.group(0)
        filename = os.path.basename(full_img_path)
        uid = existing_atts.get(filename)
        if not uid:
            print(f"Uploading image '{filename}' to Memos API...")
            try:
                res = api.upload_attachment(full_img_path, filename=filename)
                att_info = res.get("attachment", {})
                name = att_info.get("name", "")
                uid = name.split("/")[-1] if "/" in name else name
                if uid:
                    existing_atts[filename] = uid
            except Exception as e:
                print(f"Failed to upload '{filename}' to Memos: {e}")
        if uid:
            return f"![{alt_text}](/file/attachments/{uid}/{filename})"
        return match.group(0)

    return img_pattern.sub(replace_match, content)



# ---------------------------------------------------------------------------
# Inkstone tags live in YAML front matter at the top of a note:
#     ---
#     tags: [CSE907, lecture_notes]
#     ---
# When a note already exists its tags are kept (like the Memos sync does); tags given on
# the command line are added, and generated tags are only used for notes without tags.
# ---------------------------------------------------------------------------

FRONT_MATTER_RE = re.compile(r'\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n)*', re.S)


def _clean_tag(tag: str) -> str:
    return tag.strip().strip("\"'").lstrip("#").strip()


def parse_cli_tags(tags: Optional[str]) -> List[str]:
    """Tags passed on the command line ("CSE905,lecture-notes") as a clean list."""
    return [_clean_tag(t) for t in (tags or "").split(",") if _clean_tag(t)]


def split_front_matter(content: str):
    """Split leading YAML front matter off a note.

    Returns (tags, other_lines, body): the tags under `tags:` (inline list, comma list or
    block list), every other front matter line unchanged, and the text after the front
    matter. A note without front matter returns ([], [], content).
    """
    content = content or ""
    m = FRONT_MATTER_RE.match(content)
    if not m:
        return [], [], content
    tags: List[str] = []
    other: List[str] = []
    lines = m.group(1).splitlines()
    i = 0
    while i < len(lines):
        key = re.match(r'^tags\s*:\s*(.*)$', lines[i])
        if key:
            value = key.group(1).strip()
            if value.startswith("["):
                inner = value[1:value.rfind("]")] if "]" in value else value[1:]
                tags += [_clean_tag(t) for t in inner.split(",")]
            elif value:
                tags += [_clean_tag(t) for t in value.split(",")]
            else:
                while i + 1 < len(lines) and re.match(r'^\s*-\s+', lines[i + 1]):
                    i += 1
                    tags.append(_clean_tag(re.sub(r'^\s*-\s+', '', lines[i])))
        else:
            other.append(lines[i])
        i += 1
    return [t for t in tags if t], other, content[m.end():]


def build_front_matter(tags, other_lines=()) -> str:
    if not tags and not other_lines:
        return ""
    lines = [f"tags: [{', '.join(tags)}]"] if tags else []
    lines += list(other_lines)
    return "---\n" + "\n".join(lines) + "\n---\n\n"


def merge_inkstone_tags(existing_content: str, body: str, explicit_tags=(), fallback_tags=(), extra_other_lines=()) -> str:
    """Front matter + body for updating an existing note, keeping the tags it already has.

    explicit_tags (given by the user) are added when missing. If the note has no tags yet,
    fallback_tags (explicit or generated) are used. Other front matter lines are kept.
    """
    ex_tags, ex_other, _ = split_front_matter(existing_content)
    if ex_tags:
        tags = list(ex_tags)
        have = {t.casefold() for t in tags}
        for t in explicit_tags:
            if t and t.casefold() not in have:
                tags.append(t)
                have.add(t.casefold())
    else:
        tags = list(dict.fromkeys(fallback_tags))
    other = list(ex_other) + [l for l in extra_other_lines if l not in ex_other]
    return build_front_matter(tags, other) + body


def keep_existing_tags(client, note_id: str, content: str, cli_tags: Optional[str]) -> str:
    """Local note text, ready to replace an existing Inkstone note without losing its tags.

    Tags the note already has are kept. Tags from the command line and tags written in the
    local file's own front matter are added; they are also used if the note has no tags yet.
    """
    local_tags, local_other, body = split_front_matter(content)
    explicit = list(dict.fromkeys(parse_cli_tags(cli_tags) + local_tags))
    current_text = client.get_note(note_id).get("content") or ""
    return merge_inkstone_tags(current_text, body, explicit, explicit, local_other)


def sync_local_to_inkstone(dir_path: str, tags: Optional[str], folder_name: Optional[str], parent_folder_name: Optional[str], url: str, key: str):
    client = InkstoneClient(url, key)
    
    parent_folder_id = None
    if parent_folder_name:
        folders = client.list_folders()
        for f in folders:
            if f.get("name") == parent_folder_name and not f.get("parent_id"):
                parent_folder_id = f["id"]
                break
        if not parent_folder_id:
            new_parent = client.create_folder(parent_folder_name)
            parent_folder_id = new_parent.get("id")
            print(f"Created parent folder '{parent_folder_name}' ({parent_folder_id})")

    folder_id = None
    if folder_name:
        folders = client.list_folders()
        for f in folders:
            if f.get("name") == folder_name:
                if parent_folder_id and f.get("parent_id") == parent_folder_id:
                    folder_id = f["id"]
                    break
                elif not parent_folder_id:
                    folder_id = f["id"]
                    break
        if not folder_id:
            new_f = client.create_folder(folder_name, parent_id=parent_folder_id)
            folder_id = new_f.get("id")
            print(f"Created folder '{folder_name}' ({folder_id})")

    md_files = sorted(glob.glob(os.path.join(dir_path, "*.md")))
    print(f"Found {len(md_files)} markdown file(s) in {dir_path}")

    # Exclude internal / non-lecture markdown files like llm_output, backprop_iter2
    ignore_files = {"backprop_iter2.md", "llm_output.md", "README.md"}

    for file_path in md_files:
        basename = os.path.basename(file_path)
        if basename in ignore_files:
            continue

        filename = Path(file_path).stem
        clean_title = filename.replace("_", " ")
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()

        # Resolve local images to Inkstone uploaded attachments
        content = resolve_and_upload_markdown_images_inkstone(content, os.path.dirname(file_path), client)

        # Automatic topic tag extraction if tags not explicitly specified
        if tags:
            tag_list = [t.strip().lstrip("#") for t in tags.split(",") if t.strip()]
        else:
            tag_list = extract_topic_tags_from_text(clean_title, content, course_hint=parent_folder_name or folder_name, file_path=file_path, style="kebab")
        
        tag_str = ", ".join(tag_list)
        if content.startswith("---"):
            content = re.sub(r'^---[\s\S]*?---\n*', '', content)
        body = content
        content = f"---\ntags: [{tag_str}]\n---\n\n{body}"

        # Check if note already exists by title to update rather than duplicate
        existing_notes = [n for n in client.list_notes() if n.get("title") == clean_title and n.get("folder_id") != "01m663bcat5w6pcagmdj5hgzz4"]
        if existing_notes:
            # Pick note already in target folder if present, otherwise latest note
            target_note = next((n for n in existing_notes if folder_id and n.get("folder_id") == folder_id), existing_notes[0])
            # Keep the tags the note already has: tags from the command line are added, and the
            # generated tags above only fill in a note that has none.
            current_text = client.get_note(target_note["id"]).get("content") or ""
            content = merge_inkstone_tags(current_text, body, parse_cli_tags(tags), tag_list)
            res = client.update_note(note_id=target_note["id"], content=content, title=clean_title, folder_id=folder_id)
            print(f"Updated existing note '{basename}' ({target_note['id']})")
            # Archive extra duplicates if found
            for dup in existing_notes:
                if dup["id"] != target_note["id"]:
                    try:
                        client.organize_note(dup["id"], dup.get("rev", 1), folder_id="01m663bcat5w6pcagmdj5hgzz4")
                        print(f"Moved duplicate note {dup['id']} to Trash")
                    except Exception as e:
                        print(f"Notice: could not move duplicate {dup['id']} to trash: {e}")
        else:
            res = client.create_note(title=clean_title, content=content, folder_id=folder_id)
            note_id = res.get("id") if isinstance(res, dict) else res
            print(f"Synced '{basename}' -> Inkstone note {note_id}")


def sync_single_note_to_inkstone(file_path: str, tags: Optional[str] = None, title: Optional[str] = None, note_id: Optional[str] = None, folder_id: Optional[str] = None, url: str = None, key: str = None):
    """Sync or update a single local markdown note to Inkstone."""
    client = InkstoneClient(url, key)
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    content = resolve_and_upload_markdown_images_inkstone(content, os.path.dirname(file_path), client)

    clean_title = title or Path(file_path).stem.replace("_", " ")

    if tags:
        tag_list = [t.strip().lstrip("#") for t in tags.split(",") if t.strip()]
        tag_str = ", ".join(tag_list)
        if not content.startswith("---"):
            content = f"---\ntags: [{tag_str}]\n---\n\n{content}"

    if note_id:
        content = keep_existing_tags(client, note_id, content, tags)
        res = client.update_note(note_id=note_id, content=content, title=clean_title, folder_id=folder_id)
        print(f"Updated Inkstone note {note_id} ({clean_title})")
        return res
    else:
        # Check if note exists by title
        existing_notes = [n for n in client.list_notes() if n.get("title") == clean_title and n.get("folder_id") != "01m663bcat5w6pcagmdj5hgzz4"]
        if existing_notes:
            target_note = next((n for n in existing_notes if folder_id and n.get("folder_id") == folder_id), existing_notes[0])
            nid = target_note["id"]
            content = keep_existing_tags(client, nid, content, tags)
            res = client.update_note(note_id=nid, content=content, title=clean_title, folder_id=folder_id)
            print(f"Updated existing Inkstone note {nid} ({clean_title})")
            for dup in existing_notes:
                if dup["id"] != nid:
                    try:
                        client.organize_note(dup["id"], dup.get("rev", 1), folder_id="01m663bcat5w6pcagmdj5hgzz4")
                        print(f"Moved duplicate note {dup['id']} to Trash")
                    except Exception as e:
                        print(f"Notice: could not move duplicate {dup['id']} to trash: {e}")
            return res
        else:
            res = client.create_note(title=clean_title, content=content, folder_id=folder_id)
            print(f"Created Inkstone note {res.get('id')} ({clean_title})")
            return res


def sync_single_note_to_memos_ssh(file_path: str, tags: Optional[str] = None, title: Optional[str] = None, memo_id: Optional[int] = None, ssh_host: str = "100.115.216.109", ssh_user: str = "root", ssh_key: str = None, remote_db: str = "/opt/memos/data/memos_prod.db", memos_url: str = "http://100.115.216.109:5230", memos_token: str = "your_memos_pat_token_here"):
    """Sync or update a single local markdown note to remote Memos via SSH SQLite."""
    clean_title = title or Path(file_path).stem.replace("_", " ")
    with open(file_path, "r", encoding="utf-8") as f:
        body = f.read()

    body = resolve_and_upload_markdown_images_memos(body, os.path.dirname(file_path), memos_url, memos_token)

    tag_header = tags.strip() if tags else ""
    full_text = f"# {clean_title}\n\n{tag_header}\n\n{body}" if tag_header else f"# {clean_title}\n\n{body}"

    payload_data = {
        "title": clean_title,
        "content": full_text,
        "memo_id": memo_id,
        "explicit_tags": tag_header or None
    }

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
        json.dump([payload_data], tf)
        tmp_json = tf.name

    remote_json = "/tmp/memos_single_sync_payload.json"
    remote_script = "/tmp/memos_single_sync_runner.py"

    runner_script_local = os.path.join(os.path.dirname(__file__), "memos_remote_runner.py")
    if not os.path.exists(runner_script_local):
        raise FileNotFoundError(f"Remote memos runner script not found at {runner_script_local}")

    try:
        key_arg = f"-i {ssh_key}" if ssh_key else ""
        subprocess.check_call(f'scp {key_arg} "{tmp_json}" {ssh_user}@{ssh_host}:{remote_json}', shell=True)
        subprocess.check_call(f'scp {key_arg} "{runner_script_local}" {ssh_user}@{ssh_host}:{remote_script}', shell=True)
        cmd = f'ssh {key_arg} {ssh_user}@{ssh_host} "python3 {remote_script} --payload {remote_json} --db {remote_db} && rm -f {remote_json} {remote_script}"'
        subprocess.check_call(cmd, shell=True)
        print("Single memo SSH sync completed successfully.")
    finally:
        if os.path.exists(tmp_json):
            os.remove(tmp_json)


def sync_local_to_memos_ssh(dir_path: str, tags: Optional[str], ssh_host: str, ssh_user: str, ssh_key: str, remote_db: str, memos_url: str = "http://100.115.216.109:5230", memos_token: str = "your_memos_pat_token_here"):
    """Sync local markdown notes to remote Orange Pi Memos directly via SSH SQLite injection."""
    md_files = sorted(glob.glob(os.path.join(dir_path, "*.md")))
    ignore_files = {"backprop_iter2.md", "llm_output.md", "README.md"}
    selected_files = [f for f in md_files if os.path.basename(f) not in ignore_files]

    print(f"Preparing {len(selected_files)} file(s) for direct Memos SQLite injection via SSH ({ssh_host})...")

    notes_data = []
    for file_path in selected_files:
        filename = Path(file_path).stem
        title = filename.replace("_", " ")
        with open(file_path, "r", encoding="utf-8") as f:
            body = f.read()
        
        body = resolve_and_upload_markdown_images_memos(body, os.path.dirname(file_path), memos_url, memos_token)
        
        if tags:
            tag_header = tags.strip()
        else:
            extracted = extract_topic_tags_from_text(title, body, file_path=file_path, style="snake")
            tag_header = " ".join(f"#{t}" for t in extracted)
            
        full_text = f"# {title}\n\n{tag_header}\n\n{body}" if tag_header else f"# {title}\n\n{body}"
        # Only tags given on the command line count as explicit; generated ones must not overwrite tags a memo already has.
        notes_data.append({"title": title, "content": full_text, "explicit_tags": tags.strip() if tags else None})

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
        json.dump(notes_data, tf)
        tmp_json = tf.name

    remote_json = "/tmp/memos_sync_payload.json"
    remote_script = "/tmp/memos_sync_runner.py"

    runner_script_local = os.path.join(os.path.dirname(__file__), "memos_remote_runner.py")
    if not os.path.exists(runner_script_local):
        raise FileNotFoundError(f"Remote memos runner script not found at {runner_script_local}")

    try:
        key_arg = f"-i {ssh_key}" if ssh_key else ""
        subprocess.check_call(f'scp {key_arg} "{tmp_json}" {ssh_user}@{ssh_host}:{remote_json}', shell=True)
        subprocess.check_call(f'scp {key_arg} "{runner_script_local}" {ssh_user}@{ssh_host}:{remote_script}', shell=True)
        
        cmd = f'ssh {key_arg} {ssh_user}@{ssh_host} "python3 {remote_script} --payload {remote_json} --db {remote_db} && rm -f {remote_json} {remote_script}"'
        subprocess.check_call(cmd, shell=True)
        print("Memos SSH synchronization completed successfully.")
    finally:
        if os.path.exists(tmp_json):
            os.remove(tmp_json)


def main():
    parser = argparse.ArgumentParser(description="Multi-destination Notes Synchronizer")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Subcommand: local-to-inkstone
    l2i = subparsers.add_parser("local-to-inkstone", help="Sync local markdown folder to Inkstone")
    l2i.add_argument("--dir", required=True, help="Local directory containing .md notes")
    l2i.add_argument("--tags", help="Comma-separated tags (e.g. 'CSE905,lecture-notes')")
    l2i.add_argument("--folder", help="Destination folder in Inkstone")
    l2i.add_argument("--parent-folder", help="Optional parent folder in Inkstone")
    l2i.add_argument("--url", default=os.getenv("INKSTONE_URL", "https://inkstone.retail-tech.workers.dev"), help="Inkstone base URL")
    l2i.add_argument("--key", default=os.getenv("INKSTONE_API_KEY", "your_inkstone_api_key_here"), help="Inkstone API key")

    # Subcommand: note-to-inkstone
    n2i = subparsers.add_parser("note-to-inkstone", help="Sync or update a single markdown note to Inkstone")
    n2i.add_argument("file", help="Path to markdown note")
    n2i.add_argument("--title", help="Optional title header override")
    n2i.add_argument("--tags", help="Comma-separated tags (e.g. 'CSE907,midterm')")
    n2i.add_argument("--note-id", help="Target note ID to update")
    n2i.add_argument("--folder-id", help="Destination folder ID")
    n2i.add_argument("--url", default=os.getenv("INKSTONE_URL", "https://inkstone.retail-tech.workers.dev"), help="Inkstone base URL")
    n2i.add_argument("--key", default=os.getenv("INKSTONE_API_KEY", "your_inkstone_api_key_here"), help="Inkstone API key")

    # Subcommand: to-anchor
    a2n = subparsers.add_parser("to-anchor", help="Create or update Anchor notes from Markdown files or folders")
    a2n.add_argument("paths", nargs="+", help="Markdown files or folders")
    a2n.add_argument("--tags", default="", help="Comma-separated tags (e.g. 'CSE905,midterm')")
    a2n.add_argument("--dry-run", action="store_true")

    # Subcommand: note-to-memos
    n2m = subparsers.add_parser("note-to-memos", help="Sync or update a single markdown note to Memos via SSH SQLite")
    n2m.add_argument("file", help="Path to markdown note")
    n2m.add_argument("--title", help="Optional title header override")
    n2m.add_argument("--tags", help="Hashtags to inject (e.g. '#CSE907 #midterm')")
    n2m.add_argument("--memo-id", type=int, default=None, help="Target memo ID to update")
    n2m.add_argument("--ssh-host", default="100.115.216.109", help="Orange Pi Tailscale / LAN IP")
    n2m.add_argument("--ssh-user", default="root", help="SSH username")
    n2m.add_argument("--ssh-key", default=os.path.expanduser("~/.ssh/id_ed25519"), help="Path to SSH key")
    n2m.add_argument("--db-path", default="/opt/memos/data/memos_prod.db", help="Path to memos_prod.db on Orange Pi")
    n2m.add_argument("--memos-url", default=os.getenv("MEMOS_URL", "http://100.115.216.109:5230"), help="Memos REST API URL")
    n2m.add_argument("--memos-token", default=os.getenv("MEMOS_TOKEN", ""), help="Memos PAT token")

    # Subcommand: local-to-memos
    l2m = subparsers.add_parser("local-to-memos", help="Sync local markdown files to Memos")
    l2m.add_argument("--dir", required=True, help="Local directory containing .md notes")
    l2m.add_argument("--tags", help="Hashtags to inject (e.g. '#CSE905 #lecture_notes')")
    l2m.add_argument("--ssh-host", default="100.115.216.109", help="Orange Pi Tailscale / LAN IP")
    l2m.add_argument("--ssh-user", default="root", help="SSH username")
    l2m.add_argument("--ssh-key", default=os.path.expanduser("~/.ssh/id_ed25519"), help="Path to SSH key")
    l2m.add_argument("--db-path", default="/opt/memos/data/memos_prod.db", help="Path to memos_prod.db on Orange Pi")
    l2m.add_argument("--memos-url", default=os.getenv("MEMOS_URL", "http://100.115.216.109:5230"), help="Memos REST API URL")
    l2m.add_argument("--memos-token", default=os.getenv("MEMOS_TOKEN", "your_memos_pat_token_here"), help="Memos PAT token")

    args = parser.parse_args()
    if args.command == "to-anchor":
        try:
            from notes_sync.anchor_client import main as anchor_main
        except ImportError:
            from anchor_client import main as anchor_main
        anchor_main(["sync", *args.paths, "--tags", args.tags] + (["--dry-run"] if args.dry_run else []))
        return

    if args.command == "note-to-inkstone":
        sync_single_note_to_inkstone(
            file_path=args.file,
            tags=args.tags,
            title=args.title,
            note_id=args.note_id,
            folder_id=args.folder_id,
            url=args.url,
            key=args.key
        )

    elif args.command == "note-to-memos":
        sync_single_note_to_memos_ssh(
            file_path=args.file,
            tags=args.tags,
            title=args.title,
            memo_id=args.memo_id,
            ssh_host=args.ssh_host,
            ssh_user=args.ssh_user,
            ssh_key=args.ssh_key,
            remote_db=args.db_path,
            memos_url=args.memos_url,
            memos_token=args.memos_token
        )

    elif args.command == "local-to-inkstone":
        sync_local_to_inkstone(args.dir, args.tags, args.folder, args.parent_folder, args.url, args.key)

    elif args.command == "local-to-memos":
        sync_local_to_memos_ssh(args.dir, args.tags, args.ssh_host, args.ssh_user, args.ssh_key, args.db_path, args.memos_url, args.memos_token)


if __name__ == "__main__":
    main()