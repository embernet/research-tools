
import os
import pathlib
import json
from typing import List, Optional, Dict, Tuple
from collections import Counter
from pydantic import BaseModel, Field
from openai import OpenAI
import shutil
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class PaperAnalysis(BaseModel):
    summary_of_file: str = Field(..., description="The name of the file being summarised")
    title: str = Field(..., description="The title of the paper")
    university: str = Field(..., description="The university associated with the paper")
    author: str = Field(..., description="The primary author")
    professors_or_advisors: str = Field(..., description="Professors or advisors mentioned")
    co_authors: str = Field(..., description="List of co-authors")
    abstract: str = Field(..., description="A concise abstract")
    motivation: str = Field(..., description="The motivation behind the research")
    key_questions: List[str] = Field(..., description="Key questions addressed by the paper")
    key_topics: List[str] = Field(..., description="List of key topics")
    tags: List[str] = Field(..., description="Keywords/tags for categorization")
    
    # 1. Systematic Classification
    research_domain: str = Field(..., description="E.g., Healthcare, HCI, Ethics, Robotics")
    methodology: str = Field(..., description="E.g., Qualitative, Quantitative, Experimental, System Design, Literature Review")
    paradigm: str = Field(..., description="Appropriate subdivision e.g. for AI: LLMs, RL, Symbolic AI")
    
    # 2. Theoretical Lineage & Context
    primary_gap: str = Field(..., description="The specific void in current research this paper addresses")
    foundational_theories: List[str] = Field(..., description="Core theories or frameworks built upon")
    key_intellectual_ancestry: List[str] = Field(..., description="Significant cited authors or foundational papers")
    
    # 3. Relational Connectors
    interdisciplinary_links: List[str] = Field(..., description="Fields outside of the research domain drawn from")
    alignment_contradiction: str = Field(..., description="Does this work support a prevailing trend or challenge assumptions?")
    
    # 4. Analytical Metrics
    future_frontier: str = Field(..., description="Specific 'Next Step' proposed for the field")
    industry_impact_areas: List[str] = Field(..., description="Major industry areas that could be impacted")

def analyze_abstracts(source_dir, dest_dir):
    source_path = pathlib.Path(source_dir)
    dest_path = pathlib.Path(dest_dir)
    
    if not source_path.exists():
        print(f"Error: Source directory '{source_dir}' does not exist.")
        return

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("Error: OPENAI_API_KEY environment variable not set.")
        print("Please check your .env file.")
        return

    client = OpenAI(api_key=api_key)
    
    print(f"Analyzing abstracts in '{source_dir}' -> '{dest_dir}'...")

    # Data structures for Index
    global_tags = Counter()
    folder_data = {} # path -> { 'files': [(name, title, tags)], 'tags': Counter }

    for root, dirs, files in os.walk(source_path):
        # Determine relative path and target directory
        rel_path = pathlib.Path(root).relative_to(source_path)
        target_dir = dest_path / rel_path
        
        if not target_dir.exists():
            target_dir.mkdir(parents=True, exist_ok=True)

        current_folder_key = str(rel_path)
        if current_folder_key not in folder_data:
             folder_data[current_folder_key] = {'files': [], 'tags': Counter()}

        for file in files:
            if file.lower().endswith('.md') and not file.startswith('ANALYSIS_'):
                source_file = pathlib.Path(root) / file
                
                # Construct target filename
                target_filename = f"ANALYSIS_{file}"
                target_file = target_dir / target_filename
                
                print(f"Analyzing: {rel_path / file}...")
                
                try:
                    with open(source_file, "r", encoding="utf-8") as f:
                        content = f.read()
                        
                    if not content.strip():
                        print(f"Skipping empty file: {file}")
                        continue

                    completion = client.chat.completions.create(
                        model="gpt-4o",
                        messages=[
                            {"role": "system", "content": "You are a helpful research assistant. Analyze the provided academic abstract/paper text and extract structured information, strictly following the schema."},
                            {"role": "user", "content": f"Analyze this text:\n\n{content}"}
                        ],
                        functions=[{
                            "name": "analyze_paper",
                            "description": "Extracts structured data from a research paper abstract",
                            "parameters": PaperAnalysis.model_json_schema()
                        }],
                        function_call={"name": "analyze_paper"}
                    )
                    
                    function_args = json.loads(completion.choices[0].message.function_call.arguments)
                    analysis = PaperAnalysis(**function_args)
                    
                    # Update Index Data
                    normalized_tags = [t.lower() for t in analysis.tags]
                    global_tags.update(normalized_tags)
                    folder_data[current_folder_key]['tags'].update(normalized_tags)
                    folder_data[current_folder_key]['files'].append((target_filename, analysis.title, normalized_tags))

                    # Format as Markdown
                    markdown_output = f"""# Analysis: {analysis.title}

**File Summarised**: {analysis.summary_of_file}

**University**: {analysis.university}
**Author**: {analysis.author}
**Advisors**: {analysis.professors_or_advisors}
**Co-Authors**: {analysis.co_authors}

## Abstract
{analysis.abstract}

## Motivation
{analysis.motivation}

## Key Questions
{chr(10).join([f'- {q}' for q in analysis.key_questions])}

## Key Topics
{chr(10).join([f'- {t}' for t in analysis.key_topics])}

## Systematic Classification
- **Domain**: {analysis.research_domain}
- **Methodology**: {analysis.methodology}
- **Paradigm**: {analysis.paradigm}

## Theoretical Lineage & Context
- **Primary Gap**: {analysis.primary_gap}
- **Foundational Theories**: {', '.join(analysis.foundational_theories)}
- **Key Intellectual Ancestry**: {', '.join(analysis.key_intellectual_ancestry)}

## Relational Connectors
- **Interdisciplinary Links**: {', '.join(analysis.interdisciplinary_links)}
- **Alignment/Contradiction**: {analysis.alignment_contradiction}

## Analytical Metrics
- **Future Frontier**: {analysis.future_frontier}
- **Industry Impact Areas**: {', '.join(analysis.industry_impact_areas)}

## Tags
{', '.join([f'`{t}`' for t in analysis.tags])}
"""
                    
                    with open(target_file, "w", encoding="utf-8") as f:
                        f.write(markdown_output)
                        
                except Exception as e:
                    print(f"Failed to analyze {source_file}: {e}")

    # Generate Index
    print("\nGenerating Index...")
    index_path = dest_path / "index.md"
    
    with open(index_path, 'w') as f:
        f.write("# Research Analysis Index\n\n")
        
        # Section 1: Global Tags
        f.write("## All Tags\n")
        sorted_global = sorted(global_tags.items(), key=lambda x: x[1], reverse=True)
        for tag, count in sorted_global:
            f.write(f"- {tag} ({count})\n")
        f.write("\n")
        
        # Section 2: Folders
        sorted_folders = sorted(folder_data.keys())
        for folder in sorted_folders:
            data = folder_data[folder]
            if not data['files']:
                continue
                
            display_folder = folder if folder != "." else "Root"
            f.write(f"## {display_folder}\n\n")
            
            # Local Tags
            f.write("### Top Tags in Folder\n")
            sorted_local = sorted(data['tags'].items(), key=lambda x: x[1], reverse=True)
            f.write(", ".join([f"{t} ({c})" for t, c in sorted_local]))
            f.write("\n\n")
            
            # Files
            f.write("### Files\n")
            for filename, title, _ in data['files']:
                path_prefix = f"{folder}/" if folder != "." else ""
                f.write(f"- [{title}]({path_prefix}{filename})\n")
            f.write("\n")

if __name__ == "__main__":
    SOURCE_DIR = Path("Data/Markdown_Abstracts")
    OUTPUT_DIR = Path("Data/Analysis")
    analyze_abstracts(SOURCE_DIR, OUTPUT_DIR)
