import xml.etree.ElementTree as ET
import sys
import zipfile
import os

sys.stdout.reconfigure(encoding='utf-8')

def parse_pages_arg(pages_str):
    if not pages_str:
        return None
    pages = set()
    for part in pages_str.split(','):
        if '-' in part:
            try:
                start, end = part.split('-')
                pages.update(range(int(start), int(end) + 1))
            except ValueError:
                pass
        else:
            try:
                pages.add(int(part))
            except ValueError:
                pass
    return pages

def extract_pptx_text(pptx_path, search_query=None, pages=None):
    target_slides = parse_pages_arg(pages)
    try:
        texts = []
        with zipfile.ZipFile(pptx_path) as z:
            slide_files = [f for f in z.namelist() if f.startswith('ppt/slides/slide') and f.endswith('.xml')]
            def get_slide_num(name):
                base = os.path.basename(name).replace('slide', '').replace('.xml', '')
                try:
                    return int(base)
                except ValueError:
                    return 9999
            slide_files.sort(key=get_slide_num)
            for sf in slide_files:
                slide_num = get_slide_num(sf)
                if target_slides and slide_num not in target_slides:
                    continue
                    
                xml_content = z.read(sf)
                root = ET.fromstring(xml_content)
                slide_texts = []
                for t_elem in root.iter('{http://schemas.openxmlformats.org/drawingml/2006/main}t'):
                    if t_elem.text:
                        slide_texts.append(t_elem.text.strip())
                if slide_texts:
                    slide_str = "\n".join(slide_texts)
                    if search_query and search_query.lower() not in slide_str.lower():
                        continue
                        
                    texts.append(f"\n--- Slide {slide_num} ---")
                    seen = set()
                    for t in slide_texts:
                        if t and t not in seen:
                            texts.append(t)
                            seen.add(t)
        return "\n".join(texts)
    except Exception as e:
        return f"Error reading PPTX: {e}"

if __name__ == "__main__":
    xml_path = r"d:\courses\materials\CSC203\senior faculty\slides\L3_pointers_node.xml"
    if os.path.exists(xml_path):
        with open(xml_path, 'r', encoding='utf-8') as f:
            text = f.read()
        root = ET.fromstring(text)
        texts = []
        for t_elem in root.iter('{http://schemas.openxmlformats.org/drawingml/2006/main}t'):
            if t_elem.text:
                texts.append(t_elem.text.strip())
        seen = set()
        for t in texts:
            if t and t not in seen:
                print(t)
                seen.add(t)
    else:
        print("XML slide file not found")
