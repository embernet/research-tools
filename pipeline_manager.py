
import os
import sys
from pathlib import Path
from datetime import datetime
import json

# Import local libs
sys.path.append(str(Path(__file__).parent))
import database_lib
import convert_pdfs
import analyze_abstracts
import settings

from openai import OpenAI

def initialize():
    database_lib.init_db()
    scan_filesystem()

def scan_filesystem():
    """
    Walks Papers, Markdown, Analysis folders to sync DB.
    """
    print("Scanning filesystem...")
    
    pdf_root = settings.PAPERS_PATH
    md_root = settings.MARKDOWN_PATH
    analysis_root = settings.ANALYSIS_PATH
    
    if not pdf_root.exists():
        return

    # 1. Walk PDFs (Source of Truth)
    for root, dirs, files in os.walk(pdf_root):
        for file in files:
            if file.lower().endswith(".pdf"):
                abs_path = Path(root) / file
                rel_path = abs_path.relative_to(settings.DATA_DIR)
                rel_base_path = abs_path.relative_to(pdf_root)
                
                # Check for MD and Analysis counterparts
                # Logic: Same relative path structure
                
                md_candidate = md_root / rel_base_path.parent / (file.rsplit('.', 1)[0] + ".md")
                analysis_candidate = analysis_root / rel_base_path.parent / f"ANALYSIS_{file.rsplit('.', 1)[0]}.md"
                
                updates = {}
                if md_candidate.exists():
                    updates["md_path"] = str(md_candidate.relative_to(settings.DATA_DIR))
                    updates["status"] = "CONVERTED"
                
                if analysis_candidate.exists():
                    updates["analysis_path"] = str(analysis_candidate.relative_to(settings.DATA_DIR))
                    updates["status"] = "ANALYZED"
                    
                # Upsert
                database_lib.upsert_document(str(rel_path), updates)

def run_analysis_pipeline(doc_id):
    """
    Runs the full pipeline for a doc:
    1. PDF -> MD
    2. MD -> Analysis
    3. Update DB
    """
    doc = database_lib.get_document(doc_id)
    if not doc:
        return {"error": "Document not found"}
    
    # Paths (Absolute)
    pdf_path = settings.DATA_DIR / doc['pdf_path']
    
    # Determine targets
    # doc['pdf_path'] is relative to DATA_DIR (e.g. Papers/Path/To/File.pdf)
    # We want relative to Papers root to mirror structure
    try:
        rel_base = Path(doc['pdf_path']).relative_to(settings.PAPERS_DIR_NAME)
    except ValueError:
        # Fallback if path doesn't start with Papers (old data?)
        print(f"Error: Path {doc['pdf_path']} does not start with {settings.PAPERS_DIR_NAME}")
        return {"error": "Invalid path structure"}
    
    md_target = settings.MARKDOWN_PATH / rel_base.parent / (pdf_path.stem + ".md")
    analysis_target = settings.ANALYSIS_PATH / rel_base.parent / f"ANALYSIS_{pdf_path.stem}.md"
    
    # Ensure dirs
    md_target.parent.mkdir(parents=True, exist_ok=True)
    analysis_target.parent.mkdir(parents=True, exist_ok=True)
    
    # 1. Convert
    if not md_target.exists():
        print(f"Converting {pdf_path}...")
        success = convert_pdfs.convert_single_pdf(pdf_path, md_target)
        if not success:
             return {"error": "Conversion failed"}
        database_lib.update_document_by_id(doc_id, {"md_path": str(md_target.relative_to(settings.DATA_DIR)), "status": "CONVERTED"})
    
    # 2. Analyze
    client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
    print(f"Analyzing {md_target}...")
    
    try:
        analysis = analyze_abstracts.analyze_single_file(md_target, analysis_target, client)
    except Exception as e:
        return {"error": str(e)}
    
    if analysis:
        # 3. Update DB with Metadata
        updates = {
            "analysis_path": str(analysis_target.relative_to(settings.DATA_DIR)),
            "status": "ANALYZED",
            "last_analyzed": datetime.now().isoformat(),
            
            # Metadata
            "title": analysis.title,
            "author": analysis.author,
            "university": analysis.university,
            "date": getattr(analysis, 'display_date', ""),
            "collaborators": [c.strip() for c in analysis.co_authors.split(",") if c.strip()],
            "supervisors": [s.strip() for s in analysis.professors_or_advisors.split(",") if s.strip()],
            "tags": analysis.tags,
            "notes": f"Analysis complete." # or append
            # "ai_keywords" already in tags?
        }
        database_lib.update_document_by_id(doc_id, updates)
        return {"status": "success", "doc_id": doc_id}
    else:
        return {"error": "Analysis failed"}

def run_all_pending():
    """
    Finds documents that are not ANALYZED and runs them.
    """
    initialize() # Scan first
    docs = database_lib.get_all_documents()
    count = 0
    for doc in docs:
        if doc['status'] != "ANALYZED":
            print(f"Auto-running analysis for {doc['pdf_path']}...")
            run_analysis_pipeline(doc['id'])
            count += 1
    return count

def search_content(query):
    """
    Searches the Markdown files for the query.
    """
    md_root = settings.MARKDOWN_PATH
    matched_paths = []
    
    if not md_root.exists():
        return []
        
    # Walk
    for root, dirs, files in os.walk(md_root):
        for file in files:
            if file.endswith(".md"):
                path = Path(root) / file
                try:
                    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                        if query.lower() in f.read().lower():
                            # Found match.
                            # We need to map this back to the Document in DB.
                            # Standardize path:
                            rel_to_md = path.relative_to(md_root)
                            matched_paths.append(str(rel_to_md))
                except:
                    pass
    return matched_paths

def get_status_overview():
    """
    Returns a dict with:
    - total_files_on_disk
    - total_in_db
    - new_files (list of paths on disk not in DB)
    - pending_files (list of dicts from DB with status != ANALYZED)
    """
    # 1. Get DB State
    all_docs = database_lib.get_all_documents()
    db_paths = set(d['pdf_path'] for d in all_docs)
    pending = [d for d in all_docs if d.get('status') != 'ANALYZED']
    
    # 2. Walk Disk
    pdf_root = settings.PAPERS_PATH
    disk_files = []
    
    if pdf_root.exists():
        for root, dirs, files in os.walk(pdf_root):
            for file in files:
                if file.lower().endswith(".pdf"):
                    path = Path(root) / file
                    try:
                        rel = path.relative_to(settings.DATA_DIR)
                        disk_files.append(str(rel))
                    except ValueError:
                        pass
                        
    # 3. Compare
    disk_set = set(disk_files)
    new_files = list(disk_set - db_paths)
    
    return {
        "total_files_on_disk": len(disk_files),
        "total_in_db": len(all_docs),
        "new_files": sorted(new_files),
        "pending_files": pending
    }
