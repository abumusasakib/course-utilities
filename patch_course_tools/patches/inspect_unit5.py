from pptx import Presentation
prs = Presentation(r'd:\courses\pmaide\cse905\lectures\Unit 5 RNN.pptx')
print(f"Total slides: {len(prs.slides)}")
for idx, slide in enumerate(prs.slides, 1):
    shape_types = [shape.shape_type for shape in slide.shapes]
    has_text = any(shape.has_text_frame and shape.text_frame.text.strip() for shape in slide.shapes)
    num_images = sum(1 for shape in slide.shapes if shape.shape_type == 13) # 13 is picture
    print(f"Slide {idx}: shapes={len(slide.shapes)}, has_text={has_text}, images={num_images}")
