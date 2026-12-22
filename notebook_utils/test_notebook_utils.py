"""Regression tests for notebook_utils: list-style cell sources and per-template default course.

Run from the utilities folder:
    python -m unittest notebook_utils.test_notebook_utils -v
Writes only into a temporary directory.
"""

import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO

from notebook_utils import notebook_utils as nu


def _header_lines(notebook_path):
    with open(notebook_path, encoding="utf-8") as f:
        nb = json.load(f)
    return [line.strip() for line in nb["cells"][0]["source"]]


class ListSourceTests(unittest.TestCase):
    def build(self, cells):
        with tempfile.TemporaryDirectory() as d:
            cfg = os.path.join(d, "cfg.json")
            out = os.path.join(d, "out.ipynb")
            with open(cfg, "w", encoding="utf-8") as f:
                json.dump({"cells": cells}, f)
            with redirect_stdout(StringIO()):
                nu.generate_notebook(cfg, out)
            with open(out, encoding="utf-8") as f:
                return json.load(f)["cells"]

    def test_lines_without_newlines_are_separated(self):
        cells = self.build([{"cell_type": "code", "source": ["x = 1", "y = x + 1"]}])
        self.assertEqual(cells[0]["source"], ["x = 1\n", "y = x + 1"])

    def test_lines_that_already_have_newlines_are_unchanged(self):
        cells = self.build([{"cell_type": "code", "source": ["a = 1\n", "b = 2\n"]}])
        self.assertEqual(cells[0]["source"], ["a = 1\n", "b = 2\n"])

    def test_last_line_does_not_gain_a_newline(self):
        cells = self.build([{"cell_type": "markdown", "source": ["# Title\n", "text"]}])
        self.assertEqual(cells[0]["source"], ["# Title\n", "text"])

    def test_string_source_still_works(self):
        cells = self.build([{"cell_type": "code", "source": "import math\nprint(math.pi)"}])
        self.assertEqual(cells[0]["source"], ["import math\n", "print(math.pi)"])


class DefaultCourseTests(unittest.TestCase):
    def generate(self, preset, **kwargs):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "out.ipynb")
            with redirect_stdout(StringIO()):
                nu.generate_notebook(preset, out, **kwargs)
            return _header_lines(out)

    def test_pca_template_defaults_to_cse_903(self):
        header = self.generate("default-pca")
        self.assertTrue(any("**Course:** CSE 903" in line for line in header), header)

    def test_explicit_course_overrides_the_template_default(self):
        header = self.generate("default-pca", course_code="CSE 777")
        self.assertTrue(any("**Course:** CSE 777" in line for line in header), header)
        self.assertFalse(any("CSE 903" in line for line in header), header)

    def test_unknown_spec_falls_back_to_the_general_default(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = os.path.join(d, "cfg.json")
            out = os.path.join(d, "out.ipynb")
            with open(cfg, "w", encoding="utf-8") as f:
                json.dump({"cells": [{"cell_type": "markdown", "source": "**Student:** x | **Course:** y | **Roll No:** z"}]}, f)
            with redirect_stdout(StringIO()):
                nu.generate_notebook(cfg, out)
            header = _header_lines(out)
        self.assertTrue(any(f"**Course:** {nu.DEFAULT_COURSE}" in line for line in header), header)

    def test_template_defaults_match_the_templates_own_headers(self):
        self.assertEqual(nu.TEMPLATE_DEFAULT_COURSE["pca_classifier"], "CSE 903")
        self.assertEqual(nu.TEMPLATE_DEFAULT_COURSE["apriori_lab"], "CSE 906")


if __name__ == "__main__":
    unittest.main()
