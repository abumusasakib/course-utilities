# Course Utilities (`D:\courses\utilities`)

A unified Python CLI (`course_tool.py`) and helper library for course document processing, Jupyter notebook automation, presentation generation, and lecture note management.

## Quick Start

Run any subcommand via `course_tool.py`:

```bash
python D:\courses\utilities\course_tool.py --help
```

## Key Capabilities

- **Document & Report Conversion:** Convert Markdown to LaTeX PDF (`md-to-pdf`) or Word DOCX (`md-to-docx`), render PDF pages to PNG (`pdf-to-images`), and read/inspect PPTX, PDF, and DOCX files (`read-pptx`, `read-pdf`, `read-docx`, `inspect-docx`).
- **Jupyter Notebook Automation:** Headlessly execute notebooks (`run-notebook`), inspect cell structures (`inspect-notebook`), extract all code cells to Python (`dump-notebook`), export/create notebooks from templates (`export-notebook`, `create-notebook`; presets, course defaults and spec format are in [UTILITIES_GUIDE.md section 10](UTILITIES_GUIDE.md#10-create-run--export-jupyter-notebooks-create-notebook-run-notebook-export-notebook)), or build any `.ipynb` programmatically via `NotebookBuilder` in `notebook_builder.py`.
- **HTML & Slide Mining:** Extract clean text from HTML lab instructions (`parse-html`), mine course slides (`slide-miner`), and generate PowerPoint decks (`make-slides`).
- **Notes & Knowledge Sync:** Consolidate modular markdown lecture notes (`build-master`), sync notes (`notes-sync`), and interact with Memos/Inkstone (`memos`, `inkstone`).

## Full Documentation

For detailed CLI arguments, usage examples, and module references, see **[UTILITIES_GUIDE.md](UTILITIES_GUIDE.md)**.
