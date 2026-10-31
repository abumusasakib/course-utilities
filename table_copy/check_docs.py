import os
import sys
import argparse

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding='utf-8')

from table_copy import inspect_docx_elements

def main():
    parser = argparse.ArgumentParser(description="Inspect sequentially and print paragraphs and tables in a DOCX file.")
    parser.add_argument("doc", help="Path to DOCX file")
    
    args = parser.parse_args()
    inspect_docx_elements(args.doc)

if __name__ == "__main__":
    main()
