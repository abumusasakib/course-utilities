import json
from bs4 import BeautifulSoup


def parse_html(html_path, output_path=None):
    """Extract clean readable text from an HTML file."""
    with open(html_path, "r", encoding="utf-8") as f:
        soup = BeautifulSoup(f.read(), "html.parser")
    text = soup.get_text(separator="\n", strip=True)
    if output_path:
        with open(output_path, "w", encoding="utf-8") as out:
            out.write(text)
    return text


def inspect_notebook(nb_path):
    """Return a summary of all cells in a Jupyter notebook."""
    with open(nb_path, "r", encoding="utf-8") as f:
        nb = json.load(f)
    lines = [f"Total cells: {len(nb['cells'])}"]
    for i, cell in enumerate(nb["cells"]):
        ctype = cell["cell_type"]
        src = "".join(cell["source"])
        first_line = src.splitlines()[0] if src.splitlines() else ""
        lines.append(f"Cell {i} ({ctype}): {first_line[:80]}")
    return "\n".join(lines)


def dump_notebook_code(nb_path, output_path=None):
    """Extract all code cells from a Jupyter notebook into a single Python script."""
    with open(nb_path, "r", encoding="utf-8") as f:
        nb = json.load(f)
    chunks = []
    for i, cell in enumerate(nb["cells"]):
        if cell["cell_type"] == "code":
            chunks.append(f"# === CELL {i} ===\n" + "".join(cell["source"]))
    code = "\n\n".join(chunks) + "\n"
    if output_path:
        with open(output_path, "w", encoding="utf-8") as out:
            out.write(code)
    return code
