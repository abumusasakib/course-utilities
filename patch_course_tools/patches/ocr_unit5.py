import os
import io
from pptx import Presentation
from PIL import Image
import pytesseract

pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

prs = Presentation(r'd:\courses\pmaide\cse905\lectures\Unit 5 RNN.pptx')
output_file = r'D:\courses\utilities\patch_course_tools\patches\unit5_ocr_summary.txt'

with open(output_file, 'w', encoding='utf-8') as out:
    out.write(f"Total slides: {len(prs.slides)}\n\n")
    for idx, slide in enumerate(prs.slides, 1):
        texts = []
        # Get shape text
        for shape in slide.shapes:
            if shape.has_text_frame:
                t = shape.text_frame.text.strip()
                if t:
                    texts.append(t)
            elif shape.shape_type == 13: # Picture
                try:
                    img = Image.open(io.BytesIO(shape.image.blob))
                    # Only OCR if image is reasonably large
                    if img.width > 200 and img.height > 100:
                        ocr_res = pytesseract.image_to_string(img).strip()
                        if ocr_res:
                            texts.append(f"[IMAGE OCR]:\n{ocr_res}")
                except Exception as e:
                    pass
        
        full_slide = "\n".join(texts).strip()
        out.write(f"=== SLIDE {idx} ===\n{full_slide}\n\n")
        if idx % 10 == 0:
            print(f"Processed slide {idx}/{len(prs.slides)}")

print("All slides processed and written to unit5_ocr_summary.txt!")
