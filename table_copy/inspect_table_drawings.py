import os
import sys
import argparse

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding='utf-8')

from table_copy import inspect_docx_drawings

def main():
    parser = argparse.ArgumentParser(description="Inspect runs in a cell paragraph of a DOCX table for drawing elements.")
    parser.add_argument("doc", help="Path to DOCX file")
    parser.add_argument("--table", type=int, default=0, help="Table index (default: 0)")
    parser.add_argument("--row", type=int, default=0, help="Row index (default: 0)")
    parser.add_argument("--cell", type=int, default=0, help="Cell index (default: 0)")
    parser.add_argument("--paragraph", type=int, default=0, help="Paragraph index (default: 0)")
    
    args = parser.parse_args()
    inspect_docx_drawings(args.doc, table_idx=args.table, row_idx=args.row, cell_idx=args.cell, paragraph_idx=args.paragraph)

if __name__ == "__main__":
    main()
