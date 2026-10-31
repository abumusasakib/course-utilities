import os
import sys
import argparse

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding='utf-8')

from table_copy import replace_docx_logo

def main():
    parser = argparse.ArgumentParser(description="Replace logo in a specific DOCX table cell paragraph.")
    parser.add_argument("doc", help="Path to DOCX file")
    parser.add_argument("logo", help="Path to logo image file")
    parser.add_argument("--logo-width", type=float, default=0.791, help="Width in inches for the logo image (default: 0.791)")
    parser.add_argument("--table", type=int, default=0, help="Table index (default: 0)")
    parser.add_argument("--row", type=int, default=0, help="Row index (default: 0)")
    parser.add_argument("--cell", type=int, default=0, help="Cell index (default: 0)")
    parser.add_argument("--paragraph", type=int, default=0, help="Paragraph index (default: 0)")
    
    args = parser.parse_args()
    replace_docx_logo(args.doc, args.logo, logo_width=args.logo_width, table_idx=args.table, row_idx=args.row, cell_idx=args.cell, paragraph_idx=args.paragraph)
    print("Logo replaced successfully!")

if __name__ == "__main__":
    main()
