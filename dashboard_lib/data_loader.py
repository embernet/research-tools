
import os
import re
import pandas as pd
from pathlib import Path

def parse_analysis_file(file_path):
    """
    Parses a single ANALYSIS_*.md file and extracts structured fields.
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    data = {
        "File Path": str(file_path),
        "File Name": file_path.name
    }

    # Helper regex function
    def extract_field(pattern, default="Unknown", multiline=False):
        if multiline:
            flags = re.MULTILINE | re.DOTALL
        else:
            flags = re.MULTILINE
            
        match = re.search(pattern, content, flags)
        if match:
            return match.group(1).strip()
        return default

    # Metadata
    data["Title"] = extract_field(r"^# Analysis:[ \t]*(.+)$")
    data["University"] = extract_field(r"^\*\*University\*\*:[ \t]*(.+)$")
    data["Author"] = extract_field(r"^\*\*Author\*\*:[ \t]*(.+)$")
    data["Advisors"] = extract_field(r"^\*\*Advisors\*\*:[ \t]*(.*)$", default="")
    
    # Try to extract year from File Summarised line
    summary_line = extract_field(r"^\*\*File Summarised\*\*:[ \t]*(.+)$")
    year_match = re.search(r"in (\d{4})", summary_line)
    data["Year"] = int(year_match.group(1)) if year_match else 2025 # Default to current/future if not found

    
    # Sections (Lazy match until the next header)
    data["Abstract"] = extract_field(r"^## Abstract\s*\n(.*?)\n##", multiline=True)
    data["Motivation"] = extract_field(r"^## Motivation\s*\n(.*?)\n##", multiline=True)
    
    # Lists
    questions_block = extract_field(r"^## Key Questions\s*\n(.*?)\n##", multiline=True)
    data["Key Questions"] = [q.replace("- ", "").strip() for q in questions_block.split("\n") if q.strip().startswith("-")]
    
    topics_block = extract_field(r"^## Key Topics\s*\n(.*?)\n##", multiline=True)
    data["Key Topics"] = [t.replace("- ", "").strip() for t in topics_block.split("\n") if t.strip().startswith("-")]

    # Systematic Classification
    data["Research Domain"] = extract_field(r"^\s*-\s*\*\*Domain\*\*:[ \t]*(.+)$")
    data["Methodology"] = extract_field(r"^\s*-\s*\*\*Methodology\*\*:[ \t]*(.+)$")
    data["Paradigm"] = extract_field(r"^\s*-\s*\*\*Paradigm\*\*:[ \t]*(.+)$")

    # Foundational Theories & Lineage
    data["Primary Gap"] = extract_field(r"^\s*-\s*\*\*Primary Gap\*\*:[ \t]*(.+)$")
    data["Foundational Theories"] = [t.strip() for t in extract_field(r"^\s*-\s*\*\*Foundational Theories\*\*:[ \t]*(.+)$").split(",") if t.strip()]
    
    # Metrics
    
    maturity = extract_field(r"^\s*-\s*\*\*Application Maturity\*\*:[ \t]*(\d+)")
    data["Application Maturity"] = int(maturity) if maturity.isdigit() else 0

    data["Future Frontier"] = extract_field(r"^\s*-\s*\*\*Future Frontier\*\*:[ \t]*(.+)$")
    data["Industry Impact Areas"] = [i.strip() for i in extract_field(r"^\s*-\s*\*\*Industry Impact Areas\*\*:[ \t]*(.+)$").split(",") if i.strip()]

    # Relational
    data["Alignment"] = extract_field(r"^\s*-\s*\*\*Alignment/Contradiction\*\*:[ \t]*(.+)$")

    return data

def load_data(root_dir="Data/Analysis"):
    """
    Recursively finds and parses all ANALYSIS_*.md files.
    Returns a Pandas DataFrame.
    """
    all_data = []
    root_path = Path(root_dir).resolve()
    
    if not root_path.exists():
        print(f"Warning: {root_path} does not exist.")
        return pd.DataFrame()

    for root, dirs, files in os.walk(root_path):
        for file in files:
            if file.startswith("ANALYSIS_") and file.endswith(".md"):
                file_path = Path(root) / file
                try:
                    parsed = parse_analysis_file(file_path)
                    
                    # Add Folder Category if relevant (e.g. "Machine Learning")
                    # Assuming structure: Markdown_Abstracts/<Category>/ANALYSIS_...
                    relative_path = file_path.relative_to(root_path)
                    if len(relative_path.parts) > 1:
                        parsed["Category"] = relative_path.parts[0]
                    else:
                        parsed["Category"] = "Uncategorized"

                    all_data.append(parsed)
                except Exception as e:
                    print(f"Error parsing {file}: {e}")

    return pd.DataFrame(all_data)

if __name__ == "__main__":
    # Test run
    df = load_data()
    print(f"Loaded {len(df)} records.")
    if not df.empty:
        print(df.head(1).T)
