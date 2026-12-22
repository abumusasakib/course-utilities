from __future__ import annotations
"""
Markdown to DOCX conversion utility.
Uses pandoc directly for high-fidelity conversion.
Reference: https://github.com/rawk7000/MD2Word
"""
import sys
import os
import re
import tempfile
import subprocess
import shutil
import urllib.request
import base64

try:
    import docx
except ImportError:
    print("python-docx is not installed. Let's try to install it.")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "python-docx"])
    import docx

from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

def render_mermaid_to_png(mermaid_code, output_png_path):
    try:
        # URL-safe base64 encode the mermaid code
        code_bytes = mermaid_code.strip().encode('utf-8')
        base64_string = base64.urlsafe_b64encode(code_bytes).decode('utf-8')
        url = f"https://mermaid.ink/img/{base64_string}?bgColor=!white"
        
        req = urllib.request.Request(
            url, 
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        )
        with urllib.request.urlopen(req, timeout=20) as response:
            with open(output_png_path, 'wb') as f:
                f.write(response.read())
        return True
    except Exception as e:
        print(f"Warning: Failed to render Mermaid diagram via mermaid.ink: {e}")
        return False

def convert_md_to_docx_pandoc(md_path, docx_path):
    print(f"Converting {md_path} -> {docx_path} using pandoc (reference: https://github.com/rawk7000/MD2Word)")
    
    try:
        with open(md_path, 'r', encoding='utf-8') as f:
            text = f.read()
            
        # Pre-process: Unescape escaped list numbers (e.g. "1\." -> "1.") so pandoc parses them as lists
        text = re.sub(r'^(\s*\d+)\\?\.\s+', r'\1. ', text, flags=re.MULTILINE)
        
        # Pre-process: Find and render Mermaid blocks to PNG, then replace them with markdown image references
        mermaid_blocks = re.findall(r'```mermaid\s*\n(.*?)\n```', text, flags=re.DOTALL)
        dest_dir = os.path.dirname(os.path.abspath(docx_path))
        
        for idx, block_code in enumerate(mermaid_blocks):
            png_filename = f"mermaid_diagram_{idx + 1}.png"
            png_path = os.path.join(dest_dir, png_filename)
            
            print(f"Rendering Mermaid diagram {idx + 1} to {png_path}...")
            if render_mermaid_to_png(block_code, png_path):
                # Replace with absolute path to image so pandoc finds it reliably
                raw_block = f"```mermaid\n{block_code}\n```"
                markdown_image = f"![Process Flow Diagram]({os.path.abspath(png_path)})"
                text = text.replace(raw_block, markdown_image)
        
        # Write to a temporary file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False, encoding='utf-8') as tmp:
            tmp.write(text)
            tmp_path = tmp.name
            
        try:
            cmd = ["pandoc", tmp_path, "-o", docx_path]
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                raise RuntimeError(f"Pandoc failed: {result.stderr}")
            print(f"Successfully saved to {docx_path}")
        finally:
            try:
                os.unlink(tmp_path)
            except Exception:
                pass
                
    except Exception as e:
        print(f"Error during conversion: {e}")
        sys.exit(1)

def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = docx.oxml.shared.OxmlElement('w:tcMar')
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        node = docx.oxml.shared.OxmlElement(f'w:{m}')
        node.set(docx.oxml.ns.qn('w:w'), str(val))
        node.set(docx.oxml.ns.qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def add_page_number(run):
    fldChar1 = docx.oxml.shared.OxmlElement('w:fldChar')
    fldChar1.set(docx.oxml.ns.qn('w:fldCharType'), 'begin')
    instrText = docx.oxml.shared.OxmlElement('w:instrText')
    instrText.set(docx.oxml.ns.qn('xml:space'), 'preserve')
    instrText.text = "PAGE"
    fldChar2 = docx.oxml.shared.OxmlElement('w:fldChar')
    fldChar2.set(docx.oxml.ns.qn('w:fldCharType'), 'separate')
    fldChar3 = docx.oxml.shared.OxmlElement('w:fldChar')
    fldChar3.set(docx.oxml.ns.qn('w:fldCharType'), 'end')
    r = run._r
    r.append(fldChar1)
    r.append(instrText)
    r.append(fldChar2)
    r.append(fldChar3)

def insert_math_via_pandoc(paragraph, formula, is_block=False):
    if not shutil.which("pandoc"):
        return False
        
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_md = os.path.join(tmpdir, "temp_math.md")
            temp_docx = os.path.join(tmpdir, "temp_math.docx")
            
            # Format markdown math wrapper
            wrapper = f"$${formula}$$" if is_block else f"${formula}$"
            with open(temp_md, "w", encoding="utf-8") as f:
                f.write(wrapper)
                
            # Run pandoc to convert math to oMath
            res = subprocess.run(["pandoc", temp_md, "-o", temp_docx], shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if res.returncode == 0 and os.path.exists(temp_docx):
                temp_doc = Document(temp_docx)
                if temp_doc.paragraphs:
                    temp_p_el = temp_doc.paragraphs[0]._p
                    if is_block:
                        math_elements = temp_p_el.xpath(".//m:oMathPara | .//m:oMath")
                        if math_elements:
                            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                            paragraph._p.append(math_elements[0])
                            return True
                    else:
                        math_elements = temp_p_el.xpath(".//m:oMath")
                        if math_elements:
                            paragraph._p.append(math_elements[0])
                            return True
    except Exception as e:
        print(f"Warning: Pandoc math conversion failed: {e}. Falling back to default parser.")
    return False

def add_math_runs(p, math_text, is_bold=False, size_pt=11):
    # Try using pandoc first for professional math typesetting
    if insert_math_via_pandoc(p, math_text, is_block=False):
        return
        
    # Clean up LaTeX macros fallback
    math_text = re.sub(r'\\pmod\s*\{([^}]+)\}', r'(mod \1)', math_text)
    math_text = math_text.replace(r"\operatorname{lcm}", "lcm")
    math_text = math_text.replace(r"\gcd", "gcd")
    math_text = math_text.replace(r"\min", "min")
    math_text = math_text.replace(r"\max", "max")
    math_text = math_text.replace(r"\dots", " … ")
    math_text = math_text.replace(r"\quad", "   ")
    math_text = math_text.replace(r"\cdot", "·")
    math_text = math_text.replace(r"\rightarrow", "→")
    math_text = math_text.replace(r"\times", " × ")
    math_text = math_text.replace(r"\le", " ≤ ")
    math_text = math_text.replace(r"\ge", " ≥ ")
    math_text = math_text.replace(r"\frac", "")
    
    # Process fraction syntax {A}{B} -> A / B
    math_text = re.sub(r'\{([^}]+)\}\{([^}]+)\}', r'\1 / \2', math_text)
    
    i = 0
    while i < len(math_text):
        char = math_text[i]
        if char == '_':
            i += 1
            if i < len(math_text):
                if math_text[i] == '{':
                    start = i + 1
                    brace_count = 1
                    i += 1
                    while i < len(math_text) and brace_count > 0:
                        if math_text[i] == '{':
                            brace_count += 1
                        elif math_text[i] == '}':
                            brace_count -= 1
                        i += 1
                    content = math_text[start:i-1]
                    content_clean = content.replace("_", "").replace("^", "").replace("{", "").replace("}", "")
                    run = p.add_run(content_clean)
                    run.font.subscript = True
                    run.font.italic = True
                    run.font.size = Pt(size_pt)
                    if is_bold:
                        run.bold = True
                else:
                    run = p.add_run(math_text[i])
                    run.font.subscript = True
                    run.font.italic = True
                    run.font.size = Pt(size_pt)
                    if is_bold:
                        run.bold = True
                    i += 1
        elif char == '^':
            i += 1
            if i < len(math_text):
                if math_text[i] == '{':
                    start = i + 1
                    brace_count = 1
                    i += 1
                    while i < len(math_text) and brace_count > 0:
                        if math_text[i] == '{':
                            brace_count += 1
                        elif math_text[i] == '}':
                            brace_count -= 1
                        i += 1
                    content = math_text[start:i-1]
                    content_clean = content.replace("_", "").replace("^", "").replace("{", "").replace("}", "")
                    run = p.add_run(content_clean)
                    run.font.superscript = True
                    run.font.italic = True
                    run.font.size = Pt(size_pt)
                    if is_bold:
                        run.bold = True
                else:
                    run = p.add_run(math_text[i])
                    run.font.superscript = True
                    run.font.italic = True
                    run.font.size = Pt(size_pt)
                    if is_bold:
                        run.bold = True
                    i += 1
        elif char in ['{', '}']:
            i += 1
        else:
            run = p.add_run(char)
            run.font.italic = char.isalpha()
            run.font.size = Pt(size_pt)
            if is_bold:
                run.bold = True
            i += 1

def add_italic_runs(p, text, is_bold=False, size_pt=11):
    star_parts = text.split("*")
    for s_idx, s_part in enumerate(star_parts):
        is_italic_star = (s_idx % 2 == 1)
        underscore_parts = s_part.split("_")
        for u_idx, u_part in enumerate(underscore_parts):
            is_italic_under = (u_idx % 2 == 1)
            is_italic = is_italic_star or is_italic_under
            if u_part:
                run = p.add_run(u_part)
                run.font.name = 'Calibri'
                run.font.size = Pt(size_pt)
                if is_bold:
                    run.bold = True
                if is_italic:
                    run.italic = True

def add_bold_and_math(p, text, is_bold=False, size_pt=11):
    parts = text.split("$")
    for idx, part in enumerate(parts):
        is_math = (idx % 2 == 1)
        if is_math:
            add_math_runs(p, part, is_bold=is_bold, size_pt=size_pt)
        else:
            add_italic_runs(p, part, is_bold=is_bold, size_pt=size_pt)

def add_inline_formatting(p, text, size_pt=11):
    parts = text.split("`")
    for idx, part in enumerate(parts):
        is_code = (idx % 2 == 1)
        if is_code:
            run = p.add_run(part)
            run.font.name = 'Consolas'
            run.font.size = Pt(size_pt - 1.5)
        else:
            bold_parts = part.split("**")
            for b_idx, b_part in enumerate(bold_parts):
                is_bold = (b_idx % 2 == 1)
                add_bold_and_math(p, b_part, is_bold=is_bold, size_pt=size_pt)

def render_table(doc, table_data, alignments):
    if not table_data:
        return
    
    headers = table_data[0]
    rows = table_data[1:]
    
    t = doc.add_table(rows=len(table_data), cols=len(headers))
    t.style = 'Light Shading Accent 1'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = True
    
    hdr_cells = t.rows[0].cells
    for idx, heading in enumerate(headers):
        hdr_cells[idx].text = ""
        p = hdr_cells[idx].paragraphs[0]
        set_cell_margins(hdr_cells[idx], top=80, bottom=80, left=120, right=120)
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(4)
        if idx < len(alignments):
            if alignments[idx] == 'center':
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif alignments[idx] == 'right':
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        add_inline_formatting(p, heading)
        for run in p.runs:
            run.bold = True
            
    for r_idx, row_data in enumerate(rows):
        row_cells = t.rows[r_idx + 1].cells
        for c_idx, cell_value in enumerate(row_data):
            if c_idx < len(row_cells):
                row_cells[c_idx].text = ""
                p = row_cells[c_idx].paragraphs[0]
                set_cell_margins(row_cells[c_idx], top=80, bottom=80, left=120, right=120)
                p.paragraph_format.space_before = Pt(4)
                p.paragraph_format.space_after = Pt(4)
                if c_idx < len(alignments):
                    if alignments[c_idx] == 'center':
                        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    elif alignments[c_idx] == 'right':
                        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                add_inline_formatting(p, cell_value)

def build_cover_page_old(doc, metadata, logo_path):
    pass

def build_cover_page(doc, metadata, logo_path):
    title = metadata.get('TITLE', '')
    course_code = metadata.get('COURSE_CODE', '')
    course_name = metadata.get('COURSE_NAME', metadata.get('COURSE', 'Climate Change and Sustainable Development'))
    document_type = metadata.get('DOCUMENT_TYPE', metadata.get('ASSIGNMENT_TYPE', 'Term Paper'))
    student_name = metadata.get('STUDENT_NAME', '')
    student_id = metadata.get('STUDENT_ID', '')
    instructor = metadata.get('INSTRUCTOR_NAME', metadata.get('INSTRUCTOR', ''))
    date = metadata.get('SUBMISSION_DATE', metadata.get('DATE', ''))
    
    logo_placeholder = metadata.get('LOGO_PLACEHOLDER', 'LOGO PLACEHOLDER')
    title_label = metadata.get('TITLE_LABEL', 'Proposed Individual Paper Title for Future Publication:')
    submitted_by_label = metadata.get('SUBMITTED_BY_LABEL', 'Submitted by')
    submitted_to_label = metadata.get('SUBMITTED_TO_LABEL', 'Submitted To:')
    date_label = metadata.get('DATE_LABEL', 'Date of Submission')

    p_logo = doc.add_paragraph()
    p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_logo.paragraph_format.space_before = Pt(0)
    p_logo.paragraph_format.space_after = Pt(12)

    # Import replace_docx_logo dynamically to place/replace the cover page logo
    try:
        from table_copy import replace_docx_logo
        logo_inserted = False
        if logo_path and os.path.exists(logo_path):
            p_idx = len(doc.paragraphs) - 1
            replace_docx_logo(doc, logo_path, logo_width=1.8, table_idx=None, paragraph_idx=p_idx)
            logo_inserted = True
    except Exception as e:
        print(f"Warning: Failed to import table_copy or render logo via replace_docx_logo: {e}")
        logo_inserted = False
        
    if not logo_inserted:
        if logo_path and os.path.exists(logo_path):
            p_logo.add_run().add_picture(logo_path, width=Inches(1.8))
        else:
            p_logo.add_run(f"[{logo_placeholder}]")

    p_line1 = doc.add_paragraph()
    p_line1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_line1.paragraph_format.space_after = Pt(12)
    run_line1 = p_line1.add_run("__________________________________________________________________")
    run_line1.bold = True
    
    p_course = doc.add_paragraph()
    p_course.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_course.paragraph_format.space_after = Pt(6)
    run_course = p_course.add_run(course_name)
    run_course.bold = True
    run_course.font.size = Pt(16)
    
    p_cc = doc.add_paragraph()
    p_cc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cc.paragraph_format.space_after = Pt(12)
    run_cc = p_cc.add_run(f"Course Code: {course_code}" if course_code else "")
    run_cc.bold = True
    run_cc.font.size = Pt(13)
    
    p_asg = doc.add_paragraph()
    p_asg.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_asg.paragraph_format.space_after = Pt(24)
    run_asg = p_asg.add_run(document_type)
    run_asg.bold = True
    run_asg.font.size = Pt(14)
    
    p_sub_by = doc.add_paragraph()
    p_sub_by.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub_by.paragraph_format.space_after = Pt(6)
    run_sub_by = p_sub_by.add_run(submitted_by_label)
    run_sub_by.bold = True
    run_sub_by.font.size = Pt(12)
    
    p_name = doc.add_paragraph()
    p_name.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_name.paragraph_format.space_after = Pt(4)
    run_name = p_name.add_run(f"Name: {student_name}" if student_name else "")
    run_name.bold = True
    run_name.font.size = Pt(12)
    
    p_id = doc.add_paragraph()
    p_id.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_id.paragraph_format.space_after = Pt(24)
    run_id = p_id.add_run(f"ID: {student_id}" if student_id else "")
    run_id.bold = True
    run_id.font.size = Pt(12)
    
    p_sub_to = doc.add_paragraph()
    p_sub_to.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub_to.paragraph_format.space_after = Pt(6)
    run_sub_to = p_sub_to.add_run(submitted_to_label)
    run_sub_to.bold = True
    run_sub_to.font.size = Pt(12)
    
    p_inst = doc.add_paragraph()
    p_inst.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_inst.paragraph_format.space_after = Pt(36)
    run_inst = p_inst.add_run(instructor)
    run_inst.bold = True
    run_inst.font.size = Pt(12)
    
    p_title_lbl = doc.add_paragraph()
    p_title_lbl.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title_lbl.paragraph_format.space_after = Pt(6)
    run_title_lbl = p_title_lbl.add_run(title_label)
    run_title_lbl.bold = True
    run_title_lbl.font.size = Pt(11)
    
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_after = Pt(18)
    run_title = p_title.add_run(f'“{title}”' if title else "")
    run_title.bold = True
    run_title.font.size = Pt(12)
    
    p_line2 = doc.add_paragraph()
    p_line2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_line2.paragraph_format.space_after = Pt(12)
    run_line2 = p_line2.add_run("__________________________________________________________________")
    run_line2.bold = True
    
    p_date = doc.add_paragraph()
    p_date.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_date.paragraph_format.space_before = Pt(12)
    run_date = p_date.add_run(f"{date_label}: {date}" if date else "")
    run_date.bold = True
    run_date.font.size = Pt(11)
    title = metadata.get('TITLE', '')
    course_code = metadata.get('COURSE_CODE', '')
    course_name = metadata.get('COURSE_NAME', metadata.get('COURSE', 'Climate Change and Sustainable Development'))
    document_type = metadata.get('DOCUMENT_TYPE', metadata.get('ASSIGNMENT_TYPE', 'Term Paper'))
    student_name = metadata.get('STUDENT_NAME', '')
    student_id = metadata.get('STUDENT_ID', '')
    instructor = metadata.get('INSTRUCTOR_NAME', metadata.get('INSTRUCTOR', ''))
    date = metadata.get('SUBMISSION_DATE', metadata.get('DATE', ''))
    
    logo_placeholder = metadata.get('LOGO_PLACEHOLDER', 'LOGO PLACEHOLDER')
    title_label = metadata.get('TITLE_LABEL', 'Proposed Individual Paper Title for Future Publication:')
    submitted_by_label = metadata.get('SUBMITTED_BY_LABEL', 'Submitted by')
    submitted_to_label = metadata.get('SUBMITTED_TO_LABEL', 'Submitted To:')
    date_label = metadata.get('DATE_LABEL', 'Date of Submission')

    p_logo = doc.add_paragraph()
    p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_logo.paragraph_format.space_before = Pt(0)
    p_logo.paragraph_format.space_after = Pt(12)

    # Import replace_docx_logo dynamically to place/replace the cover page logo
    try:
        from table_copy import replace_docx_logo
        logo_inserted = False
        if logo_path and os.path.exists(logo_path):
            p_idx = len(doc.paragraphs) - 1
            replace_docx_logo(doc, logo_path, logo_width=1.8, table_idx=None, paragraph_idx=p_idx)
            logo_inserted = True
    except Exception as e:
        print(f"Warning: Failed to import table_copy or render logo via replace_docx_logo: {e}")
        logo_inserted = False
        
    if not logo_inserted:
        if logo_path and os.path.exists(logo_path):
            p_logo.add_run().add_picture(logo_path, width=Inches(1.8))
        else:
            p_logo.add_run(f"[{logo_placeholder}]")

    p_line1 = doc.add_paragraph()
    p_line1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_line1.paragraph_format.space_after = Pt(12)
    run_line1 = p_line1.add_run("__________________________________________________________________")
    run_line1.bold = True
    
    p_course = doc.add_paragraph()
    p_course.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_course.paragraph_format.space_after = Pt(6)
    run_course = p_course.add_run(course_name)
    run_course.bold = True
    run_course.font.size = Pt(16)
    
    p_cc = doc.add_paragraph()
    p_cc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cc.paragraph_format.space_after = Pt(12)
    run_cc = p_cc.add_run(f"Course Code: {course_code}" if course_code else "")
    run_cc.bold = True
    run_cc.font.size = Pt(13)
    
    p_asg = doc.add_paragraph()
    p_asg.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_asg.paragraph_format.space_after = Pt(24)
    run_asg = p_asg.add_run(document_type)
    run_asg.bold = True
    run_asg.font.size = Pt(14)
    
    p_sub_by = doc.add_paragraph()
    p_sub_by.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub_by.paragraph_format.space_after = Pt(6)
    run_sub_by = p_sub_by.add_run(submitted_by_label)
    run_sub_by.bold = True
    run_sub_by.font.size = Pt(12)
    
    p_name = doc.add_paragraph()
    p_name.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_name.paragraph_format.space_after = Pt(4)
    run_name = p_name.add_run(f"Name: {student_name}" if student_name else "")
    run_name.bold = True
    run_name.font.size = Pt(12)
    
    p_id = doc.add_paragraph()
    p_id.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_id.paragraph_format.space_after = Pt(24)
    run_id = p_id.add_run(f"ID: {student_id}" if student_id else "")
    run_id.bold = True
    run_id.font.size = Pt(12)
    
    p_sub_to = doc.add_paragraph()
    p_sub_to.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub_to.paragraph_format.space_after = Pt(6)
    run_sub_to = p_sub_to.add_run(submitted_to_label)
    run_sub_to.bold = True
    run_sub_to.font.size = Pt(12)
    
    p_inst = doc.add_paragraph()
    p_inst.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_inst.paragraph_format.space_after = Pt(36)
    run_inst = p_inst.add_run(instructor)
    run_inst.bold = True
    run_inst.font.size = Pt(12)
    
    p_title_lbl = doc.add_paragraph()
    p_title_lbl.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title_lbl.paragraph_format.space_after = Pt(6)
    run_title_lbl = p_title_lbl.add_run(title_label)
    run_title_lbl.bold = True
    run_title_lbl.font.size = Pt(11)
    
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_after = Pt(18)
    run_title = p_title.add_run(f'“{title}”' if title else "")
    run_title.bold = True
    run_title.font.size = Pt(12)
    
    p_line2 = doc.add_paragraph()
    p_line2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_line2.paragraph_format.space_after = Pt(12)
    run_line2 = p_line2.add_run("__________________________________________________________________")
    run_line2.bold = True
    
    p_date = doc.add_paragraph()
    p_date.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_date.paragraph_format.space_before = Pt(12)
    run_date = p_date.add_run(f"{date_label}: {date}" if date else "")
    run_date.bold = True
    run_date.font.size = Pt(11)

def build_toc(doc, toc_items=None):
    p_title = doc.add_paragraph()
    p_title.paragraph_format.space_before = Pt(12)
    p_title.paragraph_format.space_after = Pt(12)
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p_title.add_run("TABLE OF CONTENTS")
    run.bold = True
    run.font.size = Pt(16)
    
    if toc_items is None:
        toc_items = [
            ("Acknowledgements", "ii"),
            ("Preface", "iii"),
            ("List of Tables", "iv"),
            ("List of Abbreviations", "v"),
            ("Abstract", "vi"),
            ("Chapter 1: Introduction", "1"),
            ("Chapter 2: Present Scenario and Future Consequences", "2"),
            ("    2.1 Land Resources", "2"),
            ("    2.2 Water Resources", "3"),
            ("    2.3 Air Resources", "5"),
            ("Chapter 3: Comparative Analysis", "6"),
            ("    3.1 Methodology", "6"),
            ("    3.2 Comparative Analysis", "7"),
            ("Chapter 4: Recommendations", "9"),
            ("Chapter 5: Conclusion", "11"),
            ("References", "12")
        ]
    
    table = doc.add_table(rows=len(toc_items), cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    
    table.columns[0].width = Inches(5.0)
    table.columns[1].width = Inches(1.0)
    
    for idx, (title, page) in enumerate(toc_items):
        row = table.rows[idx]
        cell_l = row.cells[0]
        cell_l.text = ""
        p_l = cell_l.paragraphs[0]
        p_l.paragraph_format.space_after = Pt(4)
        run_l = p_l.add_run(title)
        run_l.font.name = 'Calibri'
        if title.strip().startswith("Chapter") or title in ["Acknowledgements", "Preface", "List of Tables", "List of Abbreviations", "Abstract", "References"]:
            run_l.bold = True
            
        cell_r = row.cells[1]
        cell_r.text = ""
        p_r = cell_r.paragraphs[0]
        p_r.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p_r.paragraph_format.space_after = Pt(4)
        run_r = p_r.add_run(page)
        run_r.font.name = 'Calibri'
        if title.strip().startswith("Chapter") or title in ["Acknowledgements", "Preface", "List of Tables", "List of Abbreviations", "Abstract", "References"]:
            run_r.bold = True

def read_cover_metadata(lines):
    """`KEY: value` lines under "# Cover Page Info" (up to PAGE_BREAK) as a dict; {} if there is no such block."""
    metadata = {}
    for i, line in enumerate(lines):
        if line.strip() == "# Cover Page Info":
            for meta_line in lines[i + 1:]:
                stripped = meta_line.strip()
                if stripped == "PAGE_BREAK":
                    break
                if ":" in stripped:
                    k, v = stripped.split(":", 1)
                    metadata[k.strip()] = v.strip()
            break
    return metadata


def convert_md_to_docx_custom(md_path, docx_path, doc=None, cover_overrides=None):
    """cover_overrides: e.g. {"COURSE_CODE": "CSE 906", "STUDENT_NAME": "...", "STUDENT_ID": "..."}; a value
    that is set replaces the same key in the file's "# Cover Page Info" block (or adds it)."""
    print(f"Converting {md_path} -> {docx_path}")
    if doc is None:
        doc = Document()
        for section in doc.sections:
            section.top_margin = Inches(1)
            section.bottom_margin = Inches(1)
            section.left_margin = Inches(1)
            section.right_margin = Inches(1)
            section.different_first_page_header_footer = True
            
            footer = section.footer
            footer_p = footer.paragraphs[0]
            footer_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            footer_run = footer_p.add_run("Page ")
            footer_run.font.name = 'Calibri'
            footer_run.font.size = Pt(10)
            add_page_number(footer_p.add_run())

    style = doc.styles['Normal']
    font = style.font
    font.name = 'Calibri'
    font.size = Pt(11)

    with open(md_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    in_code_block = False
    code_text = []
    cover_overrides_applied = False

    md_dir = os.path.dirname(os.path.abspath(md_path))
    metadata = read_cover_metadata(lines)  # read before the main loop: LOGO_PATH is needed for the logo lookup
    logo_candidates = []
    if 'LOGO_PATH' in metadata:
        logo_candidates.append(metadata['LOGO_PATH'])
    logo_candidates.extend([
        os.path.join(md_dir, "logo.png"),
        os.path.join(md_dir, "logo_color.png"),
        "logo.png",
        os.path.join(md_dir, "IUB Logo_2024_Color.png"),
        r"d:\courses\others\ccd502\IUB Logo_2024_Color.png",
        r"d:\courses\utilities\table_copy\IUB Logo_2024_Color.png",
        "IUB Logo_2024_Color.png"
    ])
    logo_path = None
    for cand in logo_candidates:
        if os.path.exists(cand):
            logo_path = cand
            break


    line_idx = 0
    while line_idx < len(lines):
        line = lines[line_idx]
        stripped = line.strip()
        
        if stripped == "PAGE_BREAK":
            doc.add_page_break()
            line_idx += 1
            continue

        if stripped == "# Cover Page Info":
            metadata = {}
            line_idx += 1
            while line_idx < len(lines) and lines[line_idx].strip() != "PAGE_BREAK":
                meta_line = lines[line_idx].strip()
                if ":" in meta_line:
                    k, v = meta_line.split(":", 1)
                    metadata[k.strip()] = v.strip()
                line_idx += 1
            if cover_overrides:
                metadata.update({k: v for k, v in cover_overrides.items() if v})
                cover_overrides_applied = True
            build_cover_page(doc, metadata, logo_path)
            continue

        if stripped == "# TABLE OF CONTENTS":
            toc_items = []
            temp_idx = line_idx + 1
            while temp_idx < len(lines) and not lines[temp_idx].strip().startswith("#"):
                toc_line = lines[temp_idx].strip()
                if toc_line and ":" in toc_line:
                    title_part, page_part = toc_line.split(":", 1)
                    toc_items.append((title_part.strip(), page_part.strip()))
                temp_idx += 1
            
            if toc_items:
                build_toc(doc, toc_items)
                line_idx = temp_idx
            else:
                build_toc(doc)
                line_idx += 1
            continue

        if stripped.startswith("```"):
            if in_code_block:
                in_code_block = False
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Inches(0.5)
                p.paragraph_format.space_before = Pt(6)
                p.paragraph_format.space_after = Pt(6)
                run = p.add_run("".join(code_text))
                run.font.name = 'Consolas'
                run.font.size = Pt(9.5)
                code_text = []
            else:
                in_code_block = True
            line_idx += 1
            continue

        if in_code_block:
            code_text.append(line)
            line_idx += 1
            continue

        if stripped.startswith("|"):
            table_lines = []
            while line_idx < len(lines) and lines[line_idx].strip().startswith("|"):
                table_lines.append(lines[line_idx].strip())
                line_idx += 1
            
            table_data = []
            alignments = []
            for tl in table_lines:
                parts = [p.strip() for p in tl.split("|")][1:-1]
                is_sep = all(all(c in ':- ' for c in part) for part in parts) if parts else False
                if is_sep:
                    for part in parts:
                        if part.startswith(":") and part.endswith(":"):
                            alignments.append("center")
                        elif part.endswith(":"):
                            alignments.append("right")
                        else:
                            alignments.append("left")
                else:
                    table_data.append(parts)
            
            if not alignments and table_data:
                alignments = ["left"] * len(table_data[0])
                
            render_table(doc, table_data, alignments)
            continue

        if stripped.startswith("---") or (stripped.startswith("-") and stripped.replace("-", "").strip() == ""):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(6)
            pPr = p._p.get_or_add_pPr()
            pBdr = docx.oxml.shared.OxmlElement('w:pBdr')
            bottom = docx.oxml.shared.OxmlElement('w:bottom')
            bottom.set(docx.oxml.ns.qn('w:val'), 'single')
            bottom.set(docx.oxml.ns.qn('w:sz'), '6')
            bottom.set(docx.oxml.ns.qn('w:space'), '1')
            bottom.set(docx.oxml.ns.qn('w:color'), 'auto')
            pBdr.append(bottom)
            pPr.append(pBdr)
            line_idx += 1
            continue

        if stripped.startswith("$$") and stripped.endswith("$$"):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after = Pt(8)
            math_content = stripped[2:-2].strip()
            if not insert_math_via_pandoc(p, math_content, is_block=True):
                add_math_runs(p, math_content, size_pt=12)
            line_idx += 1
            continue

        if stripped.startswith("# "):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(14)
            p.paragraph_format.space_after = Pt(6)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if "CHAPTER" in stripped or stripped in ["# ACKNOWLEDGEMENTS", "# PREFACE", "# LIST OF TABLES", "# LIST OF ABBREVIATIONS", "# ABSTRACT", "# REFERENCES"] else WD_ALIGN_PARAGRAPH.LEFT
            add_inline_formatting(p, stripped[2:], size_pt=16)
            for run in p.runs:
                run.bold = True
            line_idx += 1
            continue
        elif stripped.startswith("## "):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(12)
            p.paragraph_format.space_after = Pt(4)
            add_inline_formatting(p, stripped[3:], size_pt=14)
            for run in p.runs:
                run.bold = True
            line_idx += 1
            continue
        elif stripped.startswith("### "):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after = Pt(2)
            add_inline_formatting(p, stripped[4:], size_pt=12)
            for run in p.runs:
                run.bold = True
                run.italic = True
            line_idx += 1
            continue
        elif stripped.startswith("#### "):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(2)
            add_inline_formatting(p, stripped[5:], size_pt=11)
            for run in p.runs:
                run.bold = True
            line_idx += 1
            continue

        if stripped.startswith("* ") or stripped.startswith("- "):
            p = doc.add_paragraph(style='List Bullet')
            p.paragraph_format.space_after = Pt(3)
            add_inline_formatting(p, stripped[2:])
            line_idx += 1
            continue

        if not stripped:
            line_idx += 1
            continue

        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.line_spacing = 1.15
        add_inline_formatting(p, line.rstrip('\n'))
        line_idx += 1
            
    if cover_overrides and any(cover_overrides.values()) and not cover_overrides_applied:
        print("Note: --course/--student/--id only change a cover page, and this file has no '# Cover Page Info' block.")
    doc.save(docx_path)
    print(f"Successfully saved to {docx_path}")

def convert_md_to_docx(md_path, docx_path, doc=None, cover_overrides=None):
    try:
        with open(md_path, 'r', encoding='utf-8') as f:
            text = f.read()
    except Exception as e:
        print(f"Error reading file: {e}")
        sys.exit(1)
        
    if "# Cover Page Info" in text or "PAGE_BREAK" in text:
        convert_md_to_docx_custom(md_path, docx_path, doc=doc, cover_overrides=cover_overrides)
    else:
        if cover_overrides and any(cover_overrides.values()):
            print("Note: --course/--student/--id only change a cover page, and this file has no '# Cover Page Info' block.")
        convert_md_to_docx_pandoc(md_path, docx_path)

if __name__ == "__main__":
    if len(sys.argv) > 2:
        convert_md_to_docx(sys.argv[1], sys.argv[2])
    else:
        print("Usage: python md_to_docx.py <input.md> <output.docx>")
