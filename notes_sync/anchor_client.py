#!/usr/bin/env python3
"""Client for a self-hosted Anchor notes server (https://github.com/zhfahim/anchor).

Anchor stores notes as Quill Delta, not Markdown. Its editor has no tables or
math or inline code, so tables are kept as monospace code blocks, and LaTeX and
`backticks` stay as written.

Needs ANCHOR_URL and ANCHOR_TOKEN (Anchor: Settings > API token).

    python anchor_client.py migrate-memos memos_prod.db [--dry-run]
    python anchor_client.py sync note.md [folder ...] [--tags CSE905,midterm] [--dry-run]
"""

import argparse
import json
import mimetypes
import os
import re
import sqlite3
import sys
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone

MAX_CONTENT = 1_000_000
BATCH = 20

_PROTECTED = re.compile(r"(`+)(?P<code>.+?)\1|(?P<math>\$\$.+?\$\$|\$(?!\s)(?:\\.|[^$\\])+?(?<!\s)\$)")
_INLINE = re.compile(
    r"!?\[(?P<ltext>(?:[^\[\]]|\[[^\]]*\])*)\]\((?P<url>[^()\s]+(?:\([^()\s]*\))?)(?:\s+\"[^\"]*\")?\)"
    r"|\*\*(?P<b>(?=\S).+?(?<=\S))\*\*"
    r"|~~(?P<s>(?=\S).+?(?<=\S))~~"
    r"|(?<![*\w])\*(?P<i>(?=[^\s*]).+?(?<=[^\s*]))\*(?![*\w])"
    r"|(?<!\w)_(?P<u>(?=[^\s_]).+?(?<=[^\s_]))_(?!\w)"
)
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.*?)[ \t]*#*[ \t]*$")
_LIST = re.compile(r"^([ \t]*)([-*+]|\d{1,9}[.)])[ \t]+(?:\[([ xX])\][ \t]+)?(.*)$")
_TAG_LINE = re.compile(r"^\s*(?:#[^\s#]+\s*)+$")


def _inline(text, attrs=None):
    """Turn one line of Markdown into Delta ops; code and math stay literal."""
    attrs = attrs or {}
    holes = []

    def hide(match):
        holes.append(match)
        return f"\x00{len(holes) - 1}\x00"

    def op(value, extra):
        return {"insert": value, "attributes": extra} if extra else {"insert": value}

    def restore(chunk, current):
        for n, part in enumerate(re.split(r"\x00(\d+)\x00", chunk)):
            if n % 2 == 0:
                if part:
                    ops.append(op(part, current))
                continue
            ops.append(op(holes[int(part)][0], current))

    def walk(chunk, current):
        last = 0
        for m in _INLINE.finditer(chunk):
            restore(chunk[last:m.start()], current)
            if m["url"] is not None:
                url = re.sub(r"\x00(\d+)\x00", lambda h: holes[int(h[1])][0], m["url"])
                linked = {**current, "link": url} if re.match(r"(https?:|mailto:)", url) else current
                walk(m["ltext"] or url, linked)
                if linked is current and m["ltext"]:
                    restore(f" ({url})", current)
            elif m["b"] is not None:
                walk(m["b"], {**current, "bold": True})
            elif m["s"] is not None:
                walk(m["s"], {**current, "strike": True})
            else:
                walk(m["i"] or m["u"], {**current, "italic": True})
            last = m.end()
        restore(chunk[last:], current)

    ops = []
    walk(_PROTECTED.sub(hide, text), attrs)
    return ops


def markdown_to_delta(markdown):
    ops = []

    def line(inline_ops, block=None):
        ops.extend(inline_ops)
        ops.append({"insert": "\n", "attributes": block} if block else {"insert": "\n"})

    def literal(text, block=None):
        line([{"insert": text}] if text else [], block)

    lines = markdown.replace("\r\n", "\n").split("\n")
    fence, math, i = None, False, 0
    while i < len(lines):
        raw = lines[i]
        opening = _FENCE.match(raw)
        if fence:
            if opening and opening[1][0] == fence[0] and len(opening[1]) >= len(fence):
                fence = None
            else:
                literal(raw, {"code-block": True})
        elif math:
            literal(raw)
            math = not raw.rstrip().endswith("$$")
        elif opening:
            fence = opening[1]
        elif raw.strip().startswith("$$") and raw.strip().count("$$") == 1:
            literal(raw)
            math = True
        elif raw.lstrip().startswith("|"):
            literal(raw, {"code-block": True})
        elif _HEADING.match(raw):
            heading = _HEADING.match(raw)
            line(_inline(heading[2]), {"header": min(len(heading[1]), 3)})
        elif re.match(r"^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$", raw):
            literal("———")
        elif raw.lstrip().startswith(">"):
            line(_inline(re.sub(r"^\s*(?:>[ \t]?)+", "", raw)), {"blockquote": True})
        elif _LIST.match(raw):
            indent, marker, task, text = _LIST.match(raw).groups()
            if task is not None:
                kind = "checked" if task.lower() == "x" else "unchecked"
            else:
                kind = "ordered" if marker[0].isdigit() else "bullet"
            block = {"list": kind}
            depth = min(len(indent.expandtabs(4)) // 2, 8)
            if depth:
                block["indent"] = depth
            line(_inline(text), block)
        else:
            line(_inline(raw))
        i += 1
    return {"ops": ops or [{"insert": "\n"}]}


def split_title(markdown, fallback):
    """A leading heading becomes the Anchor title; otherwise use the fallback."""
    lines = markdown.lstrip("\n").split("\n")
    heading = _HEADING.match(lines[0]) if lines else None
    if heading:
        # Titles are plain text, so drop the backticks that note bodies keep.
        plain = re.sub(r"`+", "", "".join(o["insert"] for o in _inline(heading[2]))).strip()
        return plain, "\n".join(lines[1:]).lstrip("\n")
    return fallback, markdown


def strip_tag_lines(markdown):
    """Pull '#a #b' lines out of the body; return (body, tags)."""
    kept, tags, fenced = [], [], False
    for raw in markdown.split("\n"):
        if _FENCE.match(raw):
            fenced = not fenced
        if not fenced and _TAG_LINE.match(raw):
            tags += [t.lstrip("#") for t in raw.split()]
        else:
            kept.append(raw)
    return "\n".join(kept).strip("\n"), tags


def unique(values):
    seen = {}
    for value in values:
        value = value.strip().lstrip("#")[:100]
        if value:
            seen.setdefault(value.lower(), value)
    return list(seen.values())[:50]


class AnchorAPI:
    def __init__(self, base_url=None, token=None):
        self.base_url = (base_url or os.getenv("ANCHOR_URL", "")).rstrip("/")
        self.token = token or os.getenv("ANCHOR_TOKEN", "")
        if not self.base_url or not self.token or self.token.startswith("your_"):
            raise SystemExit("Set ANCHOR_URL and ANCHOR_TOKEN (Anchor: Settings > API token).")

    def request(self, path, method="GET", data=None, body=None, content_type="application/json"):
        if data is not None:
            body = json.dumps(data).encode()
        req = urllib.request.Request(self.base_url + path, data=body, method=method, headers={
            "Authorization": f"Bearer {self.token}", "Content-Type": content_type})
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                raw = resp.read().decode()
        except urllib.error.HTTPError as err:
            raise RuntimeError(f"Anchor {method} {path}: HTTP {err.code} {err.read().decode(errors='ignore')[:300]}")
        return json.loads(raw) if raw.strip() else None

    def notes(self):
        return self.request("/api/notes") + self.request("/api/notes/archive")

    def tag_ids(self, names):
        have = {t["name"].lower(): t["id"] for t in self.request("/api/tags")}
        for name in names:
            if name.lower() not in have:
                have[name.lower()] = self.request("/api/tags", "POST", {"name": name})["id"]
        return [have[n.lower()] for n in names]

    def import_notes(self, items):
        results = []
        for start in range(0, len(items), BATCH):
            payload = {"notes": items[start:start + BATCH], "skipExisting": True}
            results += self.request("/api/import/notes", "POST", payload)["results"]
        return results

    def attach(self, note_id, filename, blob, position):
        boundary = uuid.uuid4().hex
        mime = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        safe = filename.replace('"', "'").replace("\r", "").replace("\n", "")
        body = (
            f'--{boundary}\r\nContent-Disposition: form-data; name="position"\r\n\r\n{position}\r\n'
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{safe}"\r\n'
            f"Content-Type: {mime}\r\n\r\n"
        ).encode() + blob + f"\r\n--{boundary}--\r\n".encode()
        self.request(f"/api/import/notes/{note_id}/attachments", "POST", body=body,
                     content_type=f"multipart/form-data; boundary={boundary}")


def note_item(ref, title, body, tags, **extra):
    content = json.dumps(markdown_to_delta(body), ensure_ascii=False, separators=(",", ":"))
    if len(content) > MAX_CONTENT:
        raise ValueError(f"{title!r} is over Anchor's 1 MB note limit")
    return {"ref": ref[:256], "title": title[:1000], "content": content, "tagNames": unique(tags), **extra}


def memos_to_items(db_path):
    """Return (note items, {note id: [(filename, bytes)]}, missing attachment links)."""
    db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    files = {uid: (name, blob, ref) for uid, name, blob, ref in
             db.execute("SELECT uid, filename, blob, reference FROM attachment")}
    data_dir = os.path.dirname(os.path.abspath(db_path))
    iso = lambda ts: datetime.fromtimestamp(ts, timezone.utc).isoformat()
    items, attachments, missing = [], {}, []
    query = "SELECT uid, content, payload, created_ts, updated_ts, row_status, pinned FROM memo ORDER BY created_ts"
    for uid, content, payload, created, updated, status, pinned in db.execute(query):
        body, line_tags = strip_tag_lines(content)
        title, body = split_title(body, "")
        note_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"memos:{uid}"))

        def take(match):
            entry = files.get(match["uid"])
            if entry:
                name, blob, reference = entry
                # Memos records container paths; the files sit in assets/ beside the database.
                path = os.path.join(data_dir, "assets", os.path.basename(reference or ""))
                if not blob and reference and os.path.isfile(path):
                    with open(path, "rb") as handle:
                        blob = handle.read()
                if blob:
                    attachments.setdefault(note_id, []).append((name, bytes(blob)))
                    return f"(image attached: {name})"
            missing.append((title, match["uid"]))
            return match[0]

        body = re.sub(r"!\[[^\]]*\]\((?:https?://[^/)\s]+)?/file/attachments/(?P<uid>[^/)\s]+)[^)]*\)", take, body)
        tags = (json.loads(payload or "{}").get("tags") or []) + line_tags
        items.append(note_item(f"memos:{uid}", title, body, tags, id=note_id,
                               createdAt=iso(created), updatedAt=iso(updated),
                               isPinned=bool(pinned), isArchived=status == "ARCHIVED"))
    return items, attachments, missing


def front_matter_tags(text):
    """Return (text without front matter, its tags)."""
    block = re.match(r"\A---\n(.*?)\n---\n", text, flags=re.S)
    if not block:
        return text, []
    tags = []
    found = re.search(r"(?m)^tags:[ \t]*(\[.*?\]|.*(?:\n[ \t]*-[ \t]+.*)*)", block[1])
    if found:
        value = found[1].strip()
        parts = re.split(r"(?m)^[ \t]*-[ \t]+", value) if value.startswith("-") else value.strip("[]").split(",")
        tags = [t.strip().strip("\"'") for t in parts if t.strip()]
    return text[block.end():], tags


def attach_missing(api, note_id, images):
    """Upload the images the note does not already have, matched by file name."""
    if not images:
        return 0
    stored = api.request(f"/api/notes/{note_id}/attachments")
    have = {a["originalFilename"] for a in stored}
    position = max((a["position"] for a in stored), default=-1) + 1
    sent = 0
    for name, blob in images:
        if name not in have:
            api.attach(note_id, name, blob, position + sent)
            have.add(name)
            sent += 1
    return sent


def take_local_images(markdown, base_dir):
    """Swap local image links for a marker; return (body, [(filename, bytes)])."""
    files = []

    def take(match):
        target = urllib.request.url2pathname(match["target"])
        path = os.path.join(base_dir, target)
        if re.match(r"[a-z]+:", match["target"]) or not os.path.isfile(path):
            return match[0]
        with open(path, "rb") as handle:
            files.append((os.path.basename(path), handle.read()))
        return f"(image attached: {os.path.basename(path)})"

    return re.sub(r"!\[[^\]]*\]\((?P<target>[^)\s]+)\)", take, markdown), files


def migrate_memos(db_path, api, dry_run=False):
    items, attachments, missing = memos_to_items(db_path)
    print(f"memos: {len(items)} | with attachments: {len(attachments)} "
          f"({sum(map(len, attachments.values()))} files) | unresolved image links: {len(missing)}")
    if dry_run:
        return
    results = api.import_notes(items)
    count = {}
    for result in results:
        count[result["status"]] = count.get(result["status"], 0) + 1
        if result["status"] == "failed":
            print("  failed:", result["ref"], result.get("error"))
    print("import:", count)
    # Only newly created notes get files, so running this again adds no duplicates.
    created = {r["noteId"] for r in results if r["status"] == "created"}
    sent = 0
    for note_id, files in attachments.items():
        if note_id in created:
            for position, (name, blob) in enumerate(files):
                api.attach(note_id, name, blob, position)
                sent += 1
    print("attachments uploaded:", sent)


def sync_files(paths, api, tags=(), dry_run=False):
    """Create or update one note per Markdown file, matched by exact title."""
    files = []
    for path in paths:
        if os.path.isdir(path):
            for root, _, names in os.walk(path):
                files += [os.path.join(root, n) for n in sorted(names) if n.lower().endswith(".md")]
        else:
            files.append(path)
    existing, names = {}, {}
    if not dry_run:
        for note in api.notes():
            existing.setdefault(note["title"], []).append(note)
        names = {t["id"]: t["name"] for t in api.request("/api/tags")}
    for path in files:
        with open(path, encoding="utf-8") as handle:
            text = handle.read().replace("\r\n", "\n")
        text, file_tags = front_matter_tags(text)
        body, line_tags = strip_tag_lines(text)
        title, body = split_title(body, os.path.splitext(os.path.basename(path))[0])
        body, images = take_local_images(body, os.path.dirname(os.path.abspath(path)))
        item = note_item(os.path.basename(path), title, body, list(tags) + file_tags + line_tags)
        matches = existing.get(item["title"], [])
        if dry_run:
            print("would sync:", item["title"], item["tagNames"])
        elif len(matches) > 1:
            print("skipped, several notes share this title:", item["title"])
        elif matches:
            current = api.request(f"/api/notes/{matches[0]['id']}")
            have_ids = current.get("tagIds", [])
            # Keep the tags already on the note and add any new ones.
            have = [names[i] for i in have_ids if i in names]
            added = [t for t in item["tagNames"] if t.lower() not in {h.lower() for h in have}]
            change = {}
            if json.loads(current.get("content") or "null") != json.loads(item["content"]):
                # Keep the text being replaced as its own entry in the note's history.
                change.update(content=item["content"], replacesOtherEdit=True)
            if added:
                new_ids = api.tag_ids(added)
                names.update(zip(new_ids, added))
                change["tagIds"] = have_ids + new_ids
            if change:
                api.request(f"/api/notes/{current['id']}", "PATCH", change)
            sent = attach_missing(api, current["id"], images)
            print("updated:" if change or sent else "unchanged:", item["title"])
        else:
            result = api.import_notes([item])[0]
            print(f"{result['status']}:", item["title"], result.get("error") or "")
            if result["status"] == "created":
                attach_missing(api, result["noteId"], images)
                existing[item["title"]] = [{"id": result["noteId"]}]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    migrate = commands.add_parser("migrate-memos", help="Copy every memo from a Memos database")
    migrate.add_argument("database")
    sync = commands.add_parser("sync", help="Create or update notes from Markdown files or folders")
    sync.add_argument("paths", nargs="+")
    sync.add_argument("--tags", default="")
    for command in (migrate, sync):
        command.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    env = os.path.join(os.path.dirname(__file__), "..", ".env")
    if os.path.isfile(env):
        with open(env, encoding="utf-8") as handle:
            for raw in handle:
                key, sep, value = raw.strip().partition("=")
                if sep and key.startswith("ANCHOR_"):
                    os.environ.setdefault(key, value.strip("\"'"))
    api = None if args.dry_run else AnchorAPI()
    if args.command == "migrate-memos":
        migrate_memos(args.database, api, args.dry_run)
    else:
        sync_files(args.paths, api, [t for t in re.split(r"[,\s]+", args.tags) if t], args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
