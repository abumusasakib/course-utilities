"""
Module: extract_pdf.py
Description: A high-performance command-line utility for text extraction and keyword 
             searching within PDF documents. Uses PyMuPDF (fitz) for PDF parsing.
"""

import fitz
import sys

def extract_text(pdf_path, pages=None):
    """
    Extracts and prints the text content from a specified PDF file for targeted pages.

    This function reads page content from a PDF document. To avoid standard output encoding 
    limitations (especially under Windows terminals), it writes the encoded UTF-8 byte stream 
    directly to the stdout buffer.

    Parameters:
    -----------
    pdf_path : str
        The absolute or relative path to the target PDF document.
    pages : list of int, optional
        A collection of 0-indexed page numbers to extract. If omitted (or None), 
        the function extracts text from all pages in the document.

    Returns:
    --------
    None
    """
    try:
        # Open the PDF document using PyMuPDF (fitz)
        doc = fitz.open(pdf_path)
        
        # If no page indexes are specified, default to extracting all pages
        if pages is None:
            pages = range(len(doc))
            
        # Iterate and extract text from the selected page subset
        for i in pages:
            # Construct a page header and retrieve clean text content
            text = f"--- Page {i+1} ---\n" + doc[i].get_text()
            
            # Direct binary write to the standard output buffer using UTF-8 to prevent charmap errors
            sys.stdout.buffer.write(text.encode('utf-8'))
            sys.stdout.buffer.write(b"\n")
            
    except Exception as e:
        print(f"[Error] Failed to extract PDF text: {e}")

def search_text(pdf_path, keyword):
    """
    Performs a case-insensitive keyword search across all pages of a PDF document.

    When a match is found on any page, the entire text content of that page is printed,
    prefixed with the matching page indicator.

    Parameters:
    -----------
    pdf_path : str
        The absolute or relative path to the target PDF document.
    keyword : str
        The query term or phrase to search for inside the document.

    Returns:
    --------
    None
    """
    try:
        # Open the PDF document
        doc = fitz.open(pdf_path)
        
        # Sequentially search every page of the document
        for i in range(len(doc)):
            text = doc[i].get_text()
            
            # Check if the search term exists in the page text (case-insensitive)
            if keyword.lower() in text.lower():
                print(f"--- Found in Page {i+1} ---")
                
                # Write page content securely as a UTF-8 byte stream
                sys.stdout.buffer.write(text.encode('utf-8'))
                sys.stdout.buffer.write(b"\n")
                
    except Exception as e:
        print(f"[Error] Failed during keyword search: {e}")

if __name__ == "__main__":
    # Ensure at least the PDF file path is supplied
    if len(sys.argv) < 2:
        print("Usage:")
        print("  Text Extraction: python extract_pdf.py <pdf_path> [page_num_1] [page_num_2] ...")
        print("  Keyword Search:  python extract_pdf.py <pdf_path> <keyword>")
        sys.exit(1)
        
    pdf_path = sys.argv[1]
    
    # Branching logic based on command-line arguments:
    # If the second argument is a string (and not a sequence of numbers), initiate a keyword search.
    if len(sys.argv) > 2 and not sys.argv[2].isdigit():
        search_text(pdf_path, sys.argv[2])
    else:
        # Otherwise, parse any trailing arguments as 0-indexed page numbers for text extraction.
        pages = [int(x) for x in sys.argv[2:]] if len(sys.argv) > 2 else None
        extract_text(pdf_path, pages)
