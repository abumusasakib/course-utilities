#!/usr/bin/env python3
"""
Slide & PDF Extraction and Mining Helpers
Provides general-purpose utilities for extracting text, filtering slides, searching keywords,
and locating tabular/case data from course slides (PDF) using PyMuPDF (fitz) or pypdf.
"""

import os
import sys
import re
import argparse
from typing import List, Optional, Dict, Any

try:
    import fitz  # PyMuPDF
    HAVE_PYMUPDF = True
except ImportError:
    HAVE_PYMUPDF = False

try:
    import pypdf
    HAVE_PYPDF = True
except ImportError:
    HAVE_PYPDF = False


def extract_pdf_pages(
    pdf_path: str,
    output_file: Optional[str] = None,
    engine: str = "auto"
) -> str:
    """
    Extracts text page-by-page from a PDF file using PyMuPDF or pypdf.
    """
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    use_pymupdf = False
    if engine == "pymupdf" or (engine == "auto" and HAVE_PYMUPDF):
        use_pymupdf = True
    elif not HAVE_PYPDF and not HAVE_PYMUPDF:
        raise RuntimeError("Neither PyMuPDF nor pypdf is installed.")

    extracted_blocks = []
    base_name = os.path.basename(pdf_path)

    if use_pymupdf and HAVE_PYMUPDF:
        doc = fitz.open(pdf_path)
        for i, page in enumerate(doc):
            text = page.get_text() or ""
            extracted_blocks.append(f"============================== {base_name} - Page {i+1} ==============================\n{text}\n")
    else:
        reader = pypdf.PdfReader(pdf_path)
        for i, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            extracted_blocks.append(f"============================== {base_name} - Page {i+1} ==============================\n{text}\n")

    full_output = "\n".join(extracted_blocks)

    if output_file:
        os.makedirs(os.path.dirname(os.path.abspath(output_file)), exist_ok=True)
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(full_output)

    return full_output


def extract_batch_pdfs(
    pdf_paths: List[str],
    output_file: Optional[str] = None,
    engine: str = "auto"
) -> str:
    """
    Extracts text from a list of PDF files into a single consolidated text stream.
    """
    all_outputs = []
    for path in pdf_paths:
        if os.path.exists(path):
            all_outputs.append(extract_pdf_pages(path, engine=engine))
    combined = "\n".join(all_outputs)
    if output_file:
        os.makedirs(os.path.dirname(os.path.abspath(output_file)), exist_ok=True)
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(combined)
    return combined


def filter_slides_by_keywords(
    input_text_or_file: str,
    keywords: List[str],
    output_file: Optional[str] = None
) -> str:
    """
    Filters page blocks in an extracted slide text stream by keyword matches.
    """
    if os.path.isfile(input_text_or_file):
        with open(input_text_or_file, "r", encoding="utf-8") as f:
            content = f.read()
    else:
        content = input_text_or_file

    pages = content.split("==============================")
    matches = []
    lower_keywords = [k.lower().strip() for k in keywords if k.strip()]

    for p in pages:
        p_clean = p.strip()
        if not p_clean:
            continue
        p_lower = p_clean.lower()
        if any(kw in p_lower for kw in lower_keywords):
            matches.append(f"============================== {p_clean}")

    filtered_res = "\n\n".join(matches)
    if output_file:
        os.makedirs(os.path.dirname(os.path.abspath(output_file)), exist_ok=True)
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(filtered_res)

    return filtered_res


def find_tables_and_metrics(
    input_text_or_file: str,
    output_file: Optional[str] = None
) -> str:
    """
    Scans extracted slides for candidate tables, percentage comparisons, and metric distributions.
    """
    if os.path.isfile(input_text_or_file):
        with open(input_text_or_file, "r", encoding="utf-8") as f:
            content = f.read()
    else:
        content = input_text_or_file

    pages = content.split("==============================")
    candidate_blocks = []

    table_indicators = [
        "%", "table", "rate", "tpr", "fpr", "ppv", "accuracy",
        "treatment a", "treatment b", "vs", "small stones", "large stones",
        "ratio", "disparity", "dataset", "matrix"
    ]

    for p in pages:
        p_clean = p.strip()
        if not p_clean:
            continue
        lines = [line.strip() for line in p_clean.split("\n") if line.strip()]
        # Check if page has structured percentages or tabular keywords
        has_table_pipe = any("|" in line for line in lines)
        has_percentage_dense = sum(1 for line in lines if "%" in line) >= 2
        has_keywords = any(any(ind in line.lower() for ind in table_indicators) for line in lines)

        if has_table_pipe or has_percentage_dense or (has_keywords and len(lines) >= 3):
            candidate_blocks.append(f"============================== {p_clean}")

    out_res = "\n\n".join(candidate_blocks)
    if output_file:
        os.makedirs(os.path.dirname(os.path.abspath(output_file)), exist_ok=True)
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(out_res)

    return out_res


def main():
    parser = argparse.ArgumentParser(description="Slide & PDF Extraction and Mining Utility")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # dump-pdf
    p_dump = subparsers.add_parser("dump-pdf", help="Extract all text from a PDF file")
    p_dump.add_argument("pdf_path", help="Path to PDF")
    p_dump.add_argument("--output", "-o", help="Output text file path")
    p_dump.add_argument("--engine", choices=["auto", "pymupdf", "pypdf"], default="auto")

    # dump-dir
    p_dir = subparsers.add_parser("dump-dir", help="Extract text from all PDFs in a directory")
    p_dir.add_argument("dir_path", help="Path to folder containing PDFs")
    p_dir.add_argument("--output", "-o", help="Output consolidated text file path")
    p_dir.add_argument("--engine", choices=["auto", "pymupdf", "pypdf"], default="auto")

    # filter
    p_filter = subparsers.add_parser("filter", help="Filter slide dump by keywords")
    p_filter.add_argument("input", help="Path to extracted text file")
    p_filter.add_argument("--keywords", "-k", required=True, help="Comma-separated keywords")
    p_filter.add_argument("--output", "-o", help="Output filtered text file path")

    # find-tables
    p_tbl = subparsers.add_parser("find-tables", help="Scan slide dump for tabular data and metrics")
    p_tbl.add_argument("input", help="Path to extracted text file")
    p_tbl.add_argument("--output", "-o", help="Output candidate tables text file path")

    args = parser.parse_args()

    if args.command == "dump-pdf":
        res = extract_pdf_pages(args.pdf_path, output_file=args.output, engine=args.engine)
        if not args.output:
            print(res)
        else:
            print(f"Extracted PDF to {args.output}")

    elif args.command == "dump-dir":
        import glob
        pdfs = sorted(glob.glob(os.path.join(args.dir_path, "*.pdf")))
        res = extract_batch_pdfs(pdfs, output_file=args.output, engine=args.engine)
        print(f"Extracted {len(pdfs)} PDF(s) to {args.output or 'stdout'}")

    elif args.command == "filter":
        kws = [k.strip() for k in args.keywords.split(",") if k.strip()]
        res = filter_slides_by_keywords(args.input, kws, output_file=args.output)
        print(f"Filtered slides saved to {args.output or 'stdout'}")

    elif args.command == "find-tables":
        res = find_tables_and_metrics(args.input, output_file=args.output)
        print(f"Found candidate tables and metrics saved to {args.output or 'stdout'}")


if __name__ == "__main__":
    main()
