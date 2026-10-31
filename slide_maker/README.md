# CSE 201: Discrete Mathematics - Slide & Content Utilities

This repository provides a modular, programmatically driven pipeline designed to extract learning materials from syllabus documents and textbooks, and dynamically generate presentation slides for course topics.

---

## 📂 Project Directory Structure

```text
cse201/
├── config/
│   └── week1.json              # Slide content configuration for Week 1
├── scripts/
│   ├── extract_pdf.py          # PDF text extraction and search utility (fitz/PyMuPDF)
│   └── make_ppt.py             # PowerPoint presentation generation engine (python-pptx)
├── CSE201.pdf                  # Course Syllabus Outline (Reference)
├── RosenDiscreteMath8Ed.pdf    # Main Textbook: Kenneth H. Rosen, 8th Edition (Reference)
└── README.md                   # System documentation (this file)
```

---

## 🛠️ Setup & Installation

Before running the tools, ensure you have **Python 3.8+** installed. You will need to install the project's external dependencies:

```powershell
pip install pymupdf python-pptx
```

---

## 📝 1. PDF Extract & Search Utility (`extract_pdf.py`)

extract_pdf.py is a command-line tool for reading and querying PDF documents, designed to work securely with Windows terminal console encoding.

### Usage

Run the script from your terminal using one of the following modes:

#### A. Full PDF Text Extraction

Extracts all text content from the target PDF:

```powershell
python scripts/extract_pdf.py <pdf_path>
```

*Example:*

```powershell
python scripts/extract_pdf.py CSE201.pdf
```

#### B. Targeted Page Extraction

Extracts text from specifically chosen, space-separated page numbers (0-indexed):

```powershell
python scripts/extract_pdf.py <pdf_path> [page_idx_1] [page_idx_2] ...
```

*Example (extracts pages 1 and 2):*

```powershell
python scripts/extract_pdf.py CSE201.pdf 0 1
```

#### C. Case-Insensitive Keyword Search

Searches the entire PDF for a specific keyword or phrase and prints the matched page content:

```powershell
python scripts/extract_pdf.py <pdf_path> "<search_keyword>"
```

*Example:*

```powershell
python scripts/extract_pdf.py RosenDiscreteMath8Ed.pdf "De Morgan's Laws"
```

---

## 📊 2. Dynamic PowerPoint Engine (`make_ppt.py`)

make_ppt.py is a parameterizable presentation generation utility. By decoupling the presentation logic from the actual slide content via JSON configuration files, slides for future weeks can be compiled in seconds without writing Python code.

### Usage

#### A. Generate Slides using Default Config (Week 1)

If run without any arguments, the engine automatically compiles slides for **Week 1** using the default configuration file:

```powershell
python scripts/make_ppt.py
```

#### B. Generate Slides for Subsequent Weeks

To generate slides using a specific configuration file (e.g., Week 2):

```powershell
python scripts/make_ppt.py <path_to_config_json>
```

*Example:*

```powershell
python scripts/make_ppt.py config/week2.json
```

---

## ⚙️ How to Add Future Weeks (`config/` JSON Schema)

To generate presentations for new weeks, simply create a new `.json` file inside the `config/` directory.

### Configuration Schema

Each configuration file must adhere to the following JSON structure:

```json
{
  "course_title": "CSE 201: Discrete Mathematics",
  "course_subtitle": "Week X: Topic Name\nReference: Rosen, 8th Edition",
  "output_file": "d:/courses/cse201/WeekX_TopicName_Slides.pptx",
  "slides_data": [
    {
      "title": "Slide Title",
      "paragraphs": [
        { "text": "This is a root paragraph/bullet point.", "level": 0 },
        { "text": "This is a level 1 indented sub-bullet.", "level": 1 },
        { "text": "This is a level 2 indented sub-bullet.", "level": 2 }
      ]
    }
  ]
}
```

### Quick Checklist for Adding New Slides

1. **Create** `config/week2.json` or subsequent configs using the schema above.
2. **Define** slide titles and structure bullets using `text` and optional indentation `level` (default is `0`).
3. **Compile** using:

   ```powershell
   python scripts/make_ppt.py config/week2.json
   ```

---

## 💎 Features

- **Encoding Safety**: Avoids standard Windows terminal encoding exceptions by streaming UTF-8 bytes to the stdout stream.
- **Dynamic Directory Layout**: Engine dynamically resolves directories and builds paths safely on runtime.
- **Hierarchical Bullet Indentation**: Fully supports custom multi-level nested list items (`level: 0`, `level: 1`, `level: 2`) within slides.
