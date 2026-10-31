import fitz  # PyMuPDF
import os

def convert_pdf_to_images(pdf_path, output_dir, dpi=150):
    """
    Converts each page of a PDF file to a PNG image and saves it in the output directory.
    """
    if not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)
    
    try:
        doc = fitz.open(pdf_path)
        for i, page in enumerate(doc):
            pix = page.get_pixmap(dpi=dpi)
            output_path = os.path.join(output_dir, f"page_{i+1}.png")
            pix.save(output_path)
            print(f"Saved page {i+1} to {output_path}")
        return True
    except Exception as e:
        print(f"Error converting PDF to images: {e}")
        return False
