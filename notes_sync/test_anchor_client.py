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
            {"insert": "`x*y*`"}, {"insert": "\n"}])

    def test_table_and_fence_become_code_blocks(self):
        blocks = [o for o in ops("|a|\n```py\n**x**\n```") if o.get("attributes")]
        self.assertEqual(len(blocks), 2)
        self.assertIn({"insert": "**x**"}, ops("```\n**x**\n```"))

    def test_tag_lines_leave_the_body(self):
        body, tags = anchor.strip_tag_lines("# T\ntext\n#a #b\n```\n#include\n```")
        self.assertEqual(tags, ["a", "b"])
        self.assertIn("#include", body)


    def test_front_matter_tags(self):
        for block in ("tags: [a, 'b']", "tags:\n  - a\n  - b", "title: x\ntags: a, b"):
            self.assertEqual(anchor.front_matter_tags(f"---\n{block}\n---\nbody\n"), ("body\n", ["a", "b"]))


class FakeAPI:
    def __init__(self, notes, content=None, attachments=()):
        self.stored, self.calls = notes, []
        self.content, self.attachments = content, list(attachments)

    def notes(self):
        return self.stored

    def tag_ids(self, names):
        return [f"id-{n}" for n in names]

    def import_notes(self, items):
        self.calls.append(("import", items[0]["title"]))
        return [{"status": "created", "noteId": "n1"}]

    def attach(self, note_id, name, blob, position):
        self.calls.append(("attach", name, position))

    def request(self, path, method="GET", data=None):
        if method == "PATCH":
            self.calls.append(("patch", data))
        if path == "/api/tags":
            return [{"id": "t1", "name": "kept"}]
        if path.endswith("/attachments"):
            return self.attachments
        return {"id": "n9", "tagIds": ["t1"], "content": self.content}


class SyncTest(unittest.TestCase):
    def sync(self, api, text, tags=("new",)):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, "pic.png"), "wb") as handle:
                handle.write(b"png")
            path = os.path.join(folder, "note.md")
            with open(path, "w") as handle:
                handle.write(text)
            anchor.sync_files([path], api, list(tags))

    def test_new_note_uploads_its_image(self):
        api = FakeAPI([])
        self.sync(api, "# Hello\n![p](pic.png)\n")
        self.assertEqual(api.calls, [("import", "Hello"), ("attach", "pic.png", 0)])

    def test_update_keeps_tags_and_history(self):
        api = FakeAPI([{"id": "n9", "title": "Hello"}])
        self.sync(api, "# Hello\nchanged\n")
        patch = api.calls[0][1]
        self.assertEqual(patch["tagIds"], ["t1", "id-new"])
        self.assertTrue(patch["replacesOtherEdit"])

    def test_unchanged_note_is_not_written(self):
        content = anchor.note_item("r", "Hello", "same", [])["content"]
        api = FakeAPI([{"id": "n9", "title": "Hello"}], content)
        self.sync(api, "# Hello\nsame\n", tags=())
        self.assertEqual(api.calls, [])

    def test_update_uploads_only_missing_images(self):
        content = anchor.note_item("r", "Hello", "(image attached: pic.png)", [])["content"]
        note = [{"id": "n9", "title": "Hello"}]
        api = FakeAPI(note, content, [{"originalFilename": "old.png", "position": 0}])
        self.sync(api, "# Hello\n![p](pic.png)\n", tags=())
        self.assertEqual(api.calls, [("attach", "pic.png", 1)])
        api = FakeAPI(note, content, [{"originalFilename": "pic.png", "position": 0}])
        self.sync(api, "# Hello\n![p](pic.png)\n", tags=())
        self.assertEqual(api.calls, [])

    def test_partial_title_does_not_match(self):
        api = FakeAPI([{"id": "n9", "title": "Hello world"}])
        self.sync(api, "# Hello\n")
        self.assertEqual(api.calls, [("import", "Hello")])


if __name__ == "__main__":
    unittest.main()
