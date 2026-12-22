import json
import os
import tempfile
import unittest

from notes_sync import anchor_client as anchor


def ops(markdown):
    return anchor.markdown_to_delta(markdown)["ops"]


class ConvertTest(unittest.TestCase):
    def test_math_and_code_are_not_reparsed(self):
        self.assertEqual(ops("$a_i * b_i$ `x*y*`"), [
            {"insert": "$a_i * b_i$"}, {"insert": " "},
            {"insert": "x*y*", "attributes": {"code": True}}, {"insert": "\n"}])

    def test_table_and_fence_become_code_blocks(self):
        blocks = [o for o in ops("|a|\n```py\n**x**\n```") if o.get("attributes")]
        self.assertEqual(len(blocks), 2)
        self.assertIn({"insert": "**x**"}, ops("```\n**x**\n```"))

    def test_tag_lines_leave_the_body(self):
        body, tags = anchor.strip_tag_lines("# T\ntext\n#a #b\n```\n#include\n```")
        self.assertEqual(tags, ["a", "b"])
        self.assertIn("#include", body)


class FakeAPI:
    def __init__(self, notes):
        self.stored, self.calls = notes, []

    def notes(self):
        return self.stored

    def tag_ids(self, names):
        return [f"id-{n}" for n in names]

    def import_notes(self, items):
        self.calls.append(("import", items[0]["title"]))
        return [{"status": "created", "noteId": "n1"}]

    def attach(self, *args):
        self.calls.append(("attach", args[1]))

    def request(self, path, method="GET", data=None):
        if method == "PATCH":
            self.calls.append(("patch", data["tagIds"]))
        if path == "/api/tags":
            return [{"id": "t1", "name": "kept"}]
        return {"id": "n9", "tagIds": ["t1"]}


class SyncTest(unittest.TestCase):
    def sync(self, api, text):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, "pic.png"), "wb") as handle:
                handle.write(b"png")
            path = os.path.join(folder, "note.md")
            with open(path, "w") as handle:
                handle.write(text)
            anchor.sync_files([path], api, ["new"])

    def test_new_note_uploads_its_image(self):
        api = FakeAPI([])
        self.sync(api, "# Hello\n![p](pic.png)\n")
        self.assertEqual(api.calls, [("import", "Hello"), ("attach", "pic.png")])

    def test_update_keeps_existing_tags(self):
        api = FakeAPI([{"id": "n9", "title": "Hello"}])
        self.sync(api, "# Hello\nchanged\n")
        self.assertEqual(api.calls, [("patch", ["id-kept", "id-new"])])

    def test_partial_title_does_not_match(self):
        api = FakeAPI([{"id": "n9", "title": "Hello world"}])
        self.sync(api, "# Hello\n")
        self.assertEqual(api.calls, [("import", "Hello")])


if __name__ == "__main__":
    unittest.main()
