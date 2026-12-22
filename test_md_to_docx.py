"""Tests for the md_to_docx cover page: reading it, and the --course / --student / --id overrides.

Run from the utilities folder:
    python -m unittest test_md_to_docx -v
Writes only into a temporary directory. The pandoc path is mocked, so pandoc is not needed.
"""

import os
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest import mock

from docx import Document

import md_to_docx as md

COVER_MD = """# Cover Page Info
TITLE: Test Paper
COURSE_CODE: CSE 905
COURSE_NAME: Deep Learning
STUDENT_NAME: Original Name
STUDENT_ID: 111
INSTRUCTOR: Dr X
DATE: 2026-12-22
PAGE_BREAK

# Heading

Some text.
"""


def docx_text(path):
    """All paragraph and table-cell text of a .docx as one string."""
    doc = Document(path)
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.extend(cell.text for cell in row.cells)
    return "\n".join(parts)


class CoverMetadataTests(unittest.TestCase):
    def test_reads_key_value_lines_until_page_break(self):
        lines = ["# Cover Page Info\n", "TITLE: A: B\n", "COURSE_CODE: CSE 1\n", "PAGE_BREAK\n", "OTHER: no\n"]
        self.assertEqual(md.read_cover_metadata(lines), {"TITLE": "A: B", "COURSE_CODE": "CSE 1"})

    def test_no_cover_block_gives_an_empty_dict(self):
        self.assertEqual(md.read_cover_metadata(["# Title\n", "KEY: value\n"]), {})


class ConvertTests(unittest.TestCase):
    def convert(self, text=COVER_MD, **kwargs):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "t.md")
            out = os.path.join(d, "t.docx")
            with open(src, "w", encoding="utf-8") as f:
                f.write(text)
            with redirect_stdout(StringIO()):
                md.convert_md_to_docx(src, out, **kwargs)
            return docx_text(out)

    def test_a_cover_page_file_converts(self):
        # used to fail with UnboundLocalError: metadata was read before it was defined
        text = self.convert()
        self.assertIn("Course Code: CSE 905", text)
        self.assertIn("Name: Original Name", text)
        self.assertIn("ID: 111", text)

    def test_overrides_replace_the_file_values(self):
        text = self.convert(cover_overrides={"COURSE_CODE": "CSE 906", "STUDENT_NAME": "Test Person", "STUDENT_ID": "999"})
        for expected in ("Course Code: CSE 906", "Name: Test Person", "ID: 999"):
            self.assertIn(expected, text)
        for gone in ("CSE 905", "Original Name", "ID: 111"):
            self.assertNotIn(gone, text)

    def test_a_partial_override_keeps_the_other_file_values(self):
        text = self.convert(cover_overrides={"COURSE_CODE": "CSE 777", "STUDENT_NAME": None, "STUDENT_ID": None})
        self.assertIn("Course Code: CSE 777", text)
        self.assertIn("Name: Original Name", text)
        self.assertIn("ID: 111", text)

    def test_empty_overrides_change_nothing(self):
        self.assertEqual(self.convert(cover_overrides={"COURSE_CODE": "", "STUDENT_NAME": None}), self.convert())

    def test_an_override_adds_a_key_the_file_does_not_have(self):
        text = self.convert(COVER_MD.replace("STUDENT_ID: 111\n", ""), cover_overrides={"STUDENT_ID": "42"})
        self.assertIn("ID: 42", text)

    def test_a_file_without_a_cover_block_says_so_and_still_converts(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "plain.md")
            with open(src, "w", encoding="utf-8") as f:
                f.write("# Plain\n\nNo cover here.\n")
            buf = StringIO()
            with mock.patch.object(md, "convert_md_to_docx_pandoc") as pandoc, redirect_stdout(buf):
                md.convert_md_to_docx(src, os.path.join(d, "o.docx"), cover_overrides={"COURSE_CODE": "CSE 777"})
            pandoc.assert_called_once()
            self.assertIn("only change a cover page", buf.getvalue())

    def test_no_note_without_overrides(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "plain.md")
            with open(src, "w", encoding="utf-8") as f:
                f.write("# Plain\n")
            buf = StringIO()
            with mock.patch.object(md, "convert_md_to_docx_pandoc"), redirect_stdout(buf):
                md.convert_md_to_docx(src, os.path.join(d, "o.docx"))
            self.assertNotIn("only change a cover page", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
