import zipfile
import xml.etree.ElementTree as ET
import os
import sys

# Force stdout to be utf-8
sys.stdout.reconfigure(encoding='utf-8')

def extract_docx_text(docx_path, search_query=None):
    try:
        with zipfile.ZipFile(docx_path) as z:
            xml_content = z.read('word/document.xml')
            root = ET.fromstring(xml_content)
            
            paragraphs_text = []
            for paragraph in root.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p'):
                parts = []
                for child in paragraph.iter():
                    if child.tag == '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t':
                        if child.text:
                            parts.append(child.text)
                    elif child.tag == '{http://schemas.openxmlformats.org/officeDocument/2006/math}t':
                        if child.text:
                            parts.append(child.text)
                
                text = "".join(parts)
                if text.strip():
                    if search_query and search_query.lower() not in text.lower():
                        continue
                    paragraphs_text.append(text)
            return "\n".join(paragraphs_text)
    except Exception as e:
        return f"Error reading DOCX: {e}"

if __name__ == "__main__":
    docx_path = r"d:\courses\materials\CSC203\senior faculty\slides\CSE203_Midterm_Solutions_SetA.docx"
    if os.path.exists(docx_path):
        print(extract_docx_text(docx_path))
    else:
        print("Docx file not found")
