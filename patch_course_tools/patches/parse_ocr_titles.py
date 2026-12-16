with open(r'D:\courses\utilities\patch_course_tools\patches\unit5_ocr_summary.txt', 'r', encoding='utf-8') as f:
    text = f.read()

slides = text.split("=== SLIDE ")
print(f"Total slides found: {len(slides)-1}")
for s in slides[1:]:
    lines = [line.strip() for line in s.split("\n") if line.strip() and not line.strip().startswith("[IMAGE OCR]:")]
    if lines:
        slide_num = lines[0]
        # find meaningful text lines
        content_lines = [l for l in lines[1:] if len(l) > 2 and "Deep" not in l and "MIT" not in l]
        title = content_lines[0] if content_lines else "(No text)"
        print(f"Slide {slide_num}: {title[:75]}")
