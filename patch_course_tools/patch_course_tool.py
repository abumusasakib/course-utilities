"""
patch_course_tool.py
Universal Course Tools & Utilities Patcher.

Modeled after `VisionXAI-Utilities/patch_notebook/patch_notebook.py` to provide a
general-purpose, declarative, recipe-driven, and CLI-driven patch system for
any utility file, script, or configuration across course directories.

Features:
1. Search & inspect snippets across files (exact, regex, multi-snippet any/all, line-numbered display).
2. Find & replace code blocks, string snippets, or regex patterns.
3. Insert code before or after anchor snippets or at line numbers.
4. Delete target snippets or code blocks.
5. Apply structured JSON patch recipes/specs (`apply-spec`) with idempotency checks.
6. Generate JSON patch specs in `patches/` from transcript tool calls or file diffs (`generate-patch`, `diff-patch`).
7. Preset recipes:
   - `recipe-course-tool`: Integrates notebook runner/creator subcommands into `course_tool.py`.
   - `recipe-readme`: Patches README.md with newly registered utilities.
   - `deploy`: Deploys patch_course_tool and patches to the target course utilities folder.
8. Session transcript extraction & file recovery diagnostics:
   - `recover-lines`: Extract and reconstruct line-numbered file views from `.jsonl` transcript logs.
   - `recover-tools`: Extract code content / replacement content from planner tool call history.
   - `scan-transcripts`: Locate specific strings or file targets across all transcript logs.
9. Validation / syntax check on patched Python files via `ast.parse`.
10. Safe backups (.bak) and dry-run preview mode.
"""

import argparse
import ast
import json
import os
import pathlib
import re
import shutil
import sys
from typing import Any, Dict, List, Optional, Sequence, Union

# Ensure UTF-8 output on Windows
sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = pathlib.Path(__file__).parent.resolve()
DEFAULT_PATCHES_DIR = BASE_DIR / "patches"
UTILITIES_DIR = BASE_DIR.parent.resolve()

# Import recovery utilities
try:
    from . import recovery_utils
except ImportError:
    import recovery_utils


# ---------------------------------------------------------------------------
# Formatting & Diagnostic Helpers
# ---------------------------------------------------------------------------

def safe_print(*args: Any, **kwargs: Any) -> None:
    """Print safely to stdout without encoding crash on Windows console."""
    try:
        print(*args, **kwargs)
    except UnicodeEncodeError:
        text = " ".join(str(a) for a in args)
        clean_text = text.encode("ascii", errors="replace").decode("ascii")
        print(clean_text, **kwargs)


def read_file(path: Union[str, pathlib.Path]) -> str:
    """Read a text file in UTF-8."""
    path = pathlib.Path(path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    return path.read_text(encoding="utf-8")


def write_file(path: Union[str, pathlib.Path], content: str, backup: bool = False) -> None:
    """Write text content to a file with optional .bak backup creation."""
    path = pathlib.Path(path)
    if backup and path.exists():
        bak_path = path.with_suffix(path.suffix + ".bak")
        shutil.copy2(path, bak_path)
        safe_print(f"📦 Backup created: {bak_path}")
    path.write_text(content, encoding="utf-8")


# ---------------------------------------------------------------------------
# Core Code Modification Operations
# ---------------------------------------------------------------------------

def find_snippet(
    content: str,
    snippet: str,
    is_regex: bool = False,
    case_sensitive: bool = True
) -> List[int]:
    """Return 1-based line numbers where snippet or regex matches in content."""
    matches = []
    lines = content.splitlines()

    if is_regex:
        flags = 0 if case_sensitive else re.IGNORECASE
        pattern = re.compile(snippet, flags)
        for idx, line in enumerate(lines, start=1):
            if pattern.search(line):
                matches.append(idx)
    else:
        needle = snippet if case_sensitive else snippet.lower()
        for idx, line in enumerate(lines, start=1):
            haystack = line if case_sensitive else line.lower()
            if needle in haystack:
                matches.append(idx)

    return matches


def show_file_lines(
    content: str,
    start_line: int = 1,
    end_line: Optional[int] = None,
    line_numbers: bool = True,
    highlight_snippet: Optional[str] = None
) -> None:
    """Print a window of lines from file content."""
    lines = content.splitlines()
    total_lines = len(lines)
    end = min(end_line or total_lines, total_lines)
    start = max(1, start_line)

    for i in range(start, end + 1):
        line = lines[i - 1]
        marker = " "
        if highlight_snippet and highlight_snippet in line:
            marker = ">"
        if line_numbers:
            safe_print(f"{marker} {i:04d}: {line}")
        else:
            safe_print(f"{marker} {line}")


def replace_snippet(
    content: str,
    target: str,
    replacement: str,
    target_fallback: Optional[str] = None,
    count: int = 1,
    is_regex: bool = False
) -> str:
    """Replace target snippet or regex with replacement with optional fallback."""
    actual_target = target
    if actual_target not in content and target_fallback and target_fallback in content:
        safe_print(f"ℹ️  Target not found; using fallback snippet: {target_fallback[:40]!r}")
        actual_target = target_fallback

    if is_regex:
        new_content, n = re.subn(actual_target, replacement, content, count=count)
        if n == 0:
            raise ValueError(f"Regex pattern not found: {actual_target!r}")
        return new_content

    if actual_target not in content:
        raise ValueError(f"Snippet not found in content: {actual_target!r}")

    if count <= 0:
        return content.replace(actual_target, replacement)
    return content.replace(actual_target, replacement, count)


def insert_code(
    content: str,
    code: str,
    target: Optional[str] = None,
    position: str = "after",
    line_number: Optional[int] = None,
    target_fallback: Optional[str] = None
) -> str:
    """Insert code relative to a target snippet or at a specific line number."""
    lines = content.splitlines()

    if line_number is not None:
        idx = max(0, min(line_number - 1, len(lines)))
        lines.insert(idx, code)
        return "\n".join(lines) + ("\n" if content.endswith("\n") else "")

    if target is None:
        lines.append(code)
        return "\n".join(lines) + ("\n" if content.endswith("\n") else "")

    actual_target = target
    if actual_target not in content and target_fallback and target_fallback in content:
        safe_print(f"ℹ️  Target not found; using fallback snippet: {target_fallback[:40]!r}")
        actual_target = target_fallback

    if actual_target not in content:
        raise ValueError(f"Anchor target for insertion not found: {actual_target!r}")

    for i, line in enumerate(lines):
        if actual_target in line:
            insert_idx = i + 1 if position == "after" else i
            lines.insert(insert_idx, code)
            return "\n".join(lines) + ("\n" if content.endswith("\n") else "")

    return content


def delete_snippet(content: str, target: str, is_regex: bool = False) -> str:
    """Delete all occurrences of snippet or regex pattern from content."""
    if is_regex:
        return re.sub(target, "", content)
    return content.replace(target, "")


def validate_python_syntax(file_path: Union[str, pathlib.Path]) -> bool:
    """Compile Python code with ast.parse to ensure no syntax errors."""
    code = read_file(file_path)
    try:
        ast.parse(code, filename=str(file_path))
        safe_print(f"✅ Python syntax check PASSED: {file_path}")
        return True
    except SyntaxError as e:
        safe_print(f"❌ Syntax Error in {file_path} at line {e.lineno}:{e.offset}")
        safe_print(f"   {e.text}")
        return False


# ---------------------------------------------------------------------------
# Declarative Patch Recipe & Specification Engine
# ---------------------------------------------------------------------------

def apply_patch_spec(
    target_file_path: Union[str, pathlib.Path],
    operations: List[Dict[str, Any]],
    patches_dir: Optional[Union[str, pathlib.Path]] = None,
    backup: bool = True,
    dry_run: bool = False
) -> bool:
    """Apply a structured array of patch operations to target_file_path."""
    target_file = pathlib.Path(target_file_path)
    base_patches_dir = pathlib.Path(patches_dir) if patches_dir else DEFAULT_PATCHES_DIR

    content = read_file(target_file)
    original_content = content
    applied_count = 0

    def _resolve_content(op: Dict[str, Any]) -> str:
        if "replacement" in op:
            return op["replacement"]
        if "code" in op:
            return op["code"]
        if "file" in op:
            fpath = base_patches_dir / op["file"]
            if not fpath.exists():
                raise FileNotFoundError(f"Patch file not found: {fpath}")
            return fpath.read_text(encoding="utf-8")
        raise ValueError(f"Operation must provide 'replacement', 'code', or 'file': {op}")

    for idx, op in enumerate(operations, start=1):
        action = op.get("action")

        check_snippet = op.get("check_snippet")
        if check_snippet and check_snippet in content:
            safe_print(f"ℹ️  [Op {idx}] Skipping ({action}): check snippet already present -> {check_snippet[:40]!r}")
            continue

        if action == "replace_snippet":
            target = op["target"]
            target_fallback = op.get("target_fallback")
            replacement_text = _resolve_content(op)
            is_regex = op.get("is_regex", False)
            content = replace_snippet(
                content,
                target=target,
                replacement=replacement_text,
                target_fallback=target_fallback,
                is_regex=is_regex
            )
            safe_print(f"✅ [Op {idx}] Replaced snippet matching: {target[:40]!r}")
            applied_count += 1

        elif action == "insert":
            code_text = _resolve_content(op)
            first_line = code_text.strip().splitlines()[0] if code_text.strip() else ""
            if first_line and first_line in content:
                safe_print(f"ℹ️  [Op {idx}] Skipping insert: code already present -> {first_line[:40]!r}")
                continue

            content = insert_code(
                content,
                code=code_text,
                target=op.get("target"),
                position=op.get("position", "after"),
                line_number=op.get("line_number"),
                target_fallback=op.get("target_fallback")
            )
            safe_print(f"✅ [Op {idx}] Inserted code {op.get('position', 'after')} anchor: {str(op.get('target', ''))[:40]!r}")
            applied_count += 1

        elif action == "delete":
            target = op["target"]
            is_regex = op.get("is_regex", False)
            content = delete_snippet(content, target, is_regex=is_regex)
            safe_print(f"✅ [Op {idx}] Deleted snippet: {target[:40]!r}")
            applied_count += 1

        elif action == "ensure_import":
            module = op["module"]
            symbols = op.get("symbols", [])
            import_stmt = f"from {module} import {', '.join(symbols)}" if symbols else f"import {module}"
            if import_stmt in content:
                safe_print(f"ℹ️  [Op {idx}] Import already present: {import_stmt}")
            else:
                content = import_stmt + "\n" + content
                safe_print(f"✅ [Op {idx}] Added import: {import_stmt}")
                applied_count += 1

        else:
            raise ValueError(f"Unknown patch action: {action!r}")

    if dry_run:
        safe_print(f"\n🔍 [DRY RUN] {applied_count} operations simulated on {target_file}. File NOT modified.")
        return True

    if content != original_content:
        write_file(target_file, content, backup=backup)
        safe_print(f"\n🎉 File patched successfully: {target_file} ({applied_count} operations applied)")
        if target_file.suffix == ".py":
            validate_python_syntax(target_file)
    else:
        safe_print(f"\nℹ️ No modifications needed for {target_file} (all checks up to date).")

    return True


# ---------------------------------------------------------------------------
# Integrated Utilities: Deploy, Readme Update & Transcript Recovery
# ---------------------------------------------------------------------------

def deploy_patch_system(
    source_dir: Optional[Union[str, pathlib.Path]] = None,
    target_utilities_dir: Optional[Union[str, pathlib.Path]] = None
) -> None:
    """
    Deploy patch_course_tool.py, recovery_utils.py, and all patches to target directory.
    (Integrates deploy_patch_tool.py)
    """
    src_dir = pathlib.Path(source_dir) if source_dir else BASE_DIR
    target_base = pathlib.Path(target_utilities_dir) if target_utilities_dir else UTILITIES_DIR

    dest_tool_dir = target_base / "patch_course_tools"
    dest_patches_dir = dest_tool_dir / "patches"
    os.makedirs(dest_patches_dir, exist_ok=True)

    for py_name in ["patch_course_tool.py", "recovery_utils.py"]:
        src_py = src_dir / py_name
        if src_py.exists():
            shutil.copy2(src_py, dest_tool_dir / py_name)
            safe_print(f"✅ Deployed module: {dest_tool_dir / py_name}")

    src_patches = src_dir / "patches"
    if src_patches.exists():
        for pfile in src_patches.glob("*"):
            if pfile.is_file():
                shutil.copy2(pfile, dest_patches_dir / pfile.name)
                safe_print(f"✅ Deployed patch spec: {dest_patches_dir / pfile.name}")

    safe_print(f"\n🎉 Patch system deployed successfully to: {dest_tool_dir}")


def update_readme_docs(
    readme_path: Optional[Union[str, pathlib.Path]] = None,
    dry_run: bool = False
) -> None:
    """
    Update README.md with documentation for patch_course_tools.
    (Integrates update_readme.py)
    """
    path = pathlib.Path(readme_path) if readme_path else UTILITIES_DIR / "README.md"
    spec_file = DEFAULT_PATCHES_DIR / "readme_patch_spec.json"

    if spec_file.exists():
        ops = json.loads(spec_file.read_text(encoding="utf-8"))
        apply_patch_spec(path, ops, patches_dir=DEFAULT_PATCHES_DIR, dry_run=dry_run)
    else:
        text = read_file(path)
        doc_header = "### 5. Universal Course Tools & Script Patcher"
        if doc_header in text:
            safe_print(f"ℹ️ README already contains documentation for patch_course_tools.")
            return

        patch_section = """
### 5. Universal Course Tools & Script Patcher (`patch_course_tools/patch_course_tool.py`)

A general-purpose code patcher modeled after `VisionXAI-Utilities/patch_notebook`. Can patch, inspect, search, and update any utility, configuration, or Python file.

* **Usage**:
  * Apply JSON patch spec:
    `python patch_course_tools/patch_course_tool.py apply-spec --target <file> --spec <spec.json>`
  * Generate patch spec from transcript:
    `python patch_course_tools/patch_course_tool.py generate-patch --transcript <log.jsonl> --target-file course_tool.py --output-name course_tool_patch`
  * Generate patch spec from diff:
    `python patch_course_tools/patch_course_tool.py diff-patch --orig <orig.py> --modified <mod.py> --output-name file_diff_patch`
  * Search code snippets with context:
    `python patch_course_tools/patch_course_tool.py search --target <file> --query "my_function"`
  * Replace snippet:
    `python patch_course_tools/patch_course_tool.py replace --target <file> --find "old_code" --content "new_code"`
  * Insert code relative to anchor:
    `python patch_course_tools/patch_course_tool.py insert --target <file> --anchor "def main():" --position before --content "# new comment"`
  * Validate syntax:
    `python patch_course_tools/patch_course_tool.py validate --target <file.py>`
  * Run preset recipe:
    `python patch_course_tools/patch_course_tool.py recipe-course-tool`
"""
        if dry_run:
            safe_print(f"🔍 [DRY RUN] Would append patch_course_tools docs to {path}")
        else:
            write_file(path, text + "\n" + patch_section.strip() + "\n")
            safe_print(f"✅ README.md updated successfully: {path}")


def create_patch_from_transcript(
    transcript_path: Union[str, pathlib.Path],
    target_file_substring: str,
    output_name: str = "generated_patch_spec",
    patches_dir: Optional[Union[str, pathlib.Path]] = None
) -> pathlib.Path:
    """
    Use recovery_utils to extract file replacement tool calls and write a patch JSON in patches/.
    """
    pdir = pathlib.Path(patches_dir) if patches_dir else DEFAULT_PATCHES_DIR
    pdir.mkdir(parents=True, exist_ok=True)
    out_spec = pdir / f"{output_name}.json"

    ops, path = recovery_utils.generate_patch_spec_from_tool_calls(
        transcript_path=transcript_path,
        target_file_substring=target_file_substring,
        output_spec_path=out_spec,
        spec_name=output_name
    )

    safe_print(f"🎉 Generated {len(ops)} patch operation(s) -> {path}")
    return path


def create_patch_from_diff_files(
    original_file: Union[str, pathlib.Path],
    modified_file: Union[str, pathlib.Path],
    output_name: str = "diff_patch_spec",
    patches_dir: Optional[Union[str, pathlib.Path]] = None
) -> pathlib.Path:
    """
    Compute diff between two files and save resulting JSON patch spec in patches/.
    """
    orig_text = read_file(original_file)
    mod_text = read_file(modified_file)

    pdir = pathlib.Path(patches_dir) if patches_dir else DEFAULT_PATCHES_DIR
    pdir.mkdir(parents=True, exist_ok=True)
    out_spec = pdir / f"{output_name}.json"

    ops = recovery_utils.generate_patch_spec_from_diff(
        original_text=orig_text,
        modified_text=mod_text,
        output_spec_path=out_spec
    )

    safe_print(f"🎉 Generated {len(ops)} diff patch operation(s) -> {out_spec}")
    return out_spec


# ---------------------------------------------------------------------------
# CLI Command Handlers
# ---------------------------------------------------------------------------

def build_cli_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Universal Course Tools & Script Patcher (Inspired by VisionXAI patch_notebook)"
    )
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Command: apply-spec
    apply_parser = subparsers.add_parser("apply-spec", help="Apply a structured JSON patch specification file")
    apply_parser.add_argument("--target", "-t", type=pathlib.Path, required=True, help="Path to target file to patch")
    apply_parser.add_argument("--spec", "-s", type=pathlib.Path, required=True, help="Path to JSON patch specification file")
    apply_parser.add_argument("--patches-dir", "-p", type=pathlib.Path, help="Base directory for referenced patch snippet files")
    apply_parser.add_argument("--no-backup", action="store_true", help="Do not create a .bak backup file")
    apply_parser.add_argument("--dry-run", action="store_true", help="Preview changes without modifying the file")

    # Command: generate-patch (from transcript)
    gen_parser = subparsers.add_parser("generate-patch", help="Generate a JSON patch spec from session transcript tool calls")
    gen_parser.add_argument("--transcript", "-t", type=pathlib.Path, required=True, help="Path to transcript .jsonl")
    gen_parser.add_argument("--target-file", "-f", required=True, help="Filename substring to match tool edits")
    gen_parser.add_argument("--output-name", "-o", default="recovered_patch", help="Name of output JSON in patches/ (without .json)")
    gen_parser.add_argument("--patches-dir", "-p", type=pathlib.Path, default=DEFAULT_PATCHES_DIR, help="Destination directory for patches")

    # Command: diff-patch (from file diff)
    diff_parser = subparsers.add_parser("diff-patch", help="Generate a JSON patch spec from a diff between original and modified files")
    diff_parser.add_argument("--orig", type=pathlib.Path, required=True, help="Path to original file")
    diff_parser.add_argument("--modified", type=pathlib.Path, required=True, help="Path to modified file")
    diff_parser.add_argument("--output-name", "-o", default="diff_patch", help="Name of output JSON in patches/ (without .json)")
    diff_parser.add_argument("--patches-dir", "-p", type=pathlib.Path, default=DEFAULT_PATCHES_DIR, help="Destination directory for patches")

    # Command: replace
    replace_parser = subparsers.add_parser("replace", help="Find and replace a snippet in target file")
    replace_parser.add_argument("--target", "-t", type=pathlib.Path, required=True, help="Path to target file")
    replace_parser.add_argument("--find", "-f", required=True, help="Snippet string to find")
    replace_parser.add_argument("--fallback", help="Optional fallback snippet to search if primary find string is missing")
    replace_parser.add_argument("--content", "-c", help="Replacement content string")
    replace_parser.add_argument("--file", help="File containing replacement content")
    replace_parser.add_argument("--regex", action="store_true", help="Treat search pattern as a regular expression")
    replace_parser.add_argument("--all", action="store_true", help="Replace all occurrences instead of only the first")
    replace_parser.add_argument("--no-backup", action="store_true", help="Do not create a backup file")
    replace_parser.add_argument("--dry-run", action="store_true", help="Preview changes without writing")

    # Command: insert
    insert_parser = subparsers.add_parser("insert", help="Insert code snippet before or after an anchor")
    insert_parser.add_argument("--target", "-t", type=pathlib.Path, required=True, help="Path to target file")
    insert_parser.add_argument("--anchor", "-a", help="Anchor snippet string")
    insert_parser.add_argument("--position", choices=["before", "after"], default="after", help="Position relative to anchor")
    insert_parser.add_argument("--line", type=int, help="Specific 1-based line number for insertion")
    insert_parser.add_argument("--content", "-c", help="Code string to insert")
    insert_parser.add_argument("--file", help="File containing code to insert")
    insert_parser.add_argument("--no-backup", action="store_true", help="Do not create a backup file")
    insert_parser.add_argument("--dry-run", action="store_true", help="Preview changes without writing")

    # Command: search
    search_parser = subparsers.add_parser("search", help="Search for snippet occurrences in a file")
    search_parser.add_argument("--target", "-t", type=pathlib.Path, required=True, help="Path to file to inspect")
    search_parser.add_argument("--query", "-q", required=True, help="Snippet or regex pattern to search for")
    search_parser.add_argument("--regex", action="store_true", help="Treat query as regular expression")
    search_parser.add_argument("--ignore-case", "-i", action="store_true", help="Case-insensitive search")
    search_parser.add_argument("--context", type=int, default=2, help="Lines of surrounding context to print")

    # Command: show
    show_parser = subparsers.add_parser("show", help="Display lines from a target file")
    show_parser.add_argument("--target", "-t", type=pathlib.Path, required=True, help="Path to file")
    show_parser.add_argument("--start", type=int, default=1, help="Start line number")
    show_parser.add_argument("--end", type=int, help="End line number")

    # Command: validate
    validate_parser = subparsers.add_parser("validate", help="Validate Python file syntax with ast.parse")
    validate_parser.add_argument("--target", "-t", type=pathlib.Path, required=True, help="Path to Python file")

    # Command: recipe-course-tool
    recipe_tool_parser = subparsers.add_parser("recipe-course-tool", help="Run preset recipe on course_tool.py")
    recipe_tool_parser.add_argument("--path", type=pathlib.Path, default=UTILITIES_DIR / "course_tool.py", help="Path to course_tool.py")
    recipe_tool_parser.add_argument("--no-backup", action="store_true", help="Do not create a backup file")
    recipe_tool_parser.add_argument("--dry-run", action="store_true", help="Preview changes without writing")

    # Command: recipe-readme
    recipe_readme_parser = subparsers.add_parser("recipe-readme", help="Update README.md with patch_course_tools documentation")
    recipe_readme_parser.add_argument("--path", type=pathlib.Path, default=UTILITIES_DIR / "README.md", help="Path to README.md")
    recipe_readme_parser.add_argument("--dry-run", action="store_true", help="Preview without writing")

    # Command: deploy
    deploy_parser = subparsers.add_parser("deploy", help="Deploy patch_course_tool, recovery_utils, and patches to target utilities")
    deploy_parser.add_argument("--target-dir", type=pathlib.Path, default=UTILITIES_DIR, help="Target utilities base directory")

    # Command: recover-lines
    rec_lines_parser = subparsers.add_parser("recover-lines", help="Extract line-numbered file lines and gap analysis from transcript")
    rec_lines_parser.add_argument("--transcript", "-t", type=pathlib.Path, required=True, help="Path to transcript .jsonl")
    rec_lines_parser.add_argument("--file-id", "-f", required=True, help="File substring identifier")
    rec_lines_parser.add_argument("--output", "-o", type=pathlib.Path, help="Dump extracted code lines to file")
    rec_lines_parser.add_argument("--expected-total", type=int, help="Expected total line count to calculate boundary gap")

    # Command: recover-tools
    rec_tools_parser = subparsers.add_parser("recover-tools", help="Extract tool call code content / replacement snippets from transcript")
    rec_tools_parser.add_argument("--transcript", "-t", type=pathlib.Path, required=True, help="Path to transcript .jsonl")
    rec_tools_parser.add_argument("--query", "-q", required=True, help="Query string to find in tool arguments")
    rec_tools_parser.add_argument("--output-dir", "-o", type=pathlib.Path, help="Directory to dump extracted snippet files")

    return parser


def main():
    parser = build_cli_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    if args.command == "apply-spec":
        ops = json.loads(read_file(args.spec))
        apply_patch_spec(
            args.target,
            ops,
            patches_dir=args.patches_dir,
            backup=not args.no_backup,
            dry_run=args.dry_run
        )

    elif args.command == "generate-patch":
        create_patch_from_transcript(
            transcript_path=args.transcript,
            target_file_substring=args.target_file,
            output_name=args.output_name,
            patches_dir=args.patches_dir
        )

    elif args.command == "diff-patch":
        create_patch_from_diff_files(
            original_file=args.orig,
            modified_file=args.modified,
            output_name=args.output_name,
            patches_dir=args.patches_dir
        )

    elif args.command == "replace":
        content = read_file(args.target)
        replacement = args.content if args.content is not None else read_file(args.file)
        new_content = replace_snippet(
            content,
            target=args.find,
            replacement=replacement,
            target_fallback=args.fallback,
            count=0 if args.all else 1,
            is_regex=args.regex
        )
        if args.dry_run:
            safe_print(f"🔍 [DRY RUN] Replace simulated on {args.target}")
        else:
            write_file(args.target, new_content, backup=not args.no_backup)
            safe_print(f"✅ Replaced snippet in: {args.target}")

    elif args.command == "insert":
        content = read_file(args.target)
        code = args.content if args.content is not None else read_file(args.file)
        new_content = insert_code(
            content,
            code=code,
            target=args.anchor,
            position=args.position,
            line_number=args.line
        )
        if args.dry_run:
            safe_print(f"🔍 [DRY RUN] Insert simulated on {args.target}")
        else:
            write_file(args.target, new_content, backup=not args.no_backup)
            safe_print(f"✅ Inserted code into: {args.target}")

    elif args.command == "search":
        content = read_file(args.target)
        lines = find_snippet(content, args.query, is_regex=args.regex, case_sensitive=not args.ignore_case)
        if not lines:
            safe_print(f"❌ Query not found: {args.query!r}")
        else:
            safe_print(f"🔎 Found {len(lines)} match(es) in {args.target} at lines: {lines}")
            for l_no in lines:
                start = max(1, l_no - args.context)
                end = l_no + args.context
                show_file_lines(content, start_line=start, end_line=end, highlight_snippet=args.query)
                safe_print("-" * 40)

    elif args.command == "show":
        content = read_file(args.target)
        show_file_lines(content, start_line=args.start, end_line=args.end)

    elif args.command == "validate":
        validate_python_syntax(args.target)

    elif args.command == "recipe-course-tool":
        spec_path = DEFAULT_PATCHES_DIR / "course_tool_notebook_spec.json"
        ops = json.loads(spec_path.read_text(encoding="utf-8"))
        apply_patch_spec(args.path, ops, patches_dir=DEFAULT_PATCHES_DIR, backup=not args.no_backup, dry_run=args.dry_run)

    elif args.command == "recipe-readme":
        update_readme_docs(args.path, dry_run=args.dry_run)

    elif args.command == "deploy":
        deploy_patch_system(target_utilities_dir=args.target_dir)

    elif args.command == "recover-lines":
        recovery_utils.extract_file_lines_from_transcript(
            transcript_path=args.transcript,
            file_identifier=args.file_id
        )
        # analyze gaps
        lines = recovery_utils.extract_file_lines_from_transcript(args.transcript, args.file_id)
        res = recovery_utils.analyze_line_gaps(lines, expected_total=args.expected_total)
        safe_print(f"📊 Extracted {res['total_found']} line(s), range: {res['min_line']}..{res['max_line']}, missing: {res.get('missing_count', 0)}")
        if res.get("gaps"):
            safe_print(f"   Gaps: {res['gaps']}")
        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                for l_no in sorted(lines.keys()):
                    f.write(f"{l_no:04d}: {lines[l_no]}\n")
            safe_print(f"💾 Dumped lines to: {args.output}")

    elif args.command == "recover-tools":
        extracted = recovery_utils.extract_tool_call_arguments(
            transcript_path=args.transcript,
            query=args.query
        )
        safe_print(f"🔍 Found {len(extracted)} matching tool argument(s)")
        if args.output_dir:
            out_d = pathlib.Path(args.output_dir)
            out_d.mkdir(parents=True, exist_ok=True)
            for idx, item in enumerate(extracted, start=1):
                fname = f"extracted_{idx}_{item['tool']}_{item['argument']}.py"
                (out_d / fname).write_text(str(item["content"]), encoding="utf-8")
                safe_print(f"   Saved -> {out_d / fname}")


if __name__ == "__main__":
    main()
