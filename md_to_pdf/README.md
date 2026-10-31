# Markdown to PDF Generation Guide

This directory contains support files for the reusable Pandoc workflow in `D:\courses\utilities\course_tool.py`.

The backend is Pandoc. This workflow does not use Microsoft Word, Word COM automation, or a DOCX intermediate when producing PDFs.

## Prerequisites

To generate the PDF, you must have the following tools installed on your system:

1. **Pandoc**: The universal document converter. [Download here](https://pandoc.org/installing.html).
2. **LaTeX Engine**: A TeX distribution is required for PDF output.
    * **Windows**: [MiKTeX](https://miktex.org/download) (Recommended)
    * **macOS**: MacTeX
    * **Linux**: TeX Live

## File Inventory

* `header.tex`: A LaTeX configuration file that ensures long URLs wrap correctly and optimizes document spacing.
* `texmf-shims/`: Local TeX shims used by some minimal TeX installations.

## Generation Command

Run the consolidated utility from PowerShell:

```powershell
python D:\courses\utilities\course_tool.py md-to-pdf "D:\path\input.md" "D:\path\output.pdf"
```

The utility uses this Pandoc profile, with Mermaid preprocessing and local TeX shims handled by `course_tool.py`:

```powershell
pandoc input.md -o output.pdf -H header.tex -V geometry:a4paper -V geometry:margin=2cm -V colorlinks --variable=breaklinks=true --syntax-highlighting=idiomatic --pdf-engine=xelatex
```

By default, the utility does not force Microsoft Office fonts. XeLaTeX/Pandoc uses its normal LaTeX font stack.

## Mermaid Diagrams

Pandoc does not render Mermaid blocks directly. `course_tool.py` renders fenced Mermaid blocks to `mermaid_diagram_1.png`, `mermaid_diagram_2.png`, and so on, then replaces each block with the matching image before calling Pandoc.

Figure captions are inferred from the nearest useful preceding heading or sentence, so the PDF does not show generic labels such as `Mermaid diagram 1`.

### Key Parameters Explained

* `-H "header.tex"`: Includes the custom LaTeX header for line breaking and code-block formatting.
* `-V geometry:a4paper`: Sets the physical page size to A4.
* `-V geometry:margin=2cm`: Sets standard 2cm margins to ensure the content fits within 2 pages.
* `-V colorlinks`: Enables clickable, colored links for better digital readability.
* `--variable=breaklinks=true`: Forces LaTeX to break long links across lines, preventing margin overflow.
* `--syntax-highlighting=idiomatic`: Uses Pandoc's current syntax-highlighting option while preserving code-block wrapping from `header.tex`.
* `--pdf-engine=xelatex`: Enables Unicode-aware PDF generation.
