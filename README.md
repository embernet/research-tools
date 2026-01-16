# Research Tools

This directory contains utility tools to assist with the PhD analysis project.

## Tools

### 1. Researcher Tool (Web Interface)
**Entryfile**: `main.py`
**Description**: A FastAPI-based web application for exploring and analyzing the document dataset.
**Key Features**:
- **File Explorer**: Navigate through PDF and Markdown documents.
- **Document Viewer**: Embedded PDF viewer and Markdown renderer.
- **Word Cloud Analysis**:
    - Automatic word frequency analysis.
    - Interactive SVG word clouds.
    - Right-click to exclude words (persistent config).
    - Copy to Clipboard or Download SVG/PNG.
- **Search**: Real-time filtering of the file tree.

**Usage**:
```bash
python main.py
# or via the helper script
./run_researcher.sh
```

### 2. Abstract Analyzer
**Entryfile**: `analyze_abstracts.py`
**Description**: An automation script that processes Markdown abstracts using OpenAI's GPT-4o.
**Functionality**:
- Reads markdown files from `Markdown_Abstracts`.
- Extracts structured data (Summary, Motivation, Methodologies, etc.) based on a strict schema.
- Generates `ANALYSIS_[filename].md` files in the same directory.
**Configuration**: Requires `OPENAI_API_KEY` in `.env`.

**Usage**:
```bash
python analyze_abstracts.py
```

### 3. PDF Converter
**Entryfile**: `convert_pdfs.py`
**Description**: A utility to batch convert PDF documents into Markdown text.
**Functionality**:
- Scans `PDF_Abstracts` directory.
- Uses PyMuPDF to extract text.
- Mirrors the directory structure into `Markdown_Abstracts`.

**Usage**:
```bash
python convert_pdfs.py
```

## Setup
Ensure dependencies are installed:
```bash
pip install -r requirements.txt
```
