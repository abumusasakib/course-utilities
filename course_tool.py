import argparse
import sys
import os
import re
import base64
import time
import urllib.request
import tempfile
import pathlib
from collections import defaultdict, deque

# Ensure stdout uses UTF-8
sys.stdout.reconfigure(encoding='utf-8')

# Import helpers from other modular files
from md_to_docx import convert_md_to_docx
from read_docx import extract_docx_text
from read_slides import extract_pptx_text
from table_copy import copy_header_table, inspect_docx_elements, inspect_docx_drawings, replace_docx_logo
from check_pdf_pages import convert_pdf_to_images
from notebook_utils.notebook_utils import generate_notebook, run_notebook, export_notebook_to_template
from slide_maker.scripts.make_ppt import load_config_and_generate as make_presentation_from_config
from patch_course_tools import patch_course_tool, recovery_utils
from notes_sync import memos_client, inkstone_client, sync_pipeline, thread_search
import slide_miner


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

class PptxReader:
    @staticmethod
    def extract_text(pptx_path, search_query=None, pages=None):
        return extract_pptx_text(pptx_path, search_query=search_query, pages=pages)

class PdfReaderHelper:
    @staticmethod
    def extract_text(pdf_path, search_query=None, pages=None, output_file=None, list_pages=False):
        try:
            import pypdf
        except ImportError:
            return "Error: pypdf is not installed. Run `pip install pypdf` first."
            
        try:
            reader = pypdf.PdfReader(pdf_path)
            total_pages = len(reader.pages)
            target_pages = parse_pages_arg(pages) if pages else range(1, total_pages + 1)
            
            queries = [q.strip().lower() for q in search_query.split(',')] if search_query else []
            
            matching_page_nums = []
            output_blocks = []
            
            for p_num in target_pages:
                if 1 <= p_num <= total_pages:
                    text = reader.pages[p_num - 1].extract_text()
                    text_lower = text.lower()
                    
                    if queries:
                        if not any(q in text_lower for q in queries):
                            continue
                            
                    matching_page_nums.append(p_num)
                    output_blocks.append(f"================ PAGE {p_num} ================\n{text}")
            
            if list_pages:
                res = f"Total Pages in PDF: {total_pages}\nMatching Pages ({len(matching_page_nums)}): {', '.join(map(str, matching_page_nums))}"
            else:
                res = "\n\n".join(output_blocks) if output_blocks else "No matching pages found."
                
            if output_file:
                os.makedirs(os.path.dirname(os.path.abspath(output_file)), exist_ok=True)
                with open(output_file, 'w', encoding='utf-8') as f:
                    f.write(res)
                return f"Result successfully saved to {output_file} ({len(matching_page_nums)} pages included)."
                
            return res
        except Exception as e:
            return f"Error reading PDF: {e}"

class DocxReaderHelper:
    @staticmethod
    def extract_text(docx_path, search_query=None):
        return extract_docx_text(docx_path, search_query=search_query)

import subprocess

def render_mermaid_to_png(mermaid_code, output_png_path, max_attempts=4):
    # mermaid.ink is a free, shared public API. Rendering a doc with many
    # diagrams fires requests at it in quick succession, which occasionally
    # gets a transient failure back (e.g. 503 Service Unavailable) even
    # though the same request succeeds a moment later. Retry with backoff
    # instead of giving up after one try, so one flaky request doesn't leave
    # a diagram silently un-rendered (its raw ```mermaid source text prints
    # in the PDF instead, with no error surfaced anywhere in the final file).
    code_bytes = mermaid_code.strip().encode('utf-8')
    base64_string = base64.urlsafe_b64encode(code_bytes).decode('utf-8').rstrip('=')
    # Render at high resolution: scale=3 with width=1200 for crisp, vector-grade print quality
    url = f"https://mermaid.ink/img/{base64_string}?bgColor=!white&width=1200&scale=3"
    req = urllib.request.Request(
        url,
        headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
    )

    last_error = None
    for attempt in range(1, max_attempts + 1):
        try:
            with urllib.request.urlopen(req, timeout=20) as response:
                with open(output_png_path, 'wb') as f:
                    f.write(response.read())
            return True
        except Exception as e:
            last_error = e
            if attempt < max_attempts:
                wait_s = 2 * attempt
                print(f"Warning: Mermaid render attempt {attempt}/{max_attempts} failed ({e}); retrying in {wait_s}s...")
                time.sleep(wait_s)

    print(f"Warning: Failed to render Mermaid diagram via mermaid.ink after {max_attempts} attempts: {last_error}")
    return False

def sanitize_mermaid_code(code):
    lines = []
    for line in code.splitlines():
        # Switch graph to flowchart so that KaTeX math syntax is recognized by Mermaid engine
        line = re.sub(r'^\s*graph\s+(TD|LR|TB|BT|RL)', r'flowchart \1', line)
        line_clean = re.sub(r'style\s+[A-Za-z0-9_,-]+\s+fill:[^,\n]+,stroke:[^,\n]+,stroke-width:[^,\n]+;', '', line)
        line_clean = re.sub(r'style\s+[A-Za-z0-9_,-]+\s+[^;\n]+;', '', line_clean)
        line_clean = re.sub(r'classDef\s+[^;\n]+;', '', line_clean)
        line_clean = re.sub(r'class\s+[^;\n]+;', '', line_clean)
        if line_clean.strip():
            lines.append(line_clean)
    return '\n'.join(lines)

def render_simple_flowchart_fallback(mermaid_code, output_png_path):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return False

    nodes = {}
    edges = []
    node_order = []

    for raw_line in mermaid_code.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("flowchart") or line.startswith("graph"):
            continue
        edge_match = re.search(r'([A-Za-z0-9_]+)\s*(?:\[(.*?)\])?\s*-->\s*(?:\|([^|]+)\|)?\s*([A-Za-z0-9_]+)\s*(?:\[(.*?)\])?', line)
        if edge_match:
            src, src_lbl, edge_lbl, dst, dst_lbl = edge_match.groups()
            for nid, lbl in [(src, src_lbl), (dst, dst_lbl)]:
                if nid not in nodes:
                    node_order.append(nid)
                    nodes[nid] = (lbl or nid).strip('"\'')
                elif lbl:
                    nodes[nid] = lbl.strip('"\'')
            edges.append((src, dst, (edge_lbl or '').strip()))
            continue

        node_match = re.search(r'([A-Za-z0-9_]+)\[(.*?)\]', line)
        if node_match:
            nid, lbl = node_match.groups()
            if nid not in nodes:
                node_order.append(nid)
            nodes[nid] = lbl.strip('"\'')

    if not nodes:
        return False

    incoming = defaultdict(int)
    outgoing = defaultdict(list)
    for src, dst, lbl in edges:
        incoming[dst] += 1
        outgoing[src].append((dst, lbl))

    roots = [nid for nid in node_order if incoming[nid] == 0]
    if not roots:
        roots = [node_order[0]]

    level = {nid: 0 for nid in node_order}
    q = deque(roots)
    seen = set(roots)
    while q:
        cur = q.popleft()
        for dst, _ in outgoing.get(cur, []):
            level[dst] = max(level.get(dst, 0), level[cur] + 1)
            if dst not in seen:
                seen.add(dst)
                q.append(dst)

    levels = defaultdict(list)
    for nid in node_order:
        levels[level.get(nid, 0)].append(nid)

    box_w, box_h = 220, 64
    x_gap, y_gap = 120, 70
    left_pad, top_pad = 60, 40
    max_width = max(len(v) for v in levels.values()) if levels else 1
    width = max(900, left_pad * 2 + max_width * box_w + (max_width - 1) * x_gap)
    height = top_pad * 2 + (max(levels.keys()) + 1) * box_h + max(levels.keys()) * y_gap + 120

    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("C:\\Windows\\Fonts\\arial.ttf", 20)
        small_font = ImageFont.truetype("C:\\Windows\\Fonts\\arial.ttf", 16)
    except Exception:
        font = ImageFont.load_default()
        small_font = ImageFont.load_default()

    positions = {}
    for lv in sorted(levels.keys()):
        row = levels[lv]
        total_row_w = len(row) * box_w + max(0, len(row) - 1) * x_gap
        start_x = (width - total_row_w) // 2
        y = top_pad + lv * (box_h + y_gap)
        for idx, nid in enumerate(row):
            x = start_x + idx * (box_w + x_gap)
            positions[nid] = (x, y)

    def draw_box(nid, label):
        x, y = positions[nid]
        draw.rounded_rectangle((x, y, x + box_w, y + box_h), radius=12, outline="#2b6cb0", width=3, fill="#edf4ff")
        wrapped = label.replace("?", "?\n").replace("]", "]\n")
        text_bbox = draw.multiline_textbbox((0, 0), wrapped, font=font, spacing=4, align="center")
        tw = text_bbox[2] - text_bbox[0]
        th = text_bbox[3] - text_bbox[1]
        tx = x + (box_w - tw) / 2
        ty = y + (box_h - th) / 2 - 2
        draw.multiline_text((tx, ty), wrapped, fill="#1a202c", font=font, spacing=4, align="center")

    def draw_arrow(src, dst, label=""):
        sx, sy = positions[src]
        dx, dy = positions[dst]
        x1, y1 = sx + box_w / 2, sy + box_h
        x2, y2 = dx + box_w / 2, dy
        if abs(x2 - x1) < 20:
            draw.line((x1, y1, x2, y2), fill="#2d3748", width=3)
            arrow_x, arrow_y = x2, y2
        else:
            mid_y = (y1 + y2) / 2
            draw.line((x1, y1, x1, mid_y, x2, mid_y, x2, y2), fill="#2d3748", width=3)
            arrow_x, arrow_y = x2, y2
        draw.polygon([
            (arrow_x, arrow_y),
            (arrow_x - 7, arrow_y - 14),
            (arrow_x + 7, arrow_y - 14)
        ], fill="#2d3748")
        if label:
            lx = (x1 + x2) / 2
            ly = (y1 + y2) / 2 - 18
            draw.rounded_rectangle((lx - 22, ly - 12, lx + 22, ly + 12), radius=6, fill="white", outline="#cbd5e0")
            draw.text((lx, ly), label, fill="#2d3748", font=small_font, anchor="mm")

    for nid in node_order:
        draw_box(nid, nodes[nid])
    for src, dst, label in edges:
        if src in positions and dst in positions:
            draw_arrow(src, dst, label)

    img.save(output_png_path)
    return True

def find_preceding_heading(full_text, original_block):
    idx = full_text.find(original_block)
    if idx == -1:
        return "Process Flow Diagram"
    sub_text = full_text[:idx]
    lines = sub_text.splitlines()
    for line in reversed(lines):
        line_strip = line.strip()
        if line_strip.startswith('#'):
            heading = line_strip.lstrip('#').strip()
            heading_clean = re.sub(r'^\d+(\.\d+)*\.?\s+', '', heading)
            return heading_clean
    return "Process Flow Diagram"

def render_math_in_toc_link_labels(text):
    def replace_link(match):
        label = match.group(1)
        if "$" in label or r"\(" in label or r"\[" in label:
            label = re.sub(r'\\\((.*?)\\\)', r'$\1$', label)
            label = re.sub(r'\\\[(.*?)\\\]', r'$$\1$$', label)
            return label
        return match.group(0)

    return re.sub(r'\[([^\]]*(?:\$|\\\(|\\\[)[^\]]*)\]\((#[^)]+)\)', replace_link, text)

def preprocess_markdown_with_mermaid(input_md, working_dir):
    with open(input_md, 'r', encoding='utf-8') as f:
        text = f.read()

    text = re.sub(r'^(\s*\d+)\\?\.\s+', r'\1. ', text, flags=re.MULTILINE)
    text = render_math_in_toc_link_labels(text)

    mermaid_blocks = re.findall(r'```mermaid\s*\n(.*?)\n```', text, flags=re.DOTALL)
    for idx, block_code in enumerate(mermaid_blocks):
        png_filename = f"mermaid_diagram_{idx + 1}.png"
        png_path = os.path.join(working_dir, png_filename)
        original_block = f"```mermaid\n{block_code}\n```"
        render_code = sanitize_mermaid_code(block_code)

        diagram_title = "Process Flow Diagram"
        for line in block_code.splitlines():
            line_s = line.strip()
            if line_s.startswith("accTitle:"):
                diagram_title = line_s.replace("accTitle:", "", 1).strip()
                break
            elif line_s.startswith("title:"):
                diagram_title = line_s.replace("title:", "", 1).strip()
                break
        else:
            diagram_title = find_preceding_heading(text, original_block)

        print(f"Rendering Mermaid diagram {idx + 1} ({diagram_title}) to {png_path}...")
        if render_mermaid_to_png(render_code, png_path):
            markdown_image = f"![{diagram_title}]({os.path.abspath(png_path)})"
            text = text.replace(original_block, markdown_image)
        elif render_simple_flowchart_fallback(render_code, png_path):
            print(f"Rendered Mermaid fallback locally to {png_path}...")
            markdown_image = f"![{diagram_title}]({os.path.abspath(png_path)})"
            text = text.replace(original_block, markdown_image)

    # Pre-process: wrap Bengali text in \textbengali{...} for proper XeLaTeX polyglossia rendering
    text = re.sub(r'([\u0980-\u09FF]+(?:\s+[\u0980-\u09FF]+)*)', r'\\textbengali{\1}', text)

    temp_md = os.path.join(working_dir, "preprocessed_input.md")
    with open(temp_md, 'w', encoding='utf-8') as f:
        f.write(text)
    return temp_md

def convert_md_to_pdf(input_md, output_pdf, header_tex=None):
    if header_tex is None:
        header_tex = os.path.join(os.path.dirname(os.path.abspath(__file__)), "md_to_pdf", "header.tex")

    work_dir = os.path.dirname(os.path.abspath(output_pdf))
    os.makedirs(work_dir, exist_ok=True)
    temp_md = None

    try:
        temp_md = preprocess_markdown_with_mermaid(input_md, work_dir)
        cmd = [
            "pandoc",
            temp_md,
            "-o", output_pdf,
            "--pdf-engine=xelatex",
            "--pdf-engine-opt=-interaction=nonstopmode",
            "--pdf-engine-opt=-halt-on-error",
            "-V", "geometry:a4paper",
            "-V", "geometry:margin=2cm",
            "-V", "colorlinks",
            "--variable=breaklinks=true",
            "--listings"
        ]
        if os.path.exists(header_tex):
            cmd.extend(["-H", header_tex])

        shim_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "md_to_pdf", "texmf-shims")
        env = os.environ.copy()
        env["TEXINPUTS"] = shim_dir + os.pathsep + env.get("TEXINPUTS", "") + os.pathsep

        print(f"Running command: {' '.join(cmd)}")
        result = subprocess.run(cmd, capture_output=True, encoding="utf-8", env=env, cwd=work_dir)
        if result.returncode != 0:
            print(f"Error during PDF conversion:\n{result.stderr}")
            raise RuntimeError(result.stderr)
        else:
            print(f"Successfully saved to {output_pdf}")
    finally:
        if temp_md and os.path.exists(temp_md):
            try:
                os.unlink(temp_md)
            except Exception:
                pass

def main():
    parser = argparse.ArgumentParser(description="Consolidated Document, Presentation & Code Utilities CLI")
    subparsers = parser.add_subparsers(dest="command", help="Subcommand to run")
    
    # read-pptx
    pptx_parser = subparsers.add_parser("read-pptx", help="Read/search slide text from PPTX files")
    pptx_parser.add_argument("path", help="Path to the PPTX file")
    pptx_parser.add_argument("--search", "-s", help="Text to search inside slides")
    pptx_parser.add_argument("--pages", "-p", help="Page range filter (e.g., 1,2,5-10)")
    
    # read-pdf
    pdf_parser = subparsers.add_parser("read-pdf", help="Read/search text from PDF pages")
    pdf_parser.add_argument("path", help="Path to the PDF file")
    pdf_parser.add_argument("--search", "-s", help="Text to search inside PDF")
    pdf_parser.add_argument("--pages", "-p", help="Page filter (e.g., 1-5,10)")
    pdf_parser.add_argument("--output", "-o", help="Save extracted text to a file")
    pdf_parser.add_argument("--list-pages", action="store_true", help="List page numbers matching search criteria")
    
    # read-docx
    docx_parser = subparsers.add_parser("read-docx", help="Read document and equations from DOCX files")
    docx_parser.add_argument("path", help="Path to the DOCX file")
    docx_parser.add_argument("--search", "-s", help="Text to search inside document")
    
    # md-to-docx
    md_parser = subparsers.add_parser("md-to-docx", help="Convert Markdown file to Word DOCX (powered by MD2Word)")
    md_parser.add_argument("input", help="Path to input Markdown file")
    md_parser.add_argument("output", help="Path to output DOCX file")
    md_parser.add_argument("--course", default=None, help="Course code for the cover page (e.g. 'CSE 906'); replaces COURSE_CODE in the file's '# Cover Page Info' block")
    md_parser.add_argument("--student", default=None, help="Student name for the cover page; replaces STUDENT_NAME in the '# Cover Page Info' block")
    md_parser.add_argument("--id", default=None, help="Student ID for the cover page; replaces STUDENT_ID in the '# Cover Page Info' block")

    # table-copy
    table_parser = subparsers.add_parser("table-copy", help="Copy header tables from one docx to another, optionally replacing the logo")
    table_parser.add_argument("src", help="Path to source DOCX file")
    table_parser.add_argument("dest", help="Path to destination DOCX file")
    table_parser.add_argument("--logo", help="Path to logo image to replace in destination")
    table_parser.add_argument("--logo-width", type=float, default=0.791, help="Width in inches for the logo image (default: 0.791)")
    
    # inspect-docx
    inspect_parser = subparsers.add_parser("inspect-docx", help="Sequentially print paragraphs and tables in a DOCX file")
    inspect_parser.add_argument("doc", help="Path to DOCX file")
    
    # inspect-drawings
    drawings_parser = subparsers.add_parser("inspect-drawings", help="Inspect runs in a table cell paragraph for drawing elements")
    drawings_parser.add_argument("doc", help="Path to DOCX file")
    drawings_parser.add_argument("--table", type=int, default=0, help="Table index (default: 0)")
    drawings_parser.add_argument("--row", type=int, default=0, help="Row index (default: 0)")
    drawings_parser.add_argument("--cell", type=int, default=0, help="Cell index (default: 0)")
    drawings_parser.add_argument("--paragraph", type=int, default=0, help="Paragraph index (default: 0)")
    
    # replace-logo
    repl_logo_parser = subparsers.add_parser("replace-logo", help="Replace logo in a specific DOCX table cell paragraph")
    repl_logo_parser.add_argument("doc", help="Path to DOCX file")
    repl_logo_parser.add_argument("logo", help="Path to new logo image file")
    repl_logo_parser.add_argument("--logo-width", type=float, default=0.791, help="Width in inches for the logo image (default: 0.791)")
    repl_logo_parser.add_argument("--table", type=int, default=0, help="Table index (default: 0)")
    repl_logo_parser.add_argument("--row", type=int, default=0, help="Row index (default: 0)")
    repl_logo_parser.add_argument("--cell", type=int, default=0, help="Cell index (default: 0)")
    repl_logo_parser.add_argument("--paragraph", type=int, default=0, help="Paragraph index (default: 0)")
    
    # pdf-to-images
    pdf_to_img_parser = subparsers.add_parser("pdf-to-images", help="Render PDF pages to PNG images")
    pdf_to_img_parser.add_argument("pdf_path", help="Path to the PDF file")
    pdf_to_img_parser.add_argument("output_dir", help="Directory where PNG pages will be saved")
    pdf_to_img_parser.add_argument("--dpi", type=int, default=150, help="DPI for page rendering (default: 150)")
    
    # md-to-pdf
    md_to_pdf_parser = subparsers.add_parser("md-to-pdf", help="Convert Markdown file to high-fidelity LaTeX PDF (powered by Pandoc)")
    md_to_pdf_parser.add_argument("input", help="Path to input Markdown file")
    md_to_pdf_parser.add_argument("output", help="Path to output PDF file")
    md_to_pdf_parser.add_argument("--header", help="Path to LaTeX header file (default: md_to_pdf/header.tex)")
    
    # run-notebook
    run_nb_parser = subparsers.add_parser("run-notebook", help="Headlessly execute a Jupyter notebook and save output cells")
    run_nb_parser.add_argument("notebook", help="Path to .ipynb file to execute")
    run_nb_parser.add_argument("output", nargs="?", default=None, help="Path for executed output file (default: overwrite in place)")
    run_nb_parser.add_argument("--cwd", default=None, help="Working directory for kernel execution")
    run_nb_parser.add_argument("--timeout", type=int, default=600, help="Per-cell execution timeout in seconds")

    # create-notebook
    notebook_parser = subparsers.add_parser("create-notebook", help="Create/generate a Jupyter Notebook from a JSON configuration")
    notebook_parser.add_argument("config", help="Path to notebook JSON configuration file (or preset alias like 'default-pca', 'apriori-lab')")
    notebook_parser.add_argument("output", nargs="?", default=None, help="Path where the output IPYNB notebook should be written")
    notebook_parser.add_argument("--student", default=None, help="Student name for template (default: Abu Musa Sakib); when given, a header without a student line, such as apriori-lab's, gets one")
    notebook_parser.add_argument("--course", default=None, help="Course code for template (default depends on the template, e.g. default-pca = CSE 903, apriori-lab = CSE 906)")
    notebook_parser.add_argument("--roll", default=None, help="Roll number for template (default: 10034); when given, a header without a student line, such as apriori-lab's, gets one")
    notebook_parser.add_argument("--run", action="store_true", help="Immediately execute notebook headlessly after creation")

    # export-notebook
    export_nb_parser = subparsers.add_parser("export-notebook", help="Deconstruct a notebook (.ipynb) into modular cell files and notebook_spec.json")
    export_nb_parser.add_argument("notebook", help="Path to input .ipynb file")
    export_nb_parser.add_argument("output_dir", help="Directory where template and cell files will be exported")
    export_nb_parser.add_argument("--spec-name", default="notebook_spec.json", help="Filename for the specification JSON (default: notebook_spec.json)")

    # make-slides
    slide_parser = subparsers.add_parser("make-slides", help="Generate PowerPoint presentation (.pptx) from JSON slide configuration")
    slide_parser.add_argument("config", help="Path to slide maker JSON configuration file")

    # patch-tool
    patch_parser = subparsers.add_parser("patch-tool", help="Universal code and course utility patcher")
    patch_parser.add_argument("patch_args", nargs=argparse.REMAINDER, help="Arguments passed to patch_course_tool (e.g. apply-spec, replace, insert, search, validate, generate-patch)")

    # notes-sync
    sync_parser = subparsers.add_parser("notes-sync", help="Synchronize markdown lecture notes to Inkstone or Orange Pi Memos")
    sync_parser.add_argument("sync_args", nargs=argparse.REMAINDER, help="Arguments forwarded to sync_pipeline (e.g. local-to-inkstone, local-to-memos)")

    # memos
    memos_parser = subparsers.add_parser("memos", help="Memos REST API & SQLite direct operations (list, post, import-file, tag)")
    memos_parser.add_argument("memos_args", nargs=argparse.REMAINDER, help="Arguments forwarded to memos_client")

    # inkstone
    ink_parser = subparsers.add_parser("inkstone", help="Inkstone Cloudflare Worker MCP operations (list, folders, create-folder, create, tag, move)")
    ink_parser.add_argument("ink_args", nargs=argparse.REMAINDER, help="Arguments forwarded to inkstone_client")

    # thread-search
    ts_parser = subparsers.add_parser("thread-search", help="AI assistant thread history & transcript search miner")
    ts_parser.add_argument("search_args", nargs=argparse.REMAINDER, help="Arguments forwarded to thread_search")

    # slide-miner
    sm_parser = subparsers.add_parser("slide-miner", help="Course slides & PDF extraction, filtering, and table mining")
    sm_parser.add_argument("miner_args", nargs=argparse.REMAINDER, help="Arguments forwarded to slide_miner (dump-pdf, dump-dir, filter, find-tables)")

    # build-master
    bm_parser = subparsers.add_parser("build-master", help="Consolidate modular markdown lecture notes into a single master document")
    bm_parser.add_argument("--dir", "-d", default=".", help="Directory containing modular lecture notes (default: current directory)")
    bm_parser.add_argument("--output", "-o", default=None, help="Output master markdown file path (default: auto-detected in dir)")
    bm_parser.add_argument("--title", "-t", default=None, help="Course title for top-level header")
    bm_parser.add_argument("--pdf", action="store_true", help="Automatically compile output markdown to PDF via course_tool")

    # Reusable Lab & Notebook Inspection Utilities
    ph_parser = subparsers.add_parser("parse-html", help="Extract clean text from an HTML file")
    ph_parser.add_argument("html_path", help="Path to HTML file")
    ph_parser.add_argument("--output", "-o", default=None, help="Optional output text file path")

    inb_parser = subparsers.add_parser("inspect-notebook", help="List cells and summaries of a Jupyter notebook")
    inb_parser.add_argument("nb_path", help="Path to .ipynb file")

    dnb_parser = subparsers.add_parser("dump-notebook", help="Extract all code cells from a Jupyter notebook into a .py file")
    dnb_parser.add_argument("nb_path", help="Path to .ipynb file")
    dnb_parser.add_argument("--output", "-o", default=None, help="Optional output .py file path")

    args = parser.parse_args()
    
    if args.command == "read-pptx":
        print(PptxReader.extract_text(args.path, search_query=args.search, pages=args.pages))
    elif args.command == "read-pdf":
        print(PdfReaderHelper.extract_text(args.path, search_query=args.search, pages=args.pages, output_file=args.output, list_pages=args.list_pages))
    elif args.command == "read-docx":
        print(DocxReaderHelper.extract_text(args.path, search_query=args.search))
    elif args.command == "md-to-docx":
        convert_md_to_docx(args.input, args.output, cover_overrides={
            "COURSE_CODE": args.course, "STUDENT_NAME": args.student, "STUDENT_ID": args.id})
    elif args.command == "table-copy":
        copy_header_table(args.src, args.dest, logo_path=args.logo, logo_width=args.logo_width)
        print("Table copy completed successfully!")
    elif args.command == "inspect-docx":
        inspect_docx_elements(args.doc)
    elif args.command == "inspect-drawings":
        inspect_docx_drawings(args.doc, table_idx=args.table, row_idx=args.row, cell_idx=args.cell, paragraph_idx=args.paragraph)
    elif args.command == "replace-logo":
        replace_docx_logo(args.doc, args.logo, logo_width=args.logo_width, table_idx=args.table, row_idx=args.row, cell_idx=args.cell, paragraph_idx=args.paragraph)
        print("Logo replaced successfully!")
    elif args.command == "pdf-to-images":
        convert_pdf_to_images(args.pdf_path, args.output_dir, dpi=args.dpi)
        print("PDF to images conversion completed successfully!")
    elif args.command == "run-notebook":
        run_notebook(args.notebook, output_path=args.output, working_dir=args.cwd, timeout=args.timeout)
    elif args.command == "create-notebook":
        generate_notebook(args.config, args.output, student_name=args.student, course_code=args.course, roll_no=args.roll, execute=args.run)
    elif args.command == "export-notebook":
        export_notebook_to_template(args.notebook, args.output_dir, spec_filename=args.spec_name)
    elif args.command == "make-slides":
        make_presentation_from_config(args.config)
    elif args.command == "patch-tool":
        # Forward directly to patch_course_tool main
        sys.argv = [sys.argv[0]] + args.patch_args
        patch_course_tool.main()
    elif args.command == "notes-sync":
        sys.argv = [sys.argv[0]] + args.sync_args
        sync_pipeline.main()
    elif args.command == "memos":
        sys.argv = [sys.argv[0]] + args.memos_args
        memos_client.main()
    elif args.command == "inkstone":
        sys.argv = [sys.argv[0]] + args.ink_args
        inkstone_client.main()
    elif args.command == "thread-search":
        sys.argv = [sys.argv[0]] + args.search_args
        thread_search.main()
    elif args.command == "slide-miner":
        sys.argv = [sys.argv[0]] + args.miner_args
        slide_miner.main()
    elif args.command == "build-master":
        import build_master
        build_master.build_master_notes(args.dir, output_path=args.output, course_title=args.title, compile_pdf=args.pdf)
    elif args.command == "md-to-pdf":
        convert_md_to_pdf(args.input, args.output, header_tex=args.header)
        print("Markdown to PDF conversion completed successfully!")
    elif args.command == "parse-html":
        import lab_helpers
        text = lab_helpers.parse_html(args.html_path, output_path=args.output)
        if not args.output:
            print(text)
        else:
            print(f"Saved extracted text to {args.output}")
    elif args.command == "inspect-notebook":
        import lab_helpers
        print(lab_helpers.inspect_notebook(args.nb_path))
    elif args.command == "dump-notebook":
        import lab_helpers
        code = lab_helpers.dump_notebook_code(args.nb_path, output_path=args.output)
        if not args.output:
            print(code)
        else:
            print(f"Saved notebook code dump to {args.output}")
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
