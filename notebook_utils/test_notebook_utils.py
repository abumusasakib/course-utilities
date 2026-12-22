"""Regression tests for notebook_utils: list-style cell sources and per-template default course.

Run from the utilities folder:
    python -m unittest notebook_utils.test_notebook_utils -v
Writes only into a temporary directory.
"""

import json
import os
import subprocess
import sys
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


class CourseLineTests(unittest.TestCase):
    """--course also updates a '**Course:** CODE: Title' line, but only when it is given."""

    APRIORI_LINE = "**Course:** CSE 906: Advanced Data Mining / Pattern Mining  "

    def make(self, preset, **kwargs):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "out.ipynb")
            with redirect_stdout(StringIO()):
                nu.generate_notebook(preset, out, **kwargs)
            with open(out, encoding="utf-8") as f:
                return json.load(f)["cells"]

    def spec_cells(self, cells, **kwargs):
        with tempfile.TemporaryDirectory() as d:
            cfg = os.path.join(d, "cfg.json")
            out = os.path.join(d, "out.ipynb")
            with open(cfg, "w", encoding="utf-8") as f:
                json.dump({"cells": cells}, f)
            with redirect_stdout(StringIO()):
                nu.generate_notebook(cfg, out, **kwargs)
            with open(out, encoding="utf-8") as f:
                return json.load(f)["cells"]

    def header_lines(self, cells):
        return [line.rstrip("\n") for line in cells[0]["source"]]

    def test_apriori_header_follows_an_explicit_course(self):
        header = self.header_lines(self.make("apriori-lab", course_code="CSE 777"))
        self.assertIn("**Course:** CSE 777: Advanced Data Mining / Pattern Mining  ", header)
        self.assertNotIn(self.APRIORI_LINE, header)

    def test_apriori_default_output_is_unchanged(self):
        self.assertIn(self.APRIORI_LINE, self.header_lines(self.make("apriori-lab")))

    def test_apriori_explicit_default_course_gives_the_same_notebook(self):
        self.assertEqual(self.make("apriori-lab"), self.make("apriori-lab", course_code="CSE 906"))

    def test_only_the_course_line_changes_in_apriori(self):
        a = self.make("apriori-lab")
        b = self.make("apriori-lab", course_code="CSE 777")
        changed = [(x, y) for x, y in zip(a, b) if x != y]
        self.assertEqual(len(changed), 1)
        self.assertEqual(len(a), len(b))

    def test_custom_spec_course_line_is_kept_without_an_explicit_course(self):
        cells = self.spec_cells([{"cell_type": "markdown", "source": "**Course:** CSE 903: Networks\nmore"}])
        self.assertEqual(cells[0]["source"], ["**Course:** CSE 903: Networks\n", "more"])

    def test_custom_spec_course_line_follows_an_explicit_course(self):
        cells = self.spec_cells([{"cell_type": "markdown", "source": "**Course:** CSE 903: Networks\nmore"}],
                                course_code="CSE 777")
        self.assertEqual(cells[0]["source"], ["**Course:** CSE 777: Networks\n", "more"])

    def test_code_cells_are_never_rewritten(self):
        cells = self.spec_cells([{"cell_type": "code", "source": "print('**Course:** CSE 903: x')"}],
                                course_code="CSE 777")
        self.assertIn("CSE 903", "".join(cells[0]["source"]))

    def test_a_course_line_without_a_code_is_left_alone(self):
        cells = self.spec_cells([{"cell_type": "markdown", "source": "**Course:** Advanced Data Mining"}],
                                course_code="CSE 777")
        self.assertEqual("".join(cells[0]["source"]), "**Course:** Advanced Data Mining")

    def test_student_header_still_works_next_to_a_course_line(self):
        text = "**Student:** x | **Course:** CSE 1 | **Roll No:** 1\n**Course:** CSE 903: Networks"
        cells = self.spec_cells([{"cell_type": "markdown", "source": text}], course_code="CSE 777")
        lines = "".join(cells[0]["source"]).splitlines()
        self.assertIn("**Course:** CSE 777 |", lines[0])
        self.assertEqual(lines[1], "**Course:** CSE 777: Networks")

    def test_apply_course_code_keeps_endings_and_trailing_spaces(self):
        out = nu.apply_course_code("**Course:** CSE 906: T  \r\nkeep\r\n", "CSE 777")
        self.assertEqual(out, "**Course:** CSE 777: T  \r\nkeep\r\n")


class StudentLineTests(unittest.TestCase):
    """--student / --roll add a student line to a course-only header, but only when given."""

    COURSE_LINE = "**Course:** CSE 906: Advanced Data Mining / Pattern Mining  "

    def make(self, preset, **kwargs):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "out.ipynb")
            with redirect_stdout(StringIO()):
                nu.generate_notebook(preset, out, **kwargs)
            with open(out, encoding="utf-8") as f:
                return json.load(f)["cells"]

    def spec_cells(self, cells, **kwargs):
        with tempfile.TemporaryDirectory() as d:
            cfg = os.path.join(d, "cfg.json")
            out = os.path.join(d, "out.ipynb")
            with open(cfg, "w", encoding="utf-8") as f:
                json.dump({"cells": cells}, f)
            with redirect_stdout(StringIO()):
                nu.generate_notebook(cfg, out, **kwargs)
            with open(out, encoding="utf-8") as f:
                return json.load(f)["cells"]

    def header(self, cells):
        return [line.rstrip("\n") for line in cells[0]["source"]]

    def test_apriori_student_goes_right_after_the_course_line(self):
        header = self.header(self.make("apriori-lab", student_name="Test Person"))
        i = header.index(self.COURSE_LINE)
        self.assertEqual(header[i + 1], "**Student:** Test Person | **Roll No:** 10034  ")

    def test_apriori_roll_alone_uses_the_default_name(self):
        header = self.header(self.make("apriori-lab", roll_no="99"))
        self.assertIn("**Student:** Abu Musa Sakib | **Roll No:** 99  ", header)

    def test_apriori_default_has_no_student_line(self):
        self.assertFalse(any("**Student:**" in l for l in self.header(self.make("apriori-lab"))))

    def test_apriori_all_three_options_together(self):
        header = self.header(self.make("apriori-lab", student_name="A B", roll_no="7", course_code="CSE 777"))
        i = header.index("**Course:** CSE 777: Advanced Data Mining / Pattern Mining  ")
        self.assertEqual(header[i + 1], "**Student:** A B | **Roll No:** 7  ")

    def test_only_the_header_cell_changes(self):
        a = self.make("apriori-lab")
        b = self.make("apriori-lab", student_name="Test Person", roll_no="99")
        self.assertEqual(len(a), len(b))
        self.assertEqual([i for i, (x, y) in enumerate(zip(a, b)) if x != y], [0])

    def test_pca_header_is_rewritten_not_duplicated(self):
        header = self.header(self.make("default-pca", student_name="Test Person", roll_no="99"))
        student_lines = [l for l in header if "**Student:**" in l]
        self.assertEqual(student_lines, ["**Student:** Test Person | **Course:** CSE 903 | **Roll No:** 99"])

    def test_a_header_with_a_student_line_does_not_add_one_to_a_later_cell(self):
        cells = self.spec_cells([
            {"cell_type": "markdown", "source": "**Student:** x | **Course:** CSE 1 | **Roll No:** 1"},
            {"cell_type": "markdown", "source": "**Course:** CSE 903: Part two"},
        ], student_name="Test Person")
        self.assertNotIn("**Student:**", "".join(cells[1]["source"]))

    def test_only_the_first_course_header_gets_a_student_line(self):
        cells = self.spec_cells([
            {"cell_type": "markdown", "source": "**Course:** CSE 903: One"},
            {"cell_type": "markdown", "source": "**Course:** CSE 903: Two"},
        ], student_name="Test Person")
        self.assertIn("**Student:**", "".join(cells[0]["source"]))
        self.assertNotIn("**Student:**", "".join(cells[1]["source"]))

    def test_custom_spec_is_untouched_without_student_or_roll(self):
        cells = self.spec_cells([{"cell_type": "markdown", "source": "**Course:** CSE 903: One\ntext"}])
        self.assertEqual(cells[0]["source"], ["**Course:** CSE 903: One\n", "text"])

    def test_code_cells_and_cells_without_a_course_line_are_untouched(self):
        cells = self.spec_cells([
            {"cell_type": "code", "source": "print('**Course:** CSE 903')"},
            {"cell_type": "markdown", "source": "# Title only"},
        ], student_name="Test Person")
        self.assertNotIn("**Student:**", "".join(cells[0]["source"]) + "".join(cells[1]["source"]))

    def test_course_line_as_the_last_line_without_a_line_ending(self):
        text, inserted = nu.add_student_line("# T\n**Course:** CSE 906: X", "A", "1")
        self.assertTrue(inserted)
        self.assertEqual(text, "# T\n**Course:** CSE 906: X\n**Student:** A | **Roll No:** 1")

    def test_add_student_line_keeps_windows_line_endings_and_trailing_spaces(self):
        text, _ = nu.add_student_line("**Course:** CSE 906: X  \r\nmore\r\n", "A", "1")
        self.assertEqual(text, "**Course:** CSE 906: X  \r\n**Student:** A | **Roll No:** 1  \r\nmore\r\n")

    def test_add_student_line_does_nothing_without_a_course_line_or_with_a_student_line(self):
        self.assertEqual(nu.add_student_line("# T\ntext", "A", "1"), ("# T\ntext", False))
        s = "**Student:** x | **Course:** CSE 1 | **Roll No:** 1"
        self.assertEqual(nu.add_student_line(s, "A", "1"), (s, False))


class TemplateRegistryTests(unittest.TestCase):
    """Every template folder is registered, and the trade_misinvoicing template works."""

    def folders(self):
        return sorted(p.name for p in nu.TEMPLATES_DIR.iterdir() if (p / "notebook_spec.json").exists())

    def test_every_template_folder_has_a_default_course_and_an_alias(self):
        for name in self.folders():
            self.assertIn(name, nu.TEMPLATE_DEFAULT_COURSE, f"{name}: add it to TEMPLATE_DEFAULT_COURSE")
            self.assertIn(name, nu.PRESET_ALIASES.values(), f"{name}: add an alias to PRESET_ALIASES")

    def test_every_alias_points_at_a_real_template_folder(self):
        for alias, folder in nu.PRESET_ALIASES.items():
            self.assertTrue((nu.TEMPLATES_DIR / folder / "notebook_spec.json").exists(), f"{alias} -> {folder}")

    def test_every_default_course_belongs_to_a_template(self):
        for name in nu.TEMPLATE_DEFAULT_COURSE:
            self.assertIn(name, self.folders())

    def make(self, preset, **kwargs):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "out.ipynb")
            with redirect_stdout(StringIO()):
                nu.generate_notebook(preset, out, **kwargs)
            with open(out, encoding="utf-8") as f:
                return json.load(f)["cells"]

    def test_all_trade_misinvoicing_aliases_give_the_same_notebook(self):
        base = self.make("trade-misinvoicing")
        self.assertEqual(self.make("trade_misinvoicing"), base)
        self.assertEqual(self.make("tbml"), base)

    def test_trade_misinvoicing_shape_and_course(self):
        cells = self.make("tbml")
        self.assertEqual(len(cells), 31)
        self.assertEqual(sum(c["cell_type"] == "code" for c in cells), 15)
        self.assertTrue(all(c["outputs"] == [] for c in cells if c["cell_type"] == "code"))
        first = "".join(cells[0]["source"])
        self.assertIn("**Student:** Abu Musa Sakib | **Course:** CSE 904 | **Roll No:** 10034", first)

    def test_trade_misinvoicing_follows_the_options(self):
        first = "".join(self.make("tbml", student_name="Test Person", course_code="CSE 777", roll_no="99")[0]["source"])
        self.assertIn("**Student:** Test Person | **Course:** CSE 777 | **Roll No:** 99", first)


class ExportNotebookTests(unittest.TestCase):
    """export_notebook_to_template and the course_tool.py export-notebook command."""

    NOTEBOOK = {
        "cells": [
            {"cell_type": "markdown", "metadata": {}, "source": ["# T\n", "**Student:** A | **Course:** CSE 1"]},
            {"cell_type": "code", "metadata": {}, "outputs": [], "execution_count": None, "source": ["print(1)"]},
        ],
        "metadata": {},
        "nbformat": 4,
        "nbformat_minor": 2,
    }

    def write_notebook(self, d):
        path = os.path.join(d, "nb.ipynb")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.NOTEBOOK, f)
        return path

    def test_default_spec_file_name(self):
        with tempfile.TemporaryDirectory() as d:
            with redirect_stdout(StringIO()):
                spec = nu.export_notebook_to_template(self.write_notebook(d), os.path.join(d, "out"))
            self.assertEqual(spec.name, "notebook_spec.json")
            self.assertTrue(spec.exists())

    def test_custom_spec_file_name(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "out")
            with redirect_stdout(StringIO()):
                spec = nu.export_notebook_to_template(self.write_notebook(d), out, spec_filename="my_spec.json")
            self.assertEqual(spec.name, "my_spec.json")
            self.assertEqual(sorted(os.listdir(out)), ["cells", "my_spec.json"])

    def test_a_template_exported_with_a_custom_spec_name_can_build_a_notebook(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "out")
            with redirect_stdout(StringIO()):
                spec = nu.export_notebook_to_template(self.write_notebook(d), out, spec_filename="my_spec.json")
                nu.generate_notebook(str(spec), os.path.join(d, "new.ipynb"), course_code="CSE 777")
            self.assertEqual(len(json.load(open(os.path.join(d, "new.ipynb"), encoding="utf-8"))["cells"]), 2)

    def run_cli(self, d, *extra):
        tool = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "course_tool.py")
        return subprocess.run(
            [sys.executable, tool, "export-notebook", self.write_notebook(d), os.path.join(d, "out"), *extra],
            capture_output=True, text=True, timeout=120,
        )

    def test_course_tool_export_notebook_command_works(self):
        # used to crash with: TypeError ... unexpected keyword argument 'spec_filename'
        with tempfile.TemporaryDirectory() as d:
            result = self.run_cli(d)
            self.assertEqual(result.returncode, 0, result.stderr[-400:])
            self.assertTrue(os.path.exists(os.path.join(d, "out", "notebook_spec.json")))

    def test_course_tool_export_notebook_spec_name_option(self):
        with tempfile.TemporaryDirectory() as d:
            result = self.run_cli(d, "--spec-name", "custom.json")
            self.assertEqual(result.returncode, 0, result.stderr[-400:])
            self.assertTrue(os.path.exists(os.path.join(d, "out", "custom.json")))
            self.assertFalse(os.path.exists(os.path.join(d, "out", "notebook_spec.json")))


if __name__ == "__main__":
    unittest.main()
