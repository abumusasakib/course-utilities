"""Tests for keeping an Inkstone note's existing tags when the sync updates it.

Run from the utilities folder:
    python -m unittest notes_sync.test_inkstone_tags -v
Uses a fake Inkstone client: no network, no credentials, nothing is written anywhere but a
temporary folder.
"""

import os
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest import mock

from notes_sync import sync_pipeline as sp


class FakeClient:
    """Just enough of InkstoneClient for the sync functions."""

    def __init__(self, notes=None, contents=None):
        self.notes = notes or []
        self.contents = contents or {}
        self.updated = []
        self.created = []

    def list_notes(self, *args, **kwargs):
        return list(self.notes)

    def get_note(self, note_id):
        return {"content": self.contents.get(note_id, ""), "rev": 1}

    def update_note(self, note_id, content, title=None, folder_id=None):
        self.updated.append({"id": note_id, "content": content, "title": title})
        return {}

    def create_note(self, title, content, folder_id=None):
        self.created.append({"title": title, "content": content})
        return {"id": "new1"}

    def list_attachments(self, limit=50):
        return []

    def list_folders(self):
        return []

    def create_folder(self, name, parent_id=None):
        return {"id": "f1"}

    def organize_note(self, *args, **kwargs):
        return {}


class SplitFrontMatterTests(unittest.TestCase):
    def test_inline_list(self):
        tags, other, body = sp.split_front_matter("---\ntags: [CSE907, lecture_notes]\n---\n\n# T\n")
        self.assertEqual(tags, ["CSE907", "lecture_notes"])
        self.assertEqual(other, [])
        self.assertEqual(body, "# T\n")

    def test_block_list_and_other_lines(self):
        text = "---\ntitle: Hello\ntags:\n  - a\n  - b\nstarred: true\n---\nbody"
        tags, other, body = sp.split_front_matter(text)
        self.assertEqual(tags, ["a", "b"])
        self.assertEqual(other, ["title: Hello", "starred: true"])
        self.assertEqual(body, "body")

    def test_comma_separated_and_quotes_and_hashes(self):
        tags, _, _ = sp.split_front_matter('---\ntags: "#a", \'b\', c\n---\nx')
        self.assertEqual(tags, ["a", "b", "c"])

    def test_no_front_matter(self):
        self.assertEqual(sp.split_front_matter("# Just a note\n"), ([], [], "# Just a note\n"))

    def test_horizontal_rule_is_not_front_matter(self):
        text = "---\n\nsome text\n\n---\n"
        tags, other, body = sp.split_front_matter(text)
        self.assertEqual(tags, [])
        self.assertIn("some text", body + "".join(other))

    def test_windows_line_endings(self):
        tags, _, body = sp.split_front_matter("---\r\ntags: [a, b]\r\n---\r\n\r\nbody")
        self.assertEqual(tags, ["a", "b"])
        self.assertEqual(body, "body")


class MergeTests(unittest.TestCase):
    def test_existing_tags_are_kept_and_body_replaced(self):
        existing = "---\ntags: [lecture_notes, CSE907]\n---\n\nold body"
        out = sp.merge_inkstone_tags(existing, "new body\n", fallback_tags=["generated"])
        self.assertEqual(out, "---\ntags: [lecture_notes, CSE907]\n---\n\nnew body\n")
        self.assertNotIn("generated", out)

    def test_explicit_tags_are_added_without_duplicates(self):
        existing = "---\ntags: [lecture_notes, CSE907]\n---\n\nold"
        out = sp.merge_inkstone_tags(existing, "b", explicit_tags=["cse907", "midterm"])
        self.assertIn("tags: [lecture_notes, CSE907, midterm]", out)

    def test_untagged_note_gets_the_fallback_tags(self):
        out = sp.merge_inkstone_tags("no tags here", "b", fallback_tags=["generated-1", "generated-2"])
        self.assertEqual(out, "---\ntags: [generated-1, generated-2]\n---\n\nb")

    def test_other_front_matter_lines_are_preserved(self):
        existing = "---\ntags: [a]\nstarred: true\n---\n\nold"
        out = sp.merge_inkstone_tags(existing, "b")
        self.assertEqual(out, "---\ntags: [a]\nstarred: true\n---\n\nb")

    def test_no_tags_anywhere_gives_just_the_body(self):
        self.assertEqual(sp.merge_inkstone_tags("old", "b"), "b")


class SyncFunctionTests(unittest.TestCase):
    def run_folder_sync(self, fake, files, tags=None):
        with tempfile.TemporaryDirectory() as d:
            for name, text in files.items():
                with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                    f.write(text)
            with mock.patch.object(sp, "InkstoneClient", return_value=fake), \
                 mock.patch.object(sp, "extract_topic_tags_from_text", return_value=["generated-tag"]), \
                 redirect_stdout(StringIO()):
                sp.sync_local_to_inkstone(d, tags, None, None, "http://example.invalid", "test-key")

    def test_existing_note_keeps_its_tags_in_a_folder_sync(self):
        fake = FakeClient(
            notes=[{"id": "n1", "title": "Lecture One", "folder_id": None, "rev": 1}],
            contents={"n1": "---\ntags: [lecture_notes, CSE907]\n---\n\nold body"},
        )
        self.run_folder_sync(fake, {"Lecture_One.md": "# Lecture One\n\nnew body\n"})
        self.assertEqual(len(fake.updated), 1)
        sent = fake.updated[0]["content"]
        self.assertTrue(sent.startswith("---\ntags: [lecture_notes, CSE907]\n---\n"), sent)
        self.assertIn("new body", sent)
        self.assertNotIn("generated-tag", sent)

    def test_cli_tags_are_added_to_an_existing_note(self):
        fake = FakeClient(
            notes=[{"id": "n1", "title": "Lecture One", "folder_id": None, "rev": 1}],
            contents={"n1": "---\ntags: [lecture_notes]\n---\n\nold"},
        )
        self.run_folder_sync(fake, {"Lecture_One.md": "# L\n\nnew\n"}, tags="CSE905,lecture_notes")
        self.assertIn("tags: [lecture_notes, CSE905]", fake.updated[0]["content"])

    def test_new_note_still_gets_generated_tags(self):
        fake = FakeClient()
        self.run_folder_sync(fake, {"Brand_New.md": "# Brand New\n\ntext\n"})
        self.assertEqual(len(fake.created), 1)
        self.assertTrue(fake.created[0]["content"].startswith("---\ntags: [generated-tag]\n---\n"))

    def test_existing_untagged_note_gets_generated_tags(self):
        fake = FakeClient(
            notes=[{"id": "n1", "title": "Plain", "folder_id": None, "rev": 1}],
            contents={"n1": "just text"},
        )
        self.run_folder_sync(fake, {"Plain.md": "# Plain\n\nnew\n"})
        self.assertTrue(fake.updated[0]["content"].startswith("---\ntags: [generated-tag]\n---\n"))

    def run_single(self, fake, text, **kwargs):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "Note_Name.md")
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            with mock.patch.object(sp, "InkstoneClient", return_value=fake), redirect_stdout(StringIO()):
                sp.sync_single_note_to_inkstone(path, url="http://example.invalid", key="test-key", **kwargs)

    def test_single_note_by_id_keeps_existing_tags(self):
        fake = FakeClient(contents={"n1": "---\ntags: [lecture_notes]\n---\n\nold"})
        self.run_single(fake, "# New text\n", note_id="n1")
        self.assertEqual(fake.updated[0]["content"], "---\ntags: [lecture_notes]\n---\n\n# New text\n")

    def test_single_note_by_id_adds_cli_tags(self):
        fake = FakeClient(contents={"n1": "---\ntags: [lecture_notes]\n---\n\nold"})
        self.run_single(fake, "# New text\n", note_id="n1", tags="midterm")
        self.assertIn("tags: [lecture_notes, midterm]", fake.updated[0]["content"])
        self.assertEqual(fake.updated[0]["content"].count("tags:"), 1)

    def test_single_note_found_by_title_keeps_existing_tags(self):
        fake = FakeClient(
            notes=[{"id": "n9", "title": "Note Name", "folder_id": None, "rev": 1}],
            contents={"n9": "---\ntags: [kept]\n---\n\nold"},
        )
        self.run_single(fake, "# fresh\n")
        self.assertEqual(fake.updated[0]["id"], "n9")
        self.assertTrue(fake.updated[0]["content"].startswith("---\ntags: [kept]\n---\n"))

    def test_single_note_without_tags_does_not_wipe_them(self):
        # before the fix, text with no front matter replaced the whole note and the tags vanished
        fake = FakeClient(contents={"n1": "---\ntags: [important]\n---\n\nold"})
        self.run_single(fake, "plain text with no front matter", note_id="n1")
        self.assertIn("tags: [important]", fake.updated[0]["content"])


if __name__ == "__main__":
    unittest.main()
