import os
import sys
import argparse

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding='utf-8')

from table_copy import copy_header_table

def main():
    parser = argparse.ArgumentParser(description="Copy header tables from a source DOCX to a destination DOCX.")
    parser.add_argument("src", help="Path to source DOCX file")
    parser.add_argument("dest", help="Path to destination DOCX file")
    parser.add_argument("--logo", help="Optional path to logo image to replace in the first cell")
    parser.add_argument("--logo-width", type=float, default=0.791, help="Width in inches for the logo image (default: 0.791)")
    
    args = parser.parse_args()
    copy_header_table(args.src, args.dest, logo_path=args.logo, logo_width=args.logo_width)
    print("Tables copied successfully!")

if __name__ == "__main__":
    main()
