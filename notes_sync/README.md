# Notes Synchronization & Thread Analysis Utilities

A suite of modular, reusable CLI utilities for interacting with **Inkstone**, **Memos** (Orange Pi / Linux host), and **AI Assistant History DBs**.

---

## 1. `memos_client.py`
A comprehensive client for self-hosted [Memos](https://usememos.com/) instances, supporting both the HTTP REST API and direct SQLite database interaction (to bypass the 8,192-character API payload restriction).

### Features:
- List memos with search limits.
- Post memos via REST API.
- Direct-insert arbitrarily long notes into SQLite DB (`memos_prod.db`).
- Bulk-tag existing memos by keyword match.

### Examples:
```bash
# List memos via API
python memos_client.py list --url http://100.115.216.109:5230 --token memos_pat_xxx

# Post a short memo
python memos_client.py post "Lecture 3 completed #CSE907" --url http://... --token ...

# Direct SQLite injection for large Markdown files (no 8KB limit)
python memos_client.py import-file note.md --title "Course Notes" --tags "#CSE907" --sqlite-path /opt/memos/data/memos_prod.db

# Tag existing notes in SQLite
python memos_client.py tag --match "CSE907" --tags "#CSE907 #lecture_notes" --sqlite-path /opt/memos/data/memos_prod.db
```

---

## 2. `inkstone_client.py`
A client for the Inkstone Cloudflare Worker REST API.

### Features:
- Create, list, edit, and organize notes.
- Folder management: list hierarchy, create nested folders.
- Safe YAML frontmatter tag injection and revision tracking.

### Examples:
```bash
# Set environment variables
export INKSTONE_URL="https://inkstone.<user>.workers.dev"
export INKSTONE_API_KEY="ink_xxx"

# List notes
python inkstone_client.py list --limit 10

# Create a folder
python inkstone_client.py create-folder "CSE907"

# Create a note with tags under a folder
python inkstone_client.py create "Week 1 Notes" --file ./week1.md --tags "CSE907,lecture-notes" --folder-id <FOLDER_ID>

# Move note to folder
python inkstone_client.py move <NOTE_ID> <FOLDER_ID>
```

---

## 3. `sync_pipeline.py`
High-level orchestrator for end-to-end multi-platform note synchronization.

### Features:
- Sync an entire folder of local `.md` documents directly to Inkstone (creating folders and YAML tags automatically).
- Sync local `.md` documents to Orange Pi Memos directly via SSH SQLite injection (bypassing the 8KB limit).

### Examples:
```bash
# Sync local folder to Inkstone
python sync_pipeline.py local-to-inkstone \
  --dir "D:/courses/pmaide/cse907/lecture notes" \
  --folder "Lecture Notes" \
  --tags "CSE907,lecture-notes" \
  --url "https://inkstone.<user>.workers.dev" \
  --key "ink_xxx"

# Sync local folder to Orange Pi Memos via SSH
python sync_pipeline.py local-to-memos \
  --dir "D:/courses/pmaide/cse907/lecture notes" \
  --tags "#CSE907 #lecture_notes" \
  --ssh-host "100.115.216.109" \
  --ssh-key "~/.ssh/id_ed25519"
```

### Tags in Memos (existing memos keep theirs)
When a memo already exists (matched by its exact `# Title` heading), `local-to-memos` updates its text but **keeps the tag line it already has**, the hashtag-only line under the heading. Tags you pass with `--tags` are added to that line if it lacks them. A memo that does not exist yet gets the generated (or `--tags`) tag line.

`memos_remote_runner.py --replace-tags` restores the old behaviour (generated tags replace the existing line). Tests, using a throwaway database only: `python -m unittest notes_sync.test_memos_remote_runner -v`.

### Tags in Inkstone (existing notes keep theirs)
Inkstone keeps tags in YAML front matter at the top of a note (`tags: [CSE907, lecture_notes]`). When a note already exists (matched by title), `local-to-inkstone` and `note-to-inkstone` update its text but **keep the tags it already has**, and any other front matter lines. Tags you pass with `--tags` are added when missing (compared without regard to case). Generated tags are used only for a new note, or for an existing note that has no tags yet. The note's tags are read from Inkstone just before the update, so tags you edited in Inkstone since the last sync are not lost. There is no flag to turn this off.

Tests, using a fake client with no network: `python -m unittest notes_sync.test_inkstone_tags -v`.

---

### Anchor
`sync_pipeline.py to-anchor` (or `anchor_client.py sync`) creates or updates one Anchor note per Markdown file. It needs `ANCHOR_URL` and `ANCHOR_TOKEN` in `.env`.

```bash
python sync_pipeline.py to-anchor "D:/courses/pmaide/cse907/lecture notes" --tags "CSE907,lecture-notes"
python anchor_client.py migrate-memos memos_prod.db --dry-run   # copy all memos; safe to run again
```

- A note is matched by its exact title (the leading `# Heading`, else the file name). Titles shared by several notes are skipped.
- An update replaces the note's text and keeps its tags; the replaced text stays in the note's history. Unchanged notes are not written.
- Hashtag-only lines and front matter `tags:` become tags.
- Anchor has no tables, math or inline code: tables are kept as code blocks, and LaTeX and `backticks` stay as written.
- Local images are uploaded if the note has no attachment with the same file name; a changed image under the same name is not replaced.
- `migrate-memos` expects the Memos `assets/` folder next to the database. It never overwrites a note it already copied.

Tests, no network: `python -m unittest notes_sync.test_anchor_client -v`.

---

## 4. `thread_search.py`
Tool to search, analyze, and mine historical AI assistant conversations (Codex / Antigravity thread databases or text dumps).

### Features:
- Search SQLite database tables (`thread_items`) for keywords or topics.
- Dump entire thread turn histories into readable `.txt` files.
- Scan logs or text files for URLs, credentials, or regex patterns.

### Examples:
```bash
# Search thread items database
python thread_search.py db-search --db ~/.codex/thread_history_1.sqlite --query "inkstone"

# Dump full dialogue for a thread
python thread_search.py dump-thread --db ~/.codex/thread_history_1.sqlite --thread-id 01a13df7-ffe0-75d1-9e33-08eb3daed67a --output thread.txt

# Extract URLs from transcript
python thread_search.py scan-text transcript.txt --pattern "https?://[^\s\"'<>]+"
```
