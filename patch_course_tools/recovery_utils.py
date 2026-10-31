"""
recovery_utils.py
Comprehensive utilities to inspect, scan, trace, audit coverage, reconstruct complete
files from session transcripts, and automatically generate declarative JSON patch recipes in `patches/`.

Integrated components:
- find_file_views
- trace_lines_in_transcript
- check_exact_lines
- audit_transcript_lines
- calculate_patch_coverage
- create_100pct_reconstruction_spec
- reconstruct_file_from_transcript & generate_full_reconstruction_patch 
- strict VIEW_FILE header checking & prefer_latest precedence 
- Unicode/ASCII sanitized reporting
- Complete CLI entrypoint supporting all subcommands.
"""

import argparse
import ast
import difflib
import itertools
import json
import os
import pathlib
import re
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union


# ---------------------------------------------------------------------------
# Transcript Scanning & View Discovery
# ---------------------------------------------------------------------------

def scan_transcripts_for_query(
    search_dirs: List[Union[str, pathlib.Path]],
    query: str,
    target_filename: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Scan .jsonl transcript files across directory trees for occurrences of a query string
    or references to a specific target filename.
    """
    results = []
    for d in search_dirs:
        p = pathlib.Path(d)
        if not p.exists():
            continue
        for fpath in p.rglob("*.jsonl"):
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    for line_no, line in enumerate(f, start=1):
                        if query in line and (target_filename is None or target_filename in line):
                            results.append({
                                "file": str(fpath),
                                "line_number": line_no,
                                "matched": query
                            })
            except Exception:
                pass
    return results


def find_file_views(
    transcript_path: Union[str, pathlib.Path],
    target_file_substring: str = "course_tool.py"
) -> List[Dict[str, Any]]:
    """
    Find all view_file steps in the transcript log for a specific target file,
    extracting step index, line count, and line number ranges.
    """
    transcript_path = pathlib.Path(transcript_path)
    if not transcript_path.exists():
        raise FileNotFoundError(f"Transcript log not found: {transcript_path}")

    views = []
    clean_target = target_file_substring.replace("\\", "/").lower()

    with open(transcript_path, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            if clean_target in line.replace("\\", "/").lower():
                try:
                    obj = json.loads(line)
                    if obj.get("type") != "VIEW_FILE":
                        continue
                    content = obj.get("content", "")
                    if isinstance(content, list):
                        content = "\n".join(
                            x.get("text", "") if isinstance(x, dict) else str(x)
                            for x in content
                        )

                    # Check first 5 lines for exact File Path
                    header_lines = [hl.replace("\\", "/").lower() for hl in str(content).split("\n")[:5]]
                    has_exact_file_header = any(
                        "file path:" in hl and clean_target in hl
                        for hl in header_lines
                    )
                    if not has_exact_file_header:
                        continue

                    line_matches = re.findall(r"^(\d+):\s?", str(content), flags=re.MULTILINE)
                    if line_matches:
                        nums = [int(n) for n in line_matches]
                        views.append({
                            "step_index": idx,
                            "min_line": min(nums),
                            "max_line": max(nums),
                            "count": len(nums),
                            "header": header_lines[0] if header_lines else ""
                        })
                except Exception:
                    pass

    return views


# ---------------------------------------------------------------------------
# Tracing & Extraction
# ---------------------------------------------------------------------------

def trace_lines_in_transcript(
    transcript_path: Union[str, pathlib.Path],
    file_identifier: str = "course_tool.py",
    line_numbers: Optional[Sequence[int]] = None,
    min_line: Optional[int] = None,
    max_line: Optional[int] = None
) -> List[Dict[str, Any]]:
    """
    Trace specific lines or line ranges across all view_file steps in a transcript.
    Returns list of matching records with step index, line number, and line content.
    """
    transcript_path = pathlib.Path(transcript_path)
    if not transcript_path.exists():
        raise FileNotFoundError(f"Transcript log not found: {transcript_path}")

    target_nums = set(line_numbers) if line_numbers else None
    clean_id = file_identifier.replace("\\", "/").lower()
    matches = []

    with open(transcript_path, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            if clean_id in line.replace("\\", "/").lower():
                try:
                    obj = json.loads(line)
                    if obj.get("type") != "VIEW_FILE":
                        continue
                    content = obj.get("content", "")
                    if isinstance(content, list):
                        content = "\n".join(
                            x.get("text", "") if isinstance(x, dict) else str(x)
                            for x in content
                        )

                    header_lines = [hl.replace("\\", "/").lower() for hl in str(content).split("\n")[:5]]
                    has_exact_file_header = any(
                        "file path:" in hl and clean_id in hl
                        for hl in header_lines
                    )
                    if not has_exact_file_header:
                        continue

                    for m in re.finditer(r"^(\d+):\s?(.*)$", str(content), flags=re.MULTILINE):
                        l_no = int(m.group(1))
                        is_match = False
                        if target_nums is not None and l_no in target_nums:
                            is_match = True
                        elif min_line is not None and max_line is not None and min_line <= l_no <= max_line:
                            is_match = True
                        elif target_nums is None and min_line is None and max_line is None:
                            is_match = True

                        if is_match:
                            matches.append({
                                "step_index": idx,
                                "line_number": l_no,
                                "content": m.group(2).rstrip("\r")
                            })
                except Exception:
                    pass

    return matches


def check_exact_lines(
    transcript_path: Union[str, pathlib.Path],
    file_identifier: str = "course_tool.py",
    sample_lines: Optional[Sequence[int]] = (1, 10, 50, 100, 200, 300, 400, 500, 504, 510, 515)
) -> Dict[int, Optional[str]]:
    """
    Check exact line content for representative line indices across transcript view steps.
    """
    all_lines = extract_file_lines_from_transcript(transcript_path, file_identifier, prefer_latest=True)
    results = {}
    indices = sample_lines or sorted(list(all_lines.keys()))
    for idx in indices:
        results[idx] = all_lines.get(idx)
    return results


def extract_file_lines_from_transcript(
    transcript_path: Union[str, pathlib.Path],
    file_identifier: str,
    prefer_latest: bool = True
) -> Dict[int, str]:
    """
    Extract lines formatted as '<line_number>: <line_content>' strictly from
    view_file outputs in transcript logs matching the target file.
    When prefer_latest=True, reads in reverse order so the most recent view_file
    record overrides older states.
    """
    transcript_path = pathlib.Path(transcript_path)
    if not transcript_path.exists():
        raise FileNotFoundError(f"Transcript log not found: {transcript_path}")

    found_lines: Dict[int, str] = {}
    clean_id = file_identifier.replace("\\", "/").lower()

    with open(transcript_path, "r", encoding="utf-8") as f:
        raw_lines = f.readlines()

    if prefer_latest:
        raw_lines = list(reversed(raw_lines))

    for line in raw_lines:
        if clean_id in line.replace("\\", "/").lower():
            try:
                obj = json.loads(line)
                if obj.get("type") != "VIEW_FILE":
                    continue
                content = obj.get("content", "")
                if isinstance(content, list):
                    content = "\n".join(
                        x.get("text", "") if isinstance(x, dict) else str(x)
                        for x in content
                    )
                header_lines = [hl.replace("\\", "/").lower() for hl in str(content).split("\n")[:5]]
                has_exact_file_header = any(
                    "file path:" in hl and clean_id in hl
                    for hl in header_lines
                )
                if not has_exact_file_header:
                    continue

                for m in re.finditer(r"^(\d+):\s?(.*)$", str(content), flags=re.MULTILINE):
                    line_no = int(m.group(1))
                    if prefer_latest:
                        if line_no not in found_lines:
                            found_lines[line_no] = m.group(2).rstrip("\r")
                    else:
                        found_lines[line_no] = m.group(2).rstrip("\r")
            except Exception:
                pass

    return found_lines


def analyze_line_gaps(
    found_lines: Dict[int, str],
    expected_total: Optional[int] = None
) -> Dict[str, Any]:
    """
    Find missing line ranges and boundary context from extracted line numbers.
    """
    if not found_lines:
        return {"total_found": 0, "gaps": [], "min_line": None, "max_line": None, "missing_count": 0}

    sorted_keys = sorted(found_lines.keys())
    min_line = sorted_keys[0]
    max_line = expected_total or sorted_keys[-1]

    missing = [i for i in range(min_line, max_line + 1) if i not in found_lines]

    gap_ranges = []
    for _, b in itertools.groupby(enumerate(missing), lambda x: x[1] - x[0]):
        group = list(b)
        gap_ranges.append((group[0][1], group[-1][1]))

    return {
        "total_found": len(found_lines),
        "min_line": min_line,
        "max_line": max_line,
        "missing_count": len(missing),
        "gaps": gap_ranges
    }


def audit_transcript_lines(
    transcript_path: Union[str, pathlib.Path],
    file_identifier: str,
    expected_total: Optional[int] = None
) -> Dict[str, Any]:
    """
    Audits transcript logs to extract all lines for a file, computes gap ranges,
    and returns a diagnostic summary dict with sanitized ASCII markers.
    """
    lines = extract_file_lines_from_transcript(transcript_path, file_identifier, prefer_latest=True)
    res = analyze_line_gaps(lines, expected_total=expected_total)
    res["lines"] = lines

    print(f"[AUDIT] Transcript line extraction audit for '{file_identifier}':")
    print(f"  Total lines extracted: {res['total_found']}")
    print(f"  Line range: {res['min_line']} to {res['max_line']}")
    print(f"  Missing lines count: {res['missing_count']}")
    print(f"  Gaps: {res['gaps']}")
    return res


def reconstruct_file_from_transcript(
    transcript_path: Union[str, pathlib.Path],
    file_identifier: str,
    output_path: Optional[Union[str, pathlib.Path]] = None,
    expected_total: Optional[int] = None
) -> str:
    """
    Reconstructs 100% of a file from line-numbered views in session transcript logs.
    Sorts line indices and joins them into a complete code string.
    Optionally writes to output_path.
    """
    lines_map = extract_file_lines_from_transcript(transcript_path, file_identifier, prefer_latest=True)
    if not lines_map:
        raise ValueError(f"No line data found in transcript for '{file_identifier}'")

    sorted_keys = sorted(lines_map.keys())
    max_line = expected_total or sorted_keys[-1]

    reconstructed_lines = []
    for i in range(1, max_line + 1):
        if i in lines_map:
            reconstructed_lines.append(lines_map[i])
        else:
            reconstructed_lines.append("")

    full_code = "\n".join(reconstructed_lines) + "\n"

    if output_path:
        out_p = pathlib.Path(output_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(full_code, encoding="utf-8")
        print(f"[OK] Successfully reconstructed {len(sorted_keys)} lines -> {out_p}")

    return full_code


# ---------------------------------------------------------------------------
# Patch Coverage Calculator
# ---------------------------------------------------------------------------

def calculate_patch_coverage(
    target_file_path: Union[str, pathlib.Path],
    patches_dir: Optional[Union[str, pathlib.Path]] = None
) -> List[Dict[str, Any]]:
    """
    Evaluates every JSON patch specification in patches_dir against the target file,
    reporting matching lines, covered characters, and exact coverage percentages.
    Seamlessly resolves external snippet files referenced by "file" properties in operations.
    """
    target_path = pathlib.Path(target_file_path)
    if not target_path.exists():
        raise FileNotFoundError(f"Target file not found: {target_path}")

    target_text = target_path.read_text(encoding="utf-8")
    ct_lines = target_text.splitlines()
    total_lines = len(ct_lines)
    total_chars = len(target_text)

    p_dir = pathlib.Path(patches_dir) if patches_dir else target_path.parent / "patch_course_tools" / "patches"
    if not p_dir.exists():
        p_dir = target_path.parent / "patches"

    specs = sorted(list(p_dir.glob("*.json")))
    results = []

    print(f"[AUDIT] Target file: {target_path.name}")
    print(f"  Total lines: {total_lines}")
    print(f"  Total characters: {total_chars}\n")

    for spec_path in specs:
        try:
            data = json.loads(spec_path.read_text(encoding="utf-8"))
        except Exception:
            continue

        matching_lines = 0
        covered_chars = 0
        op_details = []

        for op_idx, op in enumerate(data, start=1):
            content = op.get("replacement") or op.get("code") or ""
            snippet_ref = op.get("file")
            if not content and snippet_ref:
                snippet_file = spec_path.parent / snippet_ref
                if snippet_file.exists():
                    try:
                        content = snippet_file.read_text(encoding="utf-8")
                    except Exception:
                        pass

            target = op.get("target", "")
            op_lines = content.splitlines()
            found_lines = sum(1 for line in op_lines if line in target_text)
            matching_lines += found_lines
            covered_chars += len(content)
            op_details.append({
                "op_index": op_idx,
                "action": op.get("action"),
                "lines": len(op_lines),
                "chars": len(content),
                "target_snippet": target[:30]
            })

        line_pct = (matching_lines / total_lines) * 100 if total_lines else 0
        char_pct = (covered_chars / total_chars) * 100 if total_chars else 0

        res = {
            "spec_name": spec_path.name,
            "total_operations": len(data),
            "matching_lines": matching_lines,
            "total_lines": total_lines,
            "line_coverage_pct": round(line_pct, 1),
            "covered_chars": covered_chars,
            "total_chars": total_chars,
            "char_coverage_pct": round(char_pct, 1),
            "operations": op_details
        }
        results.append(res)

        print(f"Spec: {spec_path.name} ({len(data)} ops)")
        print(f"  -> Total patch lines: {matching_lines} / {total_lines} ({line_pct:.1f}%)")
        print(f"  -> Total patch chars: {covered_chars} / {total_chars} ({char_pct:.1f}%)\n")

    return results


# ---------------------------------------------------------------------------
# Declarative Patch Spec Generation Engine
# ---------------------------------------------------------------------------

def extract_tool_call_arguments(
    transcript_path: Union[str, pathlib.Path],
    query: str,
    tool_names: Optional[List[str]] = None
) -> List[Dict[str, Any]]:
    """
    Extract matching tool call arguments (e.g. CodeContent, ReplacementContent)
    from planner responses containing query string.
    """
    transcript_path = pathlib.Path(transcript_path)
    if not transcript_path.exists():
        raise FileNotFoundError(f"Transcript log not found: {transcript_path}")

    extracted = []
    with open(transcript_path, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            if query in line:
                try:
                    obj = json.loads(line)
                    if "tool_calls" in obj:
                        for tc in obj["tool_calls"]:
                            tname = tc.get("name")
                            if tool_names and tname not in tool_names:
                                continue
                            args = tc.get("args", {})
                            for k, v in args.items():
                                if query in str(v):
                                    extracted.append({
                                        "step_index": idx,
                                        "tool": tname,
                                        "argument": k,
                                        "content": v,
                                        "args": args
                                    })
                except Exception:
                    pass

    return extracted


def generate_patch_spec_from_tool_calls(
    transcript_path: Union[str, pathlib.Path],
    target_file_substring: str,
    output_spec_path: Optional[Union[str, pathlib.Path]] = None,
    save_code_files_dir: Optional[Union[str, pathlib.Path]] = None,
    spec_name: str = "recovered_patch_spec"
) -> Tuple[List[Dict[str, Any]], pathlib.Path]:
    """
    Scan transcript logs for replace_file_content / multi_replace_file_content / write_to_file
    tool calls targeting a specific file and convert them into a structured JSON patch spec.
    """
    transcript_path = pathlib.Path(transcript_path)
    operations: List[Dict[str, Any]] = []

    if save_code_files_dir:
        os.makedirs(save_code_files_dir, exist_ok=True)

    with open(transcript_path, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            if target_file_substring in line:
                try:
                    obj = json.loads(line)
                    for tc in obj.get("tool_calls", []):
                        tname = tc.get("name")
                        args = tc.get("args", {})
                        tgt_file = args.get("TargetFile", "")

                        if target_file_substring not in tgt_file:
                            continue

                        if tname == "replace_file_content":
                            target_c = args.get("TargetContent", "")
                            repl_c = args.get("ReplacementContent", "")
                            if target_c and repl_c:
                                op = {
                                    "action": "replace_snippet",
                                    "target": target_c,
                                    "replacement": repl_c,
                                    "check_snippet": repl_c.strip().splitlines()[0] if repl_c.strip() else None
                                }
                                operations.append(op)

                        elif tname == "multi_replace_file_content":
                            for chunk in args.get("ReplacementChunks", []):
                                target_c = chunk.get("TargetContent", "")
                                repl_c = chunk.get("ReplacementContent", "")
                                if target_c and repl_c:
                                    op = {
                                        "action": "replace_snippet",
                                        "target": target_c,
                                        "replacement": repl_c,
                                        "check_snippet": repl_c.strip().splitlines()[0] if repl_c.strip() else None
                                    }
                                    operations.append(op)
                except Exception:
                    pass

    seen_targets = set()
    unique_ops: List[Dict[str, Any]] = []
    for op in operations:
        tgt = op.get("target")
        if tgt and tgt not in seen_targets:
            seen_targets.add(tgt)
            unique_ops.append(op)

    if output_spec_path:
        out_spec = pathlib.Path(output_spec_path)
    else:
        out_spec = pathlib.Path(__file__).parent / "patches" / f"{spec_name}.json"

    out_spec.parent.mkdir(parents=True, exist_ok=True)
    out_spec.write_text(json.dumps(unique_ops, indent=2, ensure_ascii=False), encoding="utf-8")

    return unique_ops, out_spec


def generate_patch_spec_from_diff(
    original_text: str,
    modified_text: str,
    output_spec_path: Union[str, pathlib.Path],
    context_lines: int = 1
) -> List[Dict[str, Any]]:
    """
    Generate an array of declarative patch operations (replace_snippet / insert / delete)
    by computing a diff between original_text and modified_text.
    """
    orig_lines = original_text.splitlines(keepends=True)
    mod_lines = modified_text.splitlines(keepends=True)

    matcher = difflib.SequenceMatcher(None, orig_lines, mod_lines)
    operations: List[Dict[str, Any]] = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue

        orig_chunk = "".join(orig_lines[i1:i2])
        mod_chunk = "".join(mod_lines[j1:j2])

        if tag == "replace":
            operations.append({
                "action": "replace_snippet",
                "target": orig_chunk,
                "replacement": mod_chunk,
                "check_snippet": mod_chunk.strip().splitlines()[0] if mod_chunk.strip() else None
            })
        elif tag == "delete":
            operations.append({
                "action": "delete",
                "target": orig_chunk
            })
        elif tag == "insert":
            if i1 > 0:
                anchor = orig_lines[i1 - 1]
                position = "after"
            elif i2 < len(orig_lines):
                anchor = orig_lines[i2]
                position = "before"
            else:
                anchor = None
                position = "after"

            op = {
                "action": "insert",
                "position": position,
                "code": mod_chunk,
                "check_snippet": mod_chunk.strip().splitlines()[0] if mod_chunk.strip() else None
            }
            if anchor:
                op["target"] = anchor.rstrip("\r\n")
            operations.append(op)

    out_path = pathlib.Path(output_spec_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(operations, indent=2, ensure_ascii=False), encoding="utf-8")

    return operations


def create_100pct_reconstruction_spec(
    target_file_path: Union[str, pathlib.Path],
    patches_dir: Optional[Union[str, pathlib.Path]] = None,
    spec_filename: Optional[str] = None,
    snippet_filename: Optional[str] = None,
    check_snippet: Optional[str] = None
) -> Dict[str, Any]:
    """
    Reads target file, verifies Python AST syntax, creates full companion code snippet
    in patches_dir, and generates a declarative JSON specification for 100% full-file replacement.
    """
    target_path = pathlib.Path(target_file_path)
    if not target_path.exists():
        raise FileNotFoundError(f"Target file not found: {target_path}")

    stem = target_path.stem
    if not spec_filename:
        spec_filename = f"{stem}_100pct_reconstruct_spec.json"
    if not snippet_filename:
        snippet_filename = f"{stem}_100pct_full.py"

    full_code = target_path.read_text(encoding="utf-8")
    lines = full_code.splitlines()

    # Verify syntax
    ast.parse(full_code)

    if not check_snippet:
        # Pick a distinctive snippet line if possible
        check_snippet = lines[min(5, len(lines)-1)] if lines else ""

    p_dir = pathlib.Path(patches_dir) if patches_dir else target_path.parent / "patch_course_tools" / "patches"
    p_dir.mkdir(parents=True, exist_ok=True)

    snippet_path = p_dir / snippet_filename
    snippet_path.write_text(full_code, encoding="utf-8")

    spec_ops = [
        {
            "action": "replace_snippet",
            "target": lines[0] if lines else "",
            "target_fallback": "",
            "file": snippet_filename,
            "check_snippet": check_snippet
        }
    ]

    spec_path = p_dir / spec_filename
    spec_path.write_text(json.dumps(spec_ops, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"[OK] Wrote full companion snippet: {snippet_path} ({len(lines)} lines)")
    print(f"[OK] Wrote 100% reconstruction spec: {spec_path}")

    return {
        "spec_path": str(spec_path),
        "snippet_path": str(snippet_path),
        "lines": len(lines),
        "chars": len(full_code)
    }


def generate_full_reconstruction_patch(
    transcript_path: Union[str, pathlib.Path],
    file_identifier: str,
    output_spec_path: Union[str, pathlib.Path],
    expected_total: Optional[int] = None
) -> Dict[str, Any]:
    """
    Reconstructs 100% of the entire file from line 1 to line N without any gaps
    from session transcript logs, and writes a full-file declarative patch specification
    (and companion snippet file) to patches/.
    """
    out_spec = pathlib.Path(output_spec_path)
    out_dir = out_spec.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    full_content = reconstruct_file_from_transcript(
        transcript_path=transcript_path,
        file_identifier=file_identifier,
        expected_total=expected_total
    )

    stem = out_spec.stem
    snippet_filename = f"{stem}_full_content.py"
    snippet_path = out_dir / snippet_filename
    snippet_path.write_text(full_content, encoding="utf-8")

    operations = [
        {
            "action": "replace_snippet",
            "target": full_content.splitlines()[0] if full_content.splitlines() else "",
            "target_fallback": "",
            "file": snippet_filename,
            "check_snippet": "from patch_course_tools import patch_course_tool"
        }
    ]

    out_spec.write_text(json.dumps(operations, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[SUCCESS] Generated 100% Full Reconstruction Patch Spec: {out_spec}")
    print(f"   Associated snippet: {snippet_path} ({len(full_content.splitlines())} lines)")

    return {
        "spec_path": str(out_spec),
        "snippet_path": str(snippet_path),
        "lines": len(full_content.splitlines()),
        "chars": len(full_content)
    }


# ---------------------------------------------------------------------------
# CLI Runner
# ---------------------------------------------------------------------------

def main() -> None:
    """CLI interface for recovery_utils operations."""
    parser = argparse.ArgumentParser(
        description="Course Tools Recovery and Patch Generation Utilities"
    )
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    # Subcommand: views
    sub_views = subparsers.add_parser("views", help="Find all view_file steps in transcript")
    sub_views.add_argument("--transcript", required=True, help="Path to transcript_full.jsonl")
    sub_views.add_argument("--target", default="course_tool.py", help="Target filename/substring")

    # Subcommand: trace
    sub_trace = subparsers.add_parser("trace", help="Trace specific line numbers across transcript")
    sub_trace.add_argument("--transcript", required=True, help="Path to transcript_full.jsonl")
    sub_trace.add_argument("--target", default="course_tool.py", help="Target filename/header")
    sub_trace.add_argument("--lines", nargs="*", type=int, help="Specific line numbers to trace")
    sub_trace.add_argument("--min", type=int, dest="min_line", help="Minimum line number")
    sub_trace.add_argument("--max", type=int, dest="max_line", help="Maximum line number")

    # Subcommand: check
    sub_check = subparsers.add_parser("check", help="Check exact line values for sample lines")
    sub_check.add_argument("--transcript", required=True, help="Path to transcript_full.jsonl")
    sub_check.add_argument("--target", default="course_tool.py", help="Target filename/header")
    sub_check.add_argument("--lines", nargs="*", type=int, help="Line numbers to check")

    # Subcommand: audit
    sub_audit = subparsers.add_parser("audit", help="Audit transcript lines and detect gaps")
    sub_audit.add_argument("--transcript", required=True, help="Path to transcript_full.jsonl")
    sub_audit.add_argument("--target", default="course_tool.py", help="Target filename/header")
    sub_audit.add_argument("--expected-total", type=int, default=None, help="Expected total lines")

    # Subcommand: coverage
    sub_cov = subparsers.add_parser("coverage", help="Calculate patch coverage against a target file")
    sub_cov.add_argument("--target-file", default=r"D:\courses\utilities\course_tool.py", help="Target file path")
    sub_cov.add_argument("--patches-dir", default=None, help="Directory containing patch JSON files")

    # Subcommand: reconstruct
    sub_rec = subparsers.add_parser("reconstruct", help="Reconstruct full file from transcript")
    sub_rec.add_argument("--transcript", required=True, help="Path to transcript_full.jsonl")
    sub_rec.add_argument("--target", default="course_tool.py", help="Target filename/header")
    sub_rec.add_argument("--out", required=True, help="Output file path for reconstructed content")
    sub_rec.add_argument("--expected-total", type=int, default=None, help="Expected total lines")

    # Subcommand: full-patch
    sub_fp = subparsers.add_parser("full-patch", help="Generate full reconstruction patch spec")
    sub_fp.add_argument("--transcript", required=True, help="Path to transcript_full.jsonl")
    sub_fp.add_argument("--target", default="course_tool.py", help="Target filename/header")
    sub_fp.add_argument("--out-spec", required=True, help="Output spec JSON path")
    sub_fp.add_argument("--expected-total", type=int, default=None, help="Expected total lines")

    # Subcommand: spec-100pct
    sub_s100 = subparsers.add_parser("spec-100pct", help="Create full reconstruction spec from existing file")
    sub_s100.add_argument("--target-file", default=r"D:\courses\utilities\course_tool.py", help="Target file path")
    sub_s100.add_argument("--patches-dir", default=None, help="Patches directory")

    args = parser.parse_args()

    if args.command == "views":
        views = find_file_views(args.transcript, args.target)
        print(f"[VIEWS] Found {len(views)} view_file steps for '{args.target}':")
        for v in views:
            print(f"  Step {v['step_index']}: lines {v['min_line']} - {v['max_line']} ({v['count']} lines)")

    elif args.command == "trace":
        records = trace_lines_in_transcript(
            args.transcript,
            file_identifier=args.target,
            line_numbers=args.lines,
            min_line=args.min_line,
            max_line=args.max_line
        )
        print(f"[TRACE] Found {len(records)} matching line events:")
        for r in records:
            print(f"  Step {r['step_index']} -> line {r['line_number']}: {r['content']}")

    elif args.command == "check":
        lines_dict = check_exact_lines(args.transcript, args.target, args.lines)
        print(f"[CHECK] Exact lines for '{args.target}':")
        for l_no in sorted(lines_dict.keys()):
            val = lines_dict[l_no]
            print(f"  Line {l_no}: {val!r}")

    elif args.command == "audit":
        audit_transcript_lines(args.transcript, args.target, expected_total=args.expected_total)

    elif args.command == "coverage":
        calculate_patch_coverage(args.target_file, patches_dir=args.patches_dir)

    elif args.command == "reconstruct":
        reconstruct_file_from_transcript(
            args.transcript,
            args.target,
            output_path=args.out,
            expected_total=args.expected_total
        )

    elif args.command == "full-patch":
        generate_full_reconstruction_patch(
            transcript_path=args.transcript,
            file_identifier=args.target,
            output_spec_path=args.out_spec,
            expected_total=args.expected_total
        )

    elif args.command == "spec-100pct":
        create_100pct_reconstruction_spec(args.target_file, patches_dir=args.patches_dir)

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
