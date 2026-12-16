with open(r'D:\courses\utilities\patch_course_tools\patches\unit5_ocr_summary.txt', 'r', encoding='utf-8') as f:
    text = f.read()

slides = text.split("=== SLIDE ")
with open(r'D:\courses\utilities\patch_course_tools\patches\unit5_slides_clean.txt', 'w', encoding='utf-8') as out:
    for s in slides[1:]:
        lines = [line for line in s.split("\n") if line.strip()]
        if lines:
            s_num = lines[0].split(" ")[0]
            out.write(f"--- SLIDE {s_num} ---\n")
            for line in lines[1:]:
                if "[IMAGE OCR]:" in line or "6.S191" in line or "Introduction to Deep Learning" in line:
                    continue
                if len(line.strip()) > 3:
                    out.write(f"   {line.strip()}\n")
            out.write("\n")
print("Clean slides saved!")