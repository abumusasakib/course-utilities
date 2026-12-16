import sys
from pptx import Presentation

prs = Presentation(r'd:\courses\pmaide\cse905\lectures\Unit 5 RNN.pptx')
with open(r'D:\courses\utilities\patch_course_tools\patches\unit5_slides_dump.txt', 'w', encoding='utf-8') as out:
    out.write(f"Total slides: {len(prs.slides)}\n")
    for idx, slide in enumerate(prs.slides, 1):
        text_pieces = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for paragraph in shape.text_frame.paragraphs:
                    t = paragraph.text.strip()
                    if t:
                        text_pieces.append(t)
        if text_pieces:
            full_text = " \n ".join(text_pieces)
            out.write(f"=== SLIDE {idx} ===\n")
            out.write(full_text + "\n\n")
print("Dump completed successfully!")