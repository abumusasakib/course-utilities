"""
notebook_utils.py
Modular Jupyter Notebook Creator, Runner & Template Engine.

Provides reusable mechanisms to:
1. Export existing Jupyter notebooks (.ipynb) or embedded Python notebook definitions into
   modular template directories with individual cell files (.py for code, .md for markdown)
   and a declarative `notebook_spec.json`.
2. Generate Jupyter notebooks (.ipynb) from:
   - Preset aliases (e.g. 'apriori-lab', 'pca-classifier', 'default-pca')
   - A template directory with `notebook_spec.json` and a `cells/` folder
   - Direct JSON specification files or standard embedded notebook configs
3. Run / Execute Jupyter notebooks headlessly using nbclient and persist all cell outputs,
   tables, and graphical plots into the .ipynb file.

Header options: --student / --roll are written into a header line that starts with
"**Student:**" (the pca_classifier template has one). A header with a "**Course:**" line but no
student line (apriori_lab) gets "**Student:** NAME | **Roll No:** ROLL" after the course line, but
only when --student and/or --roll is given. --course goes into the Student line and also
replaces the code in a "**Course:** CSE 906: Title" line, but only when --course is given.
Without it, TEMPLATE_DEFAULT_COURSE decides (pca_classifier = CSE 903, apriori_lab = CSE 906,
anything else DEFAULT_COURSE) and "**Course:**" lines are not rewritten.
A cell "source" given as a list of lines gets the missing newlines added.
Full description: UTILITIES_GUIDE.md, section 10. Tests:
    python -m unittest notebook_utils.test_notebook_utils -v
"""

import argparse
import copy
import json
import os
import pathlib
import re
import sys
import warnings
from typing import Any, Dict, List, Optional, Tuple, Union

# Base directories
BASE_DIR = pathlib.Path(__file__).parent.resolve()
TEMPLATES_DIR = BASE_DIR / "templates"


# ---------------------------------------------------------------------------
# Core Notebook Building Utilities
# ---------------------------------------------------------------------------

def create_cell(
    cell_type: str,
    source: Union[str, List[str]],
    metadata: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Build a standard Jupyter notebook cell dictionary."""
    if isinstance(source, str):
        # Format string as list of lines with trailing newline except last if needed
        source_lines = [line + "\n" for line in source.split("\n")]
        if source_lines and source_lines[-1] == "\n":
            source_lines.pop()
        elif source_lines and not source.endswith("\n"):
            source_lines[-1] = source_lines[-1].rstrip("\n")
    else:
        source_lines = source

    cell = {
        "cell_type": cell_type,
        "metadata": metadata or {},
        "source": source_lines,
    }
    if cell_type == "code":
        cell["execution_count"] = None
        cell["outputs"] = []
    return cell


def code_cell(source: Union[str, List[str]], metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Helper to build a code cell."""
    return create_cell("code", source, metadata)


def markdown_cell(source: Union[str, List[str]], metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Helper to build a markdown cell."""
    return create_cell("markdown", source, metadata)


def load_notebook(path: Union[str, pathlib.Path]) -> Dict[str, Any]:
    """Load a Jupyter notebook JSON structure."""
    path = pathlib.Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Notebook file not found: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_notebook(nb: Dict[str, Any], path: Union[str, pathlib.Path], indent: int = 2) -> None:
    """Save a Jupyter notebook JSON structure."""
    path = pathlib.Path(path)
    os.makedirs(path.parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(nb, f, ensure_ascii=False, indent=indent)


# ---------------------------------------------------------------------------
# Headless Notebook Execution Runner
# ---------------------------------------------------------------------------

def run_notebook(
    notebook_path: Union[str, pathlib.Path],
    output_path: Optional[Union[str, pathlib.Path]] = None,
    working_dir: Optional[Union[str, pathlib.Path]] = None,
    timeout: int = 600,
    kernel_name: str = "python3"
) -> pathlib.Path:
    """
    Executes a Jupyter Notebook headlessly using nbclient and saves the executed notebook
    with cell outputs (text, stream, images/plots) persisted.

    Parameters:
        notebook_path: Path to input .ipynb file.
        output_path: Path to write the executed notebook. If None, overwrites notebook_path in place.
        working_dir: Working directory for kernel execution. If None, defaults to notebook_path.parent.
        timeout: Maximum seconds to wait per cell execution (default: 600).
        kernel_name: Name of kernel specification to launch (default: 'python3').

    Returns:
        pathlib.Path to executed output notebook.
    """
    try:
        import nbformat
        from nbclient import NotebookClient
    except ImportError:
        raise ImportError(
            "Headless notebook execution requires 'nbclient' and 'nbformat'. "
            "Please install them via: pip install nbclient nbformat"
        )

    nb_file = pathlib.Path(notebook_path).resolve()
    if not nb_file.exists():
        raise FileNotFoundError(f"Notebook to execute not found: {nb_file}")

    target_out = pathlib.Path(output_path).resolve() if output_path else nb_file
    exec_dir = pathlib.Path(working_dir).resolve() if working_dir else nb_file.parent

    print(f"[RUNNER] Reading notebook: {nb_file}")
    with open(nb_file, "r", encoding="utf-8") as f:
        nb = nbformat.read(f, as_version=4)

    client = NotebookClient(
        nb,
        timeout=timeout,
        kernel_name=kernel_name,
        resources={"metadata": {"path": str(exec_dir)}}
    )

    print(f"[RUNNER] Executing notebook cells in {exec_dir} (kernel='{kernel_name}', timeout={timeout}s)...")
    client.execute()

    print(f"[RUNNER] Saving executed notebook with cell outputs to: {target_out}")
    os.makedirs(target_out.parent, exist_ok=True)
    with open(target_out, "w", encoding="utf-8") as f:
        nbformat.write(nb, f)

    print(f"[SUCCESS] Notebook execution complete: {target_out}")
    return target_out


# ---------------------------------------------------------------------------
# Modular Template Exporter
# ---------------------------------------------------------------------------

def export_notebook_to_template(
    source_notebook_or_cells: Union[str, pathlib.Path, Dict[str, Any], List[Dict[str, Any]]],
    output_dir: Union[str, pathlib.Path],
    template_name: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
    cells_subfolder: str = "cells",
    spec_filename: str = "notebook_spec.json"
) -> pathlib.Path:
    """
    Deconstructs a Jupyter notebook (.ipynb file, dict, or cell list) into individual
    cell source files (.py for code, .md for markdown) and generates a `notebook_spec.json`.

    Parameters:
        source_notebook_or_cells: Path to .ipynb / .json file, loaded notebook dict, or list of cells.
        output_dir: Target directory where template structure should be created.
        template_name: Optional subfolder name inside output_dir.
        metadata: Optional kernelspec/language notebook metadata.
        cells_subfolder: Subdirectory name for cell files (default: 'cells').
        spec_filename: File name for the specification JSON (default: 'notebook_spec.json').

    Returns:
        pathlib.Path to the generated specification JSON (notebook_spec.json by default).
    """
    out_base = pathlib.Path(output_dir)
    if template_name:
        out_base = out_base / template_name

    cells_dir = out_base / cells_subfolder
    os.makedirs(cells_dir, exist_ok=True)

    nb_metadata = metadata or {}
    cells: List[Dict[str, Any]] = []

    # 1. Resolve source input
    if isinstance(source_notebook_or_cells, (str, pathlib.Path)):
        src_path = pathlib.Path(source_notebook_or_cells)
        if not src_path.exists():
            raise FileNotFoundError(f"Source file not found: {src_path}")
        if src_path.suffix.lower() == ".py":
            # Python script defining 'cells' and optionally 'notebook_data'
            scope = {}
            with open(src_path, "r", encoding="utf-8") as f:
                exec(f.read(), scope)
            if "notebook_data" in scope and "cells" in scope["notebook_data"]:
                cells = scope["notebook_data"]["cells"]
                nb_metadata = scope["notebook_data"].get("metadata", nb_metadata)
            elif "cells" in scope:
                cells = scope["cells"]
            elif "DEFAULT_PCA_CONFIG" in scope:
                cells = scope["DEFAULT_PCA_CONFIG"]["cells"]
                nb_metadata = scope["DEFAULT_PCA_CONFIG"].get("metadata", nb_metadata)
            else:
                raise ValueError(f"Could not locate 'cells' or 'notebook_data' in {src_path}")
        else:
            with open(src_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            cells = data.get("cells", [])
            nb_metadata = data.get("metadata", nb_metadata)

    elif isinstance(source_notebook_or_cells, dict):
        cells = source_notebook_or_cells.get("cells", [])
        nb_metadata = source_notebook_or_cells.get("metadata", nb_metadata)
    elif isinstance(source_notebook_or_cells, list):
        cells = source_notebook_or_cells
    else:
        raise TypeError(f"Unsupported input type for source_notebook_or_cells: {type(source_notebook_or_cells)}")

    # Default metadata if empty
    if not nb_metadata:
        nb_metadata = {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3"
            },
            "language_info": {
                "name": "python"
            }
        }

    # 2. Export individual cell files
    spec_entries = []
    for i, cell in enumerate(cells):
        ctype = cell.get("cell_type", "code")
        ext = ".py" if ctype == "code" else ".md"
        fname = f"cell_{i:02d}_{ctype}{ext}"
        fpath = cells_dir / fname

        source = cell.get("source", [])
        content = "".join(source) if isinstance(source, list) else str(source)
        with open(fpath, "w", encoding="utf-8") as f:
            f.write(content)

        spec_entry: Dict[str, Any] = {
            "file": f"{cells_subfolder}/{fname}",
            "cell_type": ctype
        }
        if cell.get("metadata"):
            spec_entry["metadata"] = cell["metadata"]
        spec_entries.append(spec_entry)

    spec_dict = {
        "metadata": nb_metadata,
        "nbformat": 4,
        "nbformat_minor": 2,
        "cells": spec_entries
    }

    spec_file = out_base / spec_filename
    with open(spec_file, "w", encoding="utf-8") as f:
        json.dump(spec_dict, f, indent=2)

    print(f"[SUCCESS] Exported {len(cells)} cells to {out_base} (spec: {spec_file.name})")
    return spec_file


# ---------------------------------------------------------------------------
# Template Resolution & Generation
# ---------------------------------------------------------------------------

PRESET_ALIASES = {
    "default-pca": "pca_classifier",
    "pca": "pca_classifier",
    "pca-classifier": "pca_classifier",
    "pca_classifier": "pca_classifier",
    "apriori": "apriori_lab",
    "apriori-lab": "apriori_lab",
    "apriori_lab": "apriori_lab",
    "lab1": "apriori_lab",
    "lab-1": "apriori_lab",
    "trade-misinvoicing": "trade_misinvoicing",
    "trade_misinvoicing": "trade_misinvoicing",
    "tbml": "trade_misinvoicing",
}

# Course code stamped into a template's header when --course / course_code is not given.
# Keyed by template folder name; any other spec falls back to DEFAULT_COURSE.
TEMPLATE_DEFAULT_COURSE = {
    "pca_classifier": "CSE 903",
    "apriori_lab": "CSE 906",
    "trade_misinvoicing": "CSE 904",
}
DEFAULT_COURSE = "CSE 906"
DEFAULT_STUDENT = "Abu Musa Sakib"
DEFAULT_ROLL = "10034"

# "**Course:** CSE 906: Advanced Data Mining ..." -> group 2 is the course code at the start of the value.
COURSE_LINE_RE = re.compile(r"^(\s*\*\*Course:\*\*\s*)([A-Za-z]{2,6}\s?\d{2,4}[A-Za-z]?)(.*)$")


def apply_course_code(content: str, course_code: str) -> str:
    """Replace the course code in `**Course:** <code>...` lines, keeping the rest of each line.

    Only a code at the start of the value is replaced ("CSE 906: Advanced Data Mining" becomes
    "CSE 777: Advanced Data Mining"); trailing spaces and line endings stay. A `**Course:**` line
    with no recognizable code, and any line that is not a `**Course:**` line, is left unchanged.
    """
    out = []
    for line in content.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        eol = line[len(body):]
        m = COURSE_LINE_RE.match(body)
        out.append(f"{m.group(1)}{course_code}{m.group(3)}{eol}" if m else line)
    return "".join(out)


def add_student_line(content: str, student_name: str, roll_no: str) -> Tuple[str, bool]:
    """Insert `**Student:** NAME | **Roll No:** ROLL` right after the first `**Course:**` line.

    For headers that have a course line but no student line (apriori_lab). The new line copies the
    course line's trailing spaces (a Markdown line break) and line ending. Returns (content, inserted);
    nothing is changed when the text already has a `**Student:**` line or has no `**Course:**` line.
    """
    if "**Student:**" in content:
        return content, False
    lines = content.splitlines(keepends=True)
    for idx, line in enumerate(lines):
        body = line.rstrip("\r\n")
        if not body.lstrip().startswith("**Course:**"):
            continue
        eol = line[len(body):]
        trailing = body[len(body.rstrip(" ")):]
        new_line = f"**Student:** {student_name} | **Roll No:** {roll_no}{trailing}"
        if eol:
            lines.insert(idx + 1, new_line + eol)
        else:  # the course line was the last line, without a line ending
            lines[idx] = body + "\n"
            lines.insert(idx + 1, new_line)
        return "".join(lines), True
    return content, False


def resolve_spec_path(config_path_or_keyword: str) -> Tuple[pathlib.Path, pathlib.Path]:
    """
    Resolves configuration keyword or file path to (spec_file_path, base_content_dir).
    """
    cleaned = config_path_or_keyword.strip().lower()

    # Check preset aliases
    if cleaned in PRESET_ALIASES:
        folder_name = PRESET_ALIASES[cleaned]
        template_folder = TEMPLATES_DIR / folder_name
        spec_path = template_folder / "notebook_spec.json"
        if not spec_path.exists():
            raise FileNotFoundError(f"Template specification not found: {spec_path}")
        return spec_path, template_folder

    # Check direct path
    candidate = pathlib.Path(config_path_or_keyword)
    if candidate.is_dir():
        spec_path = candidate / "notebook_spec.json"
        if not spec_path.exists():
            raise FileNotFoundError(f"Directory missing notebook_spec.json: {candidate}")
        return spec_path, candidate
    elif candidate.is_file():
        return candidate, candidate.parent
    else:
        # Check if it matches a template subfolder directly
        candidate_folder = TEMPLATES_DIR / config_path_or_keyword
        if candidate_folder.is_dir():
            spec_path = candidate_folder / "notebook_spec.json"
            if spec_path.exists():
                return spec_path, candidate_folder

        raise FileNotFoundError(f"Configuration or preset not found: {config_path_or_keyword}")


def build_notebook_from_spec(
    spec_data: Dict[str, Any],
    base_dir: pathlib.Path,
    student_name: Optional[str] = None,
    course_code: Optional[str] = None,
    roll_no: Optional[str] = None,
    course_explicit: bool = False,
    identity_explicit: bool = False
) -> Dict[str, Any]:
    """
    Constructs a notebook dictionary from a specification structure.
    Reads cell contents from individual files if specified, or falls back to inline content.

    course_explicit: True when the user chose the course code (--course). Only then is the code in
    a markdown `**Course:** <code>...` line rewritten; a "**Student:**" header line always gets it.
    identity_explicit: True when the user chose --student and/or --roll. Only then is a
    `**Student:** NAME | **Roll No:** ROLL` line added to the first markdown cell that has a
    `**Course:**` line but no student line (a header with a student line is rewritten as before).
    """
    cells = []
    student_line_done = False
    for item in spec_data.get("cells", []):
        cell_type = item.get("cell_type", "code")
        metadata = item.get("metadata", {})

        # Resolve content from individual file or inline source
        if "file" in item:
            file_path = base_dir / item["file"]
            if not file_path.exists():
                raise FileNotFoundError(f"Cell file not found: {file_path}")
            content = file_path.read_text(encoding="utf-8")
        elif "content" in item:
            content = item["content"]
        elif "source" in item:
            src = item["source"]
            if isinstance(src, list):
                # A list of lines may or may not carry trailing newlines (hand-written
                # configs often omit them), so add the missing ones; the last line stays as is.
                content = "".join(
                    line if line.endswith("\n") or i == len(src) - 1 else line + "\n"
                    for i, line in enumerate(src)
                )
            else:
                content = src
        else:
            content = ""

        # Dynamic variable replacement for student info if present
        if student_name and "**Student:**" in content:
            lines = content.splitlines(keepends=True)
            for idx, line in enumerate(lines):
                if "**Student:**" in line:
                    c_code = course_code or "CSE Course"
                    r_no = roll_no or "N/A"
                    lines[idx] = f"**Student:** {student_name} | **Course:** {c_code} | **Roll No:** {r_no}\n"
            content = "".join(lines)

        # An explicit --course also updates a "**Course:** CSE 906: Title" line (not a Student line)
        if course_explicit and course_code and cell_type == "markdown" and "**Course:**" in content:
            content = "".join(
                line if "**Student:**" in line else apply_course_code(line, course_code)
                for line in content.splitlines(keepends=True)
            )

        # Explicit --student / --roll: give a course-only header (apriori_lab) a student line too
        if cell_type == "markdown" and not student_line_done:
            if "**Student:**" in content:
                student_line_done = True  # this header already carries the student line
            elif identity_explicit and student_name and "**Course:**" in content:
                content, student_line_done = add_student_line(content, student_name, roll_no or DEFAULT_ROLL)

        cells.append(create_cell(cell_type, content, metadata=metadata))

    notebook = {
        "cells": cells,
        "metadata": spec_data.get("metadata", {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3"
            },
            "language_info": {
                "name": "python"
            }
        }),
        "nbformat": spec_data.get("nbformat", 4),
        "nbformat_minor": spec_data.get("nbformat_minor", 2)
    }
    return notebook


def generate_notebook(
    config_path_or_keyword: str,
    output_path: Optional[Union[str, pathlib.Path]] = None,
    student_name: Optional[str] = None,
    course_code: Optional[str] = None,
    roll_no: Optional[str] = None,
    execute: bool = False
) -> str:
    """
    Generates a Jupyter Notebook based on an individual-file template spec,
    a keyword preset, or a JSON configuration. Optionally executes it immediately.

    student_name, roll_no: when None, DEFAULT_STUDENT / DEFAULT_ROLL are used. Passing either one
    also adds a student line to a header that has none (see build_notebook_from_spec).
    course_code: when None, the template's own default is used (see TEMPLATE_DEFAULT_COURSE).
    """
    spec_path, base_dir = resolve_spec_path(config_path_or_keyword)
    course_explicit = course_code is not None
    identity_explicit = student_name is not None or roll_no is not None
    if student_name is None:
        student_name = DEFAULT_STUDENT
    if roll_no is None:
        roll_no = DEFAULT_ROLL
    if course_code is None:
        course_code = TEMPLATE_DEFAULT_COURSE.get(base_dir.name, DEFAULT_COURSE)
    with open(spec_path, "r", encoding="utf-8") as f:
        spec_data = json.load(f)

    notebook = build_notebook_from_spec(
        spec_data,
        base_dir=base_dir,
        student_name=student_name,
        course_code=course_code,
        roll_no=roll_no,
        course_explicit=course_explicit,
        identity_explicit=identity_explicit
    )

    final_output_path = output_path or spec_data.get("output_file")
    if not final_output_path:
        folder_name = base_dir.name
        final_output_path = f"{folder_name}.ipynb"

    final_path = pathlib.Path(final_output_path)
    save_notebook(notebook, final_path, indent=2)
    print(f"[SUCCESS] Notebook created successfully ({len(notebook['cells'])} cells): {final_path}")

    if execute:
        run_notebook(final_path)

    return str(final_path)


# Backward compatibility helper
def create_pca_notebook(out_path: Union[str, pathlib.Path]) -> str:
    """Standard backward-compatibility helper to generate the default PCA analysis notebook."""
    return generate_notebook("pca-classifier", out_path)


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------

def main():
    presets_help = ", ".join(f"'{k}'" for k in sorted(PRESET_ALIASES.keys()))
    parser = argparse.ArgumentParser(
        description="Modular Jupyter Notebook Creator, Runner & Template Exporter"
    )
    subparsers = parser.add_subparsers(dest="command", help="Subcommand to run (create, run, or export)")

    # 1. create subcommand
    create_parser = subparsers.add_parser("create", help="Create a notebook from a template or spec")
    create_parser.add_argument(
        "config",
        help=f"Path to notebook_spec.json, template folder, or preset alias ({presets_help})"
    )
    create_parser.add_argument(
        "output",
        nargs="?",
        default=None,
        help="Path where the output IPYNB notebook should be written"
    )
    create_parser.add_argument("--student", default=None, help=f"Student name for metadata headers (default: {DEFAULT_STUDENT}); when given, a header without a student line gets one")
    create_parser.add_argument(
        "--course",
        default=None,
        help="Course code for metadata headers (default depends on the template: "
             + ", ".join(f"{k} = {v}" for k, v in TEMPLATE_DEFAULT_COURSE.items())
             + f"; otherwise {DEFAULT_COURSE})"
    )
    create_parser.add_argument("--roll", default=None, help=f"Roll number for metadata headers (default: {DEFAULT_ROLL}); when given, a header without a student line gets one")
    create_parser.add_argument("--run", action="store_true", help="Immediately execute the created notebook")

    # 2. run subcommand (generalizes run_notebook.py)
    run_parser = subparsers.add_parser("run", help="Headlessly execute an existing notebook and save outputs")
    run_parser.add_argument("notebook", help="Path to .ipynb file to execute")
    run_parser.add_argument("output", nargs="?", default=None, help="Path for executed output file (default: overwrite in place)")
    run_parser.add_argument("--cwd", default=None, help="Working directory for kernel execution")
    run_parser.add_argument("--timeout", type=int, default=600, help="Per-cell execution timeout in seconds")

    # 3. export subcommand (generalizes export_pca.py & export_apriori.py)
    export_parser = subparsers.add_parser("export", help="Deconstruct a notebook (.ipynb) into individual cell files and spec")
    export_parser.add_argument("source", help="Path to input .ipynb file or python script defining notebook cells")
    export_parser.add_argument("output_dir", help="Target directory for template (where cells/ and notebook_spec.json are saved)")
    export_parser.add_argument("--name", default=None, help="Optional template name subfolder")

    # Compatibility: allow running without 'create' keyword (e.g. create_notebook.py apriori-lab out.ipynb)
    if len(sys.argv) > 1 and sys.argv[1] not in ["create", "run", "export", "-h", "--help"]:
        sys.argv.insert(1, "create")

    args = parser.parse_args()

    if args.command == "create":
        try:
            generate_notebook(
                args.config,
                args.output,
                student_name=args.student,
                course_code=args.course,
                roll_no=args.roll,
                execute=args.run
            )
        except Exception as e:
            print(f"Error generating notebook: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "run":
        try:
            run_notebook(
                args.notebook,
                output_path=args.output,
                working_dir=args.cwd,
                timeout=args.timeout
            )
        except Exception as e:
            print(f"Error executing notebook: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "export":
        try:
            export_notebook_to_template(args.source, args.output_dir, template_name=args.name)
        except Exception as e:
            print(f"Error exporting notebook: {e}", file=sys.stderr)
            sys.exit(1)

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
