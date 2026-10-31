import docx
import copy
import sys
from docx.shared import Inches

def copy_header_table(src_path, dest_path, logo_path=None, logo_width=0.791):
    """
    Copies the first two tables (header info and student name/ID blocks) from a source DOCX
    to the beginning of a destination DOCX, optionally replacing the logo in the top-left cell.
    """
    doc_src = docx.Document(src_path)
    doc_dest = docx.Document(dest_path)
    
    num_tables_to_copy = min(2, len(doc_src.tables))
    body = doc_dest.element.body
    
    insert_idx = 0
    for i in range(num_tables_to_copy):
        tbl = doc_src.tables[i]
        tbl_elm = copy.deepcopy(tbl._tbl)
        body.insert(insert_idx, tbl_elm)
        insert_idx += 1
        
        p_elm = doc_dest.add_paragraph()._element
        body.insert(insert_idx, p_elm)
        insert_idx += 1
        
    if logo_path and len(doc_dest.tables) > 0:
        replace_docx_logo(dest_path, logo_path, logo_width=logo_width, table_idx=0, row_idx=0, cell_idx=0, paragraph_idx=0)
    else:
        doc_dest.save(dest_path)

def inspect_docx_elements(doc_path):
    """
    Sequentially prints paragraphs and tables in a docx file showing their textual contents.
    """
    doc = docx.Document(doc_path)
    print(f"=== {doc_path} ELEMENTS ===")
    for i, element in enumerate(doc.element.body):
        tag = element.tag.split('}')[-1]
        if tag == 'tbl':
            tbl_idx = [t._element for t in doc.tables].index(element)
            print(f"Table {tbl_idx}:")
            t = doc.tables[tbl_idx]
            for r_idx, row in enumerate(t.rows):
                cells_text = []
                for c_idx, cell in enumerate(row.cells):
                    cells_text.append(f"C{c_idx}: {cell.text.strip().replace(chr(10), ' | ')}")
                print(f"  Row {r_idx}: {cells_text}")
        elif tag == 'p':
            p_idx = [p._element for p in doc.paragraphs].index(element)
            print(f"Paragraph {p_idx}: {doc.paragraphs[p_idx].text}")

def inspect_docx_drawings(doc_path, table_idx=0, row_idx=0, cell_idx=0, paragraph_idx=0):
    """
    Inspects and prints whether runs in a cell paragraph contain drawing/image elements.
    """
    doc = docx.Document(doc_path)
    if len(doc.tables) <= table_idx:
        print(f"Table index {table_idx} out of range.")
        return
    table = doc.tables[table_idx]
    if len(table.rows) <= row_idx:
        print(f"Row index {row_idx} out of range.")
        return
    row = table.rows[row_idx]
    if len(row.cells) <= cell_idx:
        print(f"Cell index {cell_idx} out of range.")
        return
    cell = row.cells[cell_idx]
    if len(cell.paragraphs) <= paragraph_idx:
        print(f"Paragraph index {paragraph_idx} out of range.")
        return
    
    p = cell.paragraphs[paragraph_idx]
    print(f"Runs in Table {table_idx}, Row {row_idx}, Cell {cell_idx}, Paragraph {paragraph_idx}: {len(p.runs)}")
    for idx, run in enumerate(p.runs):
        drawing_elements = run._r.findall('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}drawing')
        print(f"  Run {idx}: text='{run.text}', has_drawing={len(drawing_elements) > 0}")

def replace_docx_logo(doc_or_path, logo_path, logo_width=0.791, table_idx=0, row_idx=0, cell_idx=0, paragraph_idx=0):
    """
    Replaces or places a drawing/image in a specific cell paragraph or body paragraph with a new image.
    """
    if isinstance(doc_or_path, docx.document.Document):
        doc = doc_or_path
        should_save = False
    else:
        doc = docx.Document(doc_or_path)
        should_save = True

    if table_idx is None:
        if len(doc.paragraphs) <= paragraph_idx:
            raise IndexError(f"Paragraph index {paragraph_idx} out of range.")
        p = doc.paragraphs[paragraph_idx]
    else:
        if len(doc.tables) <= table_idx:
            raise IndexError(f"Table index {table_idx} out of range.")
        table = doc.tables[table_idx]
        if len(table.rows) <= row_idx:
            raise IndexError(f"Row index {row_idx} out of range.")
        row = table.rows[row_idx]
        if len(row.cells) <= cell_idx:
            raise IndexError(f"Cell index {cell_idx} out of range.")
        cell = row.cells[cell_idx]
        if len(cell.paragraphs) <= paragraph_idx:
            raise IndexError(f"Paragraph index {paragraph_idx} out of range.")
        p = cell.paragraphs[paragraph_idx]
    
    # Clear all runs in this paragraph
    for r in list(p.runs):
        p._p.remove(r._r)
        
    # Add new logo image
    run = p.add_run()
    run.add_picture(logo_path, width=Inches(logo_width))
    
    if should_save:
        doc.save(doc_or_path)

