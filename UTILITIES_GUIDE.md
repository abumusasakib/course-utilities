# Course Helper Utilities

This directory contains the consolidated CLI course helper tool `course_tool.py` as well as modular underlying engines for document processing, presentation creation, notebook operations, and programmatic code patching.

---

## 🚀 Unified Point of Entry: `course_tool.py`

All course utilities are directly exposed through `course_tool.py` subcommands. You can run `python course_tool.py --help` at any time to inspect options.

```
usage: course_tool.py [-h]
                      {read-pptx,read-pdf,read-docx,md-to-docx,table-copy,inspect-docx,inspect-drawings,replace-logo,pdf-to-images,md-to-pdf,run-notebook,create-notebook,export-notebook,make-slides,patch-tool,notes-sync,memos,inkstone,thread-search}
                      ...
```

---

## Detailed Tool Inventory & Usage Instructions

### 1. `course_tool.py` CLI Subcommands (`lab_helpers.py`)

- **`parse-html`** — Extract clean, readable text from any HTML file (e.g., lab instructions or web exports):

  ```bash
  python D:\courses\utilities\course_tool.py parse-html <html_path> [-o output.txt]
  ```

- **`inspect-notebook`** — List all cells (index, cell type, first-line summary) of any `.ipynb` notebook:

  ```bash
  python D:\courses\utilities\course_tool.py inspect-notebook <nb_path>
  ```

- **`dump-notebook`** — Extract all code cells from any `.ipynb` notebook into a single `.py` script:

  ```bash
  python D:\courses\utilities\course_tool.py dump-notebook <nb_path> [-o output.py]
  ```

### 2. Programmatic Notebook Builder (`notebook_builder.py`)

`NotebookBuilder` and `build_from_cells` allow generating any `.ipynb` notebook programmatically from Python:

```python
from dqn_builder import NotebookBuilder

nb = (
    NotebookBuilder()
    .add_markdown("# My Notebook")
    .add_pip_install(["gymnasium", "torch"])
    .add_code("print('Hello!')")
)
nb.save("my_notebook.ipynb")
```

---

### 3. Read & Search PowerPoint Slides (`read-pptx`)

Extracts text from slides, supports page range filtering, and searches for specific terms.

- **Usage**: `python course_tool.py read-pptx <path_to_file.pptx> [--search TEXT] [--pages 1-5,10]`
- **Examples**:

  ```bash
  # Extract text from all slides
  python course_tool.py read-pptx "d:\courses\cse201\slides\L10_Primes_GCD_LCM.pptx"

  # Filter specific slide pages
  python course_tool.py read-pptx "d:\courses\cse201\slides\L10_Primes_GCD_LCM.pptx" --pages 12-14

  # Search for terms across slides
  python course_tool.py read-pptx "d:\courses\cse201\slides\L10_Primes_GCD_LCM.pptx" --search "Goldbach"
  ```

---

### 4. Read & Search Word Documents (`read-docx`)

Extracts all regular paragraph text and equations (including Office Math markup).

- **Usage**: `python course_tool.py read-docx <path_to_file.docx> [--search TEXT]`
- **Example**:

  ```bash
  python course_tool.py read-docx "d:\courses\cse201\slides\Q_1.docx" --search "induction"
  ```

---

### 5. Read & Search PDF Documents (`read-pdf`)

Extracts page text, supports page range filtering, multi-keyword search, output file saving, and page number listing.

- **Usage**: `python course_tool.py read-pdf <path_to_file.pdf> [--search "term1,term2"] [--pages 280-310] [--output out.txt] [--list-pages]`
- **Examples**:

  ```bash
  # Page range extraction
  python course_tool.py read-pdf "path/to/book.pdf" --pages "280-295"

  # Keyword search across whole PDF
  python course_tool.py read-pdf "path/to/book.pdf" --search "Apriori,Table 6.1"

  # List only matching page numbers without dumping full text
  python course_tool.py read-pdf "path/to/book.pdf" --search "Apriori" --list-pages

  # Extract and save matching pages directly to a file
  python course_tool.py read-pdf "path/to/book.pdf" --search "FP-Growth" --pages "290-330" --output "extracted_ch6.txt"
  ```

---

### 6. Convert Markdown to Word Documents (`md-to-docx`)

High-fidelity conversion of Markdown files into formatted Word documents with table borders, inline code formatting, LaTeX math symbols, and automatic Mermaid diagram image rendering.

- **Usage**: `python course_tool.py md-to-docx <input.md> <output.docx> [--course CODE] [--student NAME] [--id ID]`
- **Example**:

  ```bash
  python course_tool.py md-to-docx "d:\courses\cse201\slides\assignment.md" "d:\courses\cse201\slides\assignment.docx"

  # Same file, with the cover page details set from the command line
  python course_tool.py md-to-docx assignment.md assignment.docx --course "CSE 906" --student "Abu Musa Sakib" --id 10034
  ```

- **Cover page**: a file that contains a `# Cover Page Info` block gets a formatted cover page. The block is `KEY: value` lines that end at a `PAGE_BREAK` line. Keys used: `TITLE`, `COURSE_CODE`, `COURSE_NAME`, `DOCUMENT_TYPE`, `STUDENT_NAME`, `STUDENT_ID`, `INSTRUCTOR`, `DATE` and `LOGO_PATH`.
- **Setting it from the command line**: `--course`, `--student` and `--id` replace `COURSE_CODE`, `STUDENT_NAME` and `STUDENT_ID` from the file (and add the key if the file lacks it). An option you leave out keeps the file's value. They only affect a cover page: a file without a `# Cover Page Info` block prints a note and is converted as before.
- **Tests**: `python -m unittest test_md_to_docx -v`

---

### 7. Convert Markdown to LaTeX PDF (`md-to-pdf`)

Converts Markdown files into publication-quality LaTeX PDFs via Pandoc and XeLaTeX. Preprocesses Mermaid diagrams into PNGs, handles equation wrapping, and ensures long links break cleanly without overflowing page margins.

- **Usage**: `python course_tool.py md-to-pdf <input.md> <output.pdf> [--header header.tex]`
- **Example**:

  ```bash
  python course_tool.py md-to-pdf "input_notes.md" "output_notes.pdf"
  ```

---

### 8. DOCX Header Table & Logo Operations (`table-copy`, `inspect-docx`, `inspect-drawings`, `replace-logo`)

Utilities for standardizing course headers, document logos, and XML drawings inside Word `.docx` documents.

- **Copy Table & Logo**:

  ```bash
  python course_tool.py table-copy "source_template.docx" "target_document.docx" --logo "new_logo.png" --logo-width 0.791
  ```

- **Inspect Document Elements**:

  ```bash
  python course_tool.py inspect-docx "document.docx"
  python course_tool.py inspect-drawings "document.docx" --table 0 --row 0 --cell 0
  ```

- **Replace Logo Directly**:

  ```bash
  python course_tool.py replace-logo "document.docx" "new_logo.png" --table 0 --row 0 --cell 0
  ```

---

### 9. Render PDF Pages to Images (`pdf-to-images`)

Renders PDF pages into individual high-resolution PNG images.

- **Usage**: `python course_tool.py pdf-to-images <pdf_path> <output_dir> [--dpi 150]`
- **Example**:

  ```bash
  python course_tool.py pdf-to-images "book_chapter.pdf" "figures_folder" --dpi 200
  ```

---

### 10. Create, Run & Export Jupyter Notebooks (`create-notebook`, `run-notebook`, `export-notebook`)

Modular Jupyter notebook lifecycle utilities powered by `notebook_utils`.

- **Create Notebook from Template or Spec**:

  ```bash
  # Generate from preset alias
  python course_tool.py create-notebook apriori-lab "lab1_apriori.ipynb" --student "Abu Musa Sakib" --course "CSE 906"

  # Create and immediately execute headlessly
  python course_tool.py create-notebook default-pca "pca_lab.ipynb" --run
  ```

  Presets (each one is a template folder under `notebook_utils/templates/`):

  | Preset aliases | Template | Course in the header |
  | --- | --- | --- |
  | `default-pca`, `pca`, `pca-classifier`, `pca_classifier` | `pca_classifier` | CSE 903 by default, set by `--course` |
  | `apriori`, `apriori-lab`, `apriori_lab`, `lab1`, `lab-1` | `apriori_lab` | CSE 906 by default, set by `--course` |
  | `trade-misinvoicing`, `trade_misinvoicing`, `tbml` | `trade_misinvoicing` | CSE 904 by default, set by `--course` |

  The `trade_misinvoicing` notebook (31 cells, from the CSE 904 trade-misinvoicing project) imports `src.data_loader`, `src.data_cleaner`, `src.model_trainer` and `src.model_evaluator`, so create it inside a project that has that `src` package, for example next to `Trade-Misinvoicing-Analysis/notebooks/`. Its header is generated in the standard format, so it carries `| **Roll No:** 10034`, which the original notebook's header did not have.

  The first argument can also be a template folder, a `notebook_spec.json`, or any JSON spec file. Options: `--student` (default "Abu Musa Sakib"), `--course`, `--roll` (default 10034) and `--run`.

  **How the course code works.**
  - `--student` and `--roll` are written into a header line that starts with `**Student:**` (for example `**Student:** Abu Musa Sakib | **Course:** CSE 903 | **Roll No:** 10034`).
  - A header with a `**Course:**` line but no student line (the `apriori_lab` header) gets `**Student:** NAME | **Roll No:** ROLL` as a new line right after the course line, but only when you pass `--student` and/or `--roll`; the one you leave out uses its default ("Abu Musa Sakib", 10034). Only the first such header cell gets it, and nothing is added without those options.
  - `--course` is written into that `**Student:**` line, and also into a `**Course:** CODE: Title` line, where only the code is replaced: `CSE 906: Advanced Data Mining / Pattern Mining` becomes `CSE 777: Advanced Data Mining / Pattern Mining`. This happens only when you pass `--course`, only in markdown cells, and only for a value that starts with a code such as `CSE 906`; a `**Course:**` line without one is left alone.
  - If you leave `--course` out, the template's own default is used: `pca_classifier` = CSE 903, `apriori_lab` = CSE 906, `trade_misinvoicing` = CSE 904, any other spec or folder = CSE 906. A `**Course:**` line is not rewritten in that case, so a spec with its own course text keeps it. `course_tool.py create-notebook` and `notebook_utils.py create` behave the same.
  - An explicit `--course "CSE 777"` always wins over the default.
  - The defaults live in `TEMPLATE_DEFAULT_COURSE` and `DEFAULT_COURSE` in `notebook_utils/notebook_utils.py`.
  - **Adding a template:** `python notebook_utils/notebook_utils.py export path/to/notebook.ipynb notebook_utils/templates --name my_template` writes `notebook_utils/templates/my_template/` (one file per cell plus `notebook_spec.json`). `python course_tool.py export-notebook path/to/notebook.ipynb OUTPUT_DIR [--spec-name FILE.json]` does the same into a folder you choose, without the `--name` subfolder. Then add its aliases to `PRESET_ALIASES` and its course to `TEMPLATE_DEFAULT_COURSE`. If the first markdown cell has a `**Student:**` line or a `**Course:**` line, `--student`, `--roll` and `--course` work on it with no other change. A test checks that every template folder has a default course and an alias.

  **Writing a spec file.** `notebook_spec.json` has a `cells` list. Each cell has a `cell_type` (`code` or `markdown`, default `code`) and its text from one of: `file` (a path relative to the spec's folder, usually under `cells/`), `content` (a string), or `source`. `source` may be a string or a list of lines; lines in a list that lack a trailing newline get one, except the last line. Optional keys: `metadata` on a cell, and `output_file`, `metadata`, `nbformat` and `nbformat_minor` at the top level.

  Tests for this part: `python -m unittest notebook_utils.test_notebook_utils -v`.

- **Headlessly Execute Notebook**:
  Executes cells headlessly via `nbclient`, saving output figures, logs, tables, and execution counts back into the notebook.

  ```bash
  # Execute and update in-place
  python course_tool.py run-notebook "path/to/notebook.ipynb"

  # Execute and save to a new file with custom cell timeout
  python course_tool.py run-notebook "path/to/notebook.ipynb" "executed_output.ipynb" --timeout 1200
  ```

- **Deconstruct Notebook into Modular Cell Files**:
  Splits an `.ipynb` notebook into standalone `.py` code cells, `.md` markdown cells, and a declarative `notebook_spec.json`.

  ```bash
  python course_tool.py export-notebook "path/to/notebook.ipynb" "templates/my_lab"
  ```

---

### 11. Programmatic Presentation Generator (`make-slides`)

Generates 16:9 widescreen PowerPoint `.pptx` decks with consistent typography, custom callout containers, and color themes from a declarative JSON slide configuration.

- **Usage**: `python course_tool.py make-slides <path_to_config.json>`
- **Example**:

  ```bash
  python course_tool.py make-slides "d:\courses\utilities\slide_maker\config\week1.json"
  ```

---

### 12. Universal Code & Utilities Patcher (`patch-tool`)

A declarative, recipe-driven code modification and patch engine modeled after `VisionXAI-Utilities/patch_notebook`. Also accessible directly via `python patch_course_tools/patch_course_tool.py`.

- **Apply a JSON Patch Specification**:

  ```bash
  python course_tool.py patch-tool apply-spec --target "path/to/file.py" --spec "patches/my_patch_spec.json"
  ```

- **Search Snippets with Context**:

  ```bash
  python course_tool.py patch-tool search --target "course_tool.py" --query "run-notebook"
  ```

- **Find and Replace Snippets**:

  ```bash
  python course_tool.py patch-tool replace --target "file.py" --find "old_code" --content "new_code"
  ```

- **Insert Code Relative to Anchor**:

  ```bash
  python course_tool.py patch-tool insert --target "file.py" --anchor "def main():" --position before --content "# Hook"
  ```

- **Generate Patch Spec from Session Transcript**:

  ```bash
  python course_tool.py patch-tool generate-patch --transcript "logs/transcript.jsonl" --target-file "course_tool.py" --output-name "recovered_spec"
  ```

- **Generate Patch Spec from File Diff**:

  ```bash
  python course_tool.py patch-tool diff-patch --orig "original.py" --modified "modified.py" --output-name "diff_spec"
  ```

- **Validate Python Syntax**:

  ```bash
  python course_tool.py patch-tool validate --target "file.py"
  ```

- **Deploy Patch System to Any Directory**:

  ```bash
  python course_tool.py patch-tool deploy --target-dir "D:\courses\utilities"
  ```

- **How to Restore Any Tool If Zeroed Out or Corrupted**:
  Every course utility has a dedicated 100% reconstruction spec and companion full-source file in `patch_course_tools/patches/`. To restore any tool to complete working order, run:

  ```powershell
  python D:\courses\utilities\patch_course_tools\patch_course_tool.py apply-spec --target <PATH_TO_TARGET> --spec D:\courses\utilities\patch_course_tools\patches\<TOOL>_100pct_reconstruct_spec.json
  ```

  **Example (recovering `sync_pipeline.py`)**:

  ```powershell
  python D:\courses\utilities\patch_course_tools\patch_course_tool.py apply-spec --target D:\courses\utilities\notes_sync\sync_pipeline.py --spec D:\courses\utilities\patch_course_tools\patches\sync_pipeline_100pct_reconstruct_spec.json
  ```

---

### 13. Multi-Platform Note Synchronization & History Mining (`notes-sync`, `memos`, `inkstone`, `thread-search`)

Modular utilities under `notes_sync/` for synchronizing local course notes to **Inkstone** and self-hosted **Memos** (Orange Pi / Linux host), as well as mining historical AI assistant conversation threads.

#### ⚙️ Configuration & Environment Setup (`.env`)

The notes synchronization utilities automatically read connection parameters, API keys, and credentials from `D:\courses\utilities\.env` (or environment variables). Ensure `.env` is configured before running sync commands:

```ini
# Inkstone Configuration
INKSTONE_URL=https://inkstone.<user>.workers.dev
INKSTONE_API_KEY=ink_xxx

# Memos Configuration (Orange Pi Tailscale / Host)
MEMOS_URL=http://100.115.216.109:5230
MEMOS_TOKEN=memos_pat_xxx
MEMOS_SSH_HOST=100.115.216.109
MEMOS_SSH_USER=root
MEMOS_DB_PATH=/opt/memos/data/memos_prod.db
```

#### A. High-level Sync Pipeline (`notes-sync`)

- **Automatic Granular Topic Tagging**:
  The sync pipeline includes an automated dynamic tag extractor (`notes_sync/tag_extractor.py`) that analyzes markdown structure (course code detection, sanitized title candidates, and high-signal headings) to generate unique topic tags (e.g. `['CSE908', 'lec3-mcts', 'building-blocks-mcts']` for Inkstone and `#CSE908 #lec3_mcts #building_blocks_mcts` for Memos). Omitting `--tags` automatically engages dynamic topic tagging.

- **Automatic Image Resolution**:
  Any local image links referenced in markdown (`![alt](images/fig.png)` or `./diagram.png`) are automatically uploaded to Inkstone or Memos attachments and rewritten in the synchronized markdown text.

- **Sync Local Folder of Markdown Notes to Inkstone**:
  Uploads all `.md` files in the directory to Inkstone, automatically creating the parent course folder and subfolder if they do not exist:

  ```bash
  # Using course_tool.py wrapper
  python course_tool.py notes-sync local-to-inkstone \
    --dir "D:\courses\pmaide\cse908\lecture notes" \
    --parent-folder "CSE908" \
    --folder "Lecture Notes"

  # Or using sync_pipeline.py directly with explicit credentials:
  python notes_sync/sync_pipeline.py local-to-inkstone \
    --dir "D:\courses\pmaide\cse908\lecture notes" \
    --parent-folder "CSE908" \
    --folder "Lecture Notes" \
    --url "https://inkstone.<user>.workers.dev" \
    --key "ink_xxx"
  ```

- **Sync Local Notes to Orange Pi Memos via Direct SSH SQLite Injection**:
  Bypasses the 8,192-character REST API limit so large, comprehensive lecture notes are inserted intact directly into `memos_prod.db`:

  ```bash
  # Using course_tool.py wrapper
  python course_tool.py notes-sync local-to-memos \
    --dir "D:\courses\pmaide\cse908\lecture notes" \
    --ssh-host "100.115.216.109" \
    --ssh-user "root" \
    --ssh-key "~/.ssh/id_ed25519"

  # Or using sync_pipeline.py directly:
  python notes_sync/sync_pipeline.py local-to-memos \
    --dir "D:\courses\pmaide\cse908\lecture notes" \
    --ssh-host "100.115.216.109" \
    --ssh-user "root" \
    --ssh-key "C:\Users\<user>\.ssh\id_ed25519" \
    --db-path "/opt/memos/data/memos_prod.db"
  ```

#### B. Direct Memos Client (`memos`)

Supports both REST API operations and local/remote SQLite operations:

```bash
# List recent memos via API
python course_tool.py memos list --url http://100.115.216.109:5230 --token memos_pat_xxx

# Import large markdown file directly into SQLite
python course_tool.py memos import-file "notes.md" --title "Course Notes" --tags "#CSE907" --sqlite-path /opt/memos/data/memos_prod.db

# Retag existing memos matching a keyword
python course_tool.py memos tag --sqlite-path /opt/memos/data/memos_prod.db --match "CSE907" --tags "#CSE907 #lecture_notes"
```

#### C. Inkstone Client (`inkstone`)

Direct client for Inkstone Cloudflare Worker MCP endpoints:

```bash
# List folder hierarchy
python course_tool.py inkstone folders

# Create folder
python course_tool.py inkstone create-folder "CSE907"

# Create note with tags and folder
python course_tool.py inkstone create "Lecture 1" --file "./note.md" --tags "CSE907,ai-ethics" --folder-id <FOLDER_ID>
```

#### D. AI Conversation History Search & Mining (`thread-search`)

Extracts insights, code, and links from local Codex/Antigravity SQLite histories:

```bash
# Search thread items SQLite database
python course_tool.py thread-search db-search --db ~/.codex/thread_history_1.sqlite --query "inkstone"

# Dump entire dialogue for a thread ID to text
python course_tool.py thread-search dump-thread --db ~/.codex/thread_history_1.sqlite --thread-id 01a13df7... --output thread.txt

# Scan a transcript for regex patterns
python course_tool.py thread-search scan-text transcript.txt --pattern "https?://[^\s]+"
```

#### E. Slide & Case Study Mining Engine (`slide-miner`)

Extracts, filters, and searches course slides and presentation PDFs (using PyMuPDF or pypdf):

```bash
# Dump a single PDF with page boundaries
python course_tool.py slide-miner dump-pdf "path/to/slides.pdf" -o "extracted.txt"

# Batch extract all slide PDFs in a lecture directory
python course_tool.py slide-miner dump-dir "d:/courses/cse907/lectures" -o "all_lectures.txt"

# Filter slide text by multiple keywords
python course_tool.py slide-miner filter "all_lectures.txt" -k "bias,treatment,simpson" -o "filtered.txt"

# Scan extracted slides for tables, metrics, percentages, and case study data
python course_tool.py slide-miner find-tables "all_lectures.txt" -o "tables.txt"
```

#### F. Single-Note Sync & Update (`notes-sync note-to-inkstone`, `notes-sync note-to-memos`)

Sync or update a single lecture note directly to Inkstone or Memos (bypassing full folder scans):

```bash
# Update or create note in Inkstone
python course_tool.py notes-sync note-to-inkstone "path/to/note.md" --note-id 01m656sdh78ryvc2kr4x9b8bq7 --tags "CSE907,midterm"

# Update or upsert note in Memos via SSH SQLite
python course_tool.py notes-sync note-to-memos "path/to/note.md" --memo-id 19 --tags "#CSE907 #midterm"
```

#### G. Master Notes Consolidation Engine (`build-master`)

Automatically discovers, sorts, formats, and consolidates all modular chapter/lecture `.md` notes in a course directory into a unified master document (with optional on-the-fly PDF compilation):

```bash
# Auto-discover and build master document for a course notes folder
python course_tool.py build-master --dir "d:\courses\pmaide\cse905\lecture notes" --title "CSE 905: Advanced Machine Learning & Deep Learning"

# Build master notes and immediately compile to PDF
python course_tool.py build-master --dir "d:\courses\pmaide\cse905\lecture notes" --pdf
```

---

## 🛡️ Best Practices: Patching Course Tools & Transcript Recovery

> [!IMPORTANT]
> **When patching course tools, always make tool calls in such a way that they are easily recoverable using `recovery_utils.py` before executing modifications:**

1. **Keep Search & Target Snippets Unambiguous**:
   - Provide clean, multi-line snippets with sufficient leading/trailing anchor context (e.g. function signatures or unique comments).
   - Avoid replacing vast spans of arbitrary lines when localized target blocks can be matched.

2. **Always Use Declarative Specifications for Complex Changes**:
   - Create or maintain a specification in `patch_course_tools/patches/<recipe>_spec.json`.
   - Include a `"check_snippet"` field in every operation to guarantee **idempotency** (so re-running a patch will safely skip already-applied operations).

3. **Transcript-Driven Patch Reconstruction**:
   If edits ever need to be audited or rebuilt after a session, use `recovery_utils.py` / `recover-tools` / `generate-patch`:

   ```bash
   # Reconstruct patch specification directly from agent conversation logs
   python patch_course_tools/patch_course_tool.py generate-patch \
     --transcript "path/to/transcript_full.jsonl" \
     --target-file "course_tool.py" \
     --output-name "recovered_patch_spec"
   ```

   This automatically extracts and pairs all `TargetContent` and `ReplacementContent` chunks from previous tool invocations into an actionable JSON recipe.
