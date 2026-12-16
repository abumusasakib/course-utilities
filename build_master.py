#!/usr/bin/env python3
"""
Master Notes Builder Utility
Consolidates individual modular markdown lecture notes into a single cohesive,
master lecture notes document with automated numbering, metadata cleaning,
and table of contents/separator formatting.

Usage Examples:
    # Build master note for a directory
    python build_master.py --dir "d:\courses\pmaide\cse905\lecture notes" --title "CSE 905: Advanced Machine Learning & Deep Learning"

    # Specify custom output path
    python build_master.py --dir "d:\courses\pmaide\cse905\lecture notes" --output "d:\courses\pmaide\cse905\lecture notes\CSE905_Master.md"

    # Automatically compile to PDF right after building
    python build_master.py --dir "d:\courses\pmaide\cse905\lecture notes" --pdf
"""

import os
import sys
import re
import glob
import argparse
from pathlib import Path
from typing import List, Optional, Tuple


def clean_markdown_chapter(content: str) -> str:
    """Strip YAML frontmatter, existing top-level H1, and redundant leading/trailing whitespace."""
    c = content.strip()
    # Strip YAML frontmatter
    if c.startswith("---"):
        c = re.sub(r"^---[\s\S]*?---\n*", "", c).strip()
    # Strip top-level # title if present
    c = re.sub(r"^#\s+.*?\n+", "", c).strip()
    return c


def discover_lecture_notes(notes_dir: str) -> List[Tuple[str, str]]:
    """
    Find and sort markdown lecture files matching standard course naming schemes
    (e.g., 01_Introduction.md, Unit 01.md, Lecture_01.md, etc.)
    Excludes master files, READMEs, scratch scripts, and temporary files.
    """
    ignore_stems = {
        "readme", "llm_output", "backprop_iter2", "preprocessed_input"
    }

    candidates = []
    for fpath in glob.glob(os.path.join(notes_dir, "*.md")):
        fname = os.path.basename(fpath)
        stem = Path(fpath).stem.lower()

        # Ignore non-lecture notes
        if stem in ignore_stems or "complete" in stem or "master" in stem:
            continue

        # Extract number if available for sorting
        match = re.search(r"(\d+)", stem)
        order = int(match.group(1)) if match else 9999
        candidates.append((order, fpath))

    candidates.sort(key=lambda x: (x[0], x[1]))

    results = []
    for order, fpath in candidates:
        stem = Path(fpath).stem
        # Generate a clean title from stem
        clean_name = stem.replace("_", " ").strip()
        # Format as 'Lecture XX: ...'
        if re.match(r"^\d+", clean_name):
            clean_name = re.sub(r"^0*(\d+)\s*", r"Lecture \1: ", clean_name)
        elif clean_name.lower().startswith("unit"):
            clean_name = re.sub(r"^unit\s*0*(\d+)[:\s]*", r"Lecture \1: ", clean_name, flags=re.IGNORECASE)
        results.append((fpath, clean_name))

    return results


def build_master_notes(
    notes_dir: str,
    output_path: Optional[str] = None,
    course_title: Optional[str] = None,
    compile_pdf: bool = False
) -> str:
    """
    Consolidate modular lecture notes in notes_dir into a single master document.
    """
    notes_dir = os.path.abspath(notes_dir)
    lecture_files = discover_lecture_notes(notes_dir)

    if not lecture_files:
        raise ValueError(f"No lecture notes markdown files found in {notes_dir}")

    # Determine course title
    if not course_title:
        parent_name = os.path.basename(os.path.dirname(notes_dir)).upper()
        course_title = f"{parent_name}: Complete Lecture Notes"

    out_lines = [
        f"# {course_title}",
        "",
        f"## Consolidated Master Lecture Notes (Lectures 01 - {len(lecture_files):02d})",
        "",
        "---",
        ""
    ]

    print(f"Discovered {len(lecture_files)} lecture note(s) in {notes_dir}:")
    for fpath, title in lecture_files:
        print(f"  - [{title}] <- {os.path.basename(fpath)}")
        with open(fpath, "r", encoding="utf-8") as f:
            content = f.read()

        cleaned = clean_markdown_chapter(content)
        out_lines.append(f"# {title}\n")
        out_lines.append(cleaned)
        out_lines.append("\n---\n")

    master_content = "\n".join(out_lines).strip() + "\n"

    # Default output path
    if not output_path:
        course_code = re.search(r"([A-Z]{2,4}\s*\d{3,4})", course_title)
        prefix = course_code.group(1).replace(" ", "") if course_code else "Course"
        output_path = os.path.join(notes_dir, f"{prefix}_Complete_Lecture_Notes.md")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(master_content)

    print(f"Successfully created master lecture notes: {output_path} ({len(master_content)} characters)")

    if compile_pdf:
        pdf_path = str(Path(output_path).with_suffix(".pdf"))
        print(f"Compiling PDF -> {pdf_path}...")
        try:
            # Try importing course_tool md_to_pdf
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import course_tool
            course_tool.convert_md_to_pdf(output_path, pdf_path)
            print(f"Successfully compiled master PDF: {pdf_path}")
        except Exception as e:
            print(f"Warning: PDF compilation encountered an error: {e}")

    return output_path


def main():
    parser = argparse.ArgumentParser(description="Consolidate modular markdown lecture notes into a master document.")
    parser.add_argument("--dir", "-d", default=".", help="Directory containing modular lecture notes (default: current directory)")
    parser.add_argument("--output", "-o", default=None, help="Output master markdown file path (default: auto-detected in dir)")
    parser.add_argument("--title", "-t", default=None, help="Course title for top-level header")
    parser.add_argument("--pdf", action="store_true", help="Automatically compile output markdown to PDF via course_tool")

    args = parser.parse_args()
    build_master_notes(args.dir, output_path=args.output, course_title=args.title, compile_pdf=args.pdf)


if __name__ == "__main__":
    main()
