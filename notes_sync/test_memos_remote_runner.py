"""Tests for memos_remote_runner: existing tags are kept when a memo is updated.

Run from the utilities folder:
    python -m unittest notes_sync.test_memos_remote_runner -v
Uses a throwaway SQLite database; nothing here touches a real Memos instance.
"""

import json
import os
import sqlite3
import tempfile
import unittest

from notes_sync import memos_remote_runner as runner


SCHEMA = """
CREATE TABLE memo (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uid TEXT, creator_id INTEGER, created_ts INTEGER, updated_ts INTEGER,
    row_status TEXT, content TEXT, visibility TEXT, pinned INTEGER, payload TEXT
)
"""


class RunnerTagTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.dir.name, "memos.db")
        self.payload = os.path.join(self.dir.name, "payload.json")
        con = sqlite3.connect(self.db)
        con.execute(SCHEMA)
        con.commit()
        con.close()

    def tearDown(self):
        self.dir.cleanup()

    def add_memo(self, content, status="NORMAL"):
        con = sqlite3.connect(self.db)
        cur = con.execute(
            "INSERT INTO memo (uid, creator_id, created_ts, updated_ts, row_status, content, visibility, pinned, payload) "
            "VALUES ('u', 1, 1, 1, ?, ?, 'PRIVATE', 0, '{}')", (status, content))
        con.commit()
        mid = cur.lastrowid
        con.close()
        return mid

    def sync(self, items, **kw):
        with open(self.payload, "w", encoding="utf-8") as f:
            json.dump(items, f)
        runner.execute_sync(self.payload, self.db, **kw)

    def row(self, mid):
        con = sqlite3.connect(self.db)
        r = con.execute("SELECT content, payload FROM memo WHERE id = ?", (mid,)).fetchone()
        con.close()
        return r

    def count(self):
        con = sqlite3.connect(self.db)
        n = con.execute("SELECT count(*) FROM memo").fetchone()[0]
        con.close()
        return n

    # -- existing memos keep their tag line ---------------------------------
    def test_existing_tag_line_is_kept_and_body_is_updated(self):
        mid = self.add_memo("# Week2\n\n#CSE907 #lecture_notes\n\nold body")
        self.sync([{"title": "Week2", "content": "# Week2\n\n#CSE907 #week2 #ethics\n\nnew body"}])
        content, payload = self.row(mid)
        self.assertEqual(content, "# Week2\n\n#CSE907 #lecture_notes\n\nnew body")
        self.assertEqual(json.loads(payload)["tags"], ["CSE907", "lecture_notes"])
        self.assertEqual(self.count(), 1)

    def test_lookup_by_memo_id_also_keeps_tags(self):
        mid = self.add_memo("# Some Title\n\n#CSE905 #cnn\n\nold")
        self.sync([{"title": "Other Name", "memo_id": mid, "content": "# Other Name\n\n#generated\n\nnew"}])
        content, _ = self.row(mid)
        self.assertEqual(content, "# Other Name\n\n#CSE905 #cnn\n\nnew")

    def test_explicit_tags_are_added_to_the_existing_line(self):
        mid = self.add_memo("# N\n\n#CSE907 #lecture_notes\n\nold")
        self.sync([{"title": "N", "content": "# N\n\n#CSE907 #midterm\n\nnew", "explicit_tags": "#CSE907 #midterm"}])
        content, payload = self.row(mid)
        self.assertEqual(content, "# N\n\n#CSE907 #lecture_notes #midterm\n\nnew")
        self.assertEqual(json.loads(payload)["tags"], ["CSE907", "lecture_notes", "midterm"])

    def test_existing_memo_without_a_tag_line_takes_the_generated_one(self):
        mid = self.add_memo("# N\n\nplain body")
        self.sync([{"title": "N", "content": "# N\n\n#CSE907 #week1\n\nnew"}])
        self.assertEqual(self.row(mid)[0], "# N\n\n#CSE907 #week1\n\nnew")

    def test_incoming_without_a_tag_line_gets_the_existing_one(self):
        mid = self.add_memo("# N\n\n#keep_me\n\nold")
        self.sync([{"title": "N", "content": "# N\n\nnew body only"}])
        self.assertEqual(self.row(mid)[0], "# N\n\n#keep_me\n\nnew body only")

    def test_hashtag_line_deep_in_the_body_is_not_mistaken_for_the_tag_line(self):
        mid = self.add_memo("# N\n\nintro text\n\n#not_a_header_tag #in_body\n\nmore")
        self.sync([{"title": "N", "content": "# N\n\n#fresh\n\nintro text\n\nmore"}])
        self.assertEqual(self.row(mid)[0], "# N\n\n#fresh\n\nintro text\n\nmore")

    # -- unchanged behaviour ------------------------------------------------
    def test_new_memo_gets_the_generated_tags(self):
        self.sync([{"title": "Brand New", "content": "# Brand New\n\n#CSE903 #fresh\n\nbody"}])
        con = sqlite3.connect(self.db)
        content, payload = con.execute("SELECT content, payload FROM memo").fetchone()
        con.close()
        self.assertEqual(content, "# Brand New\n\n#CSE903 #fresh\n\nbody")
        self.assertEqual(json.loads(payload)["tags"], ["CSE903", "fresh"])

    def test_title_match_is_exact_and_ignores_archived_memos(self):
        a = self.add_memo("# Adversarial Search Theory (from Windows PC)\n\n#a\n\nx")
        self.add_memo("# Adversarial Search Theory\n\n#old\n\nx", status="ARCHIVED")
        self.sync([{"title": "Adversarial Search Theory", "content": "# Adversarial Search Theory\n\n#b\n\ny"}])
        self.assertEqual(self.count(), 3)  # inserted as a new memo, nothing overwritten
        self.assertEqual(self.row(a)[0], "# Adversarial Search Theory (from Windows PC)\n\n#a\n\nx")

    def test_replace_tags_flag_restores_the_old_behaviour(self):
        mid = self.add_memo("# N\n\n#CSE907 #lecture_notes\n\nold")
        self.sync([{"title": "N", "content": "# N\n\n#CSE907 #week1\n\nnew"}], replace_tags=True)
        self.assertEqual(self.row(mid)[0], "# N\n\n#CSE907 #week1\n\nnew")

    def test_running_twice_changes_nothing_the_second_time(self):
        mid = self.add_memo("# N\n\n#CSE907 #lecture_notes\n\nold")
        item = [{"title": "N", "content": "# N\n\n#CSE907 #week1\n\nnew"}]
        self.sync(item)
        first = self.row(mid)[0]
        self.sync(item)
        self.assertEqual(self.row(mid)[0], first)

    def test_unknown_memo_id_does_not_create_or_change_anything(self):
        self.add_memo("# N\n\n#x\n\nold")
        self.sync([{"title": "Ghost", "memo_id": 999, "content": "# Ghost\n\n#y\n\nbody"}])
        self.assertEqual(self.count(), 1)


class MergeTagsUnitTests(unittest.TestCase):
    def test_crlf_free_simple_case(self):
        self.assertEqual(
            runner.merge_tags("# T\n\n#a #b\n\nx", "# T\n\n#c\n\ny"),
            "# T\n\n#a #b\n\ny")

    def test_explicit_tags_already_present_are_not_duplicated(self):
        self.assertEqual(
            runner.merge_tags("# T\n\n#a #b\n\nx", "# T\n\n#a\n\ny", explicit_tags="#a #b"),
            "# T\n\n#a #b\n\ny")


if __name__ == "__main__":
    unittest.main()
