
import os
import pathlib
import pymupdf  # PyMuPDF

def convert_pdfs_to_markdown(source_dir, dest_dir):
    source_path = pathlib.Path(source_dir)
    dest_path = pathlib.Path(dest_dir)

    if not source_path.exists():
        print(f"Error: Source directory '{source_dir}' does not exist.")
        return

    print(f"Scanning '{source_dir}' for PDFs...")

    pdf_count = 0
    
    for root, dirs, files in os.walk(source_path):
        # Determine relative path to mirror structure
        rel_path = pathlib.Path(root).relative_to(source_path)
        target_dir = dest_path / rel_path
        
        # Create target directory if it doesn't exist
        if not target_dir.exists():
            target_dir.mkdir(parents=True, exist_ok=True)
            
        for file in files:
            if file.lower().endswith('.pdf'):
                pdf_count += 1
                source_file = pathlib.Path(root) / file
                
                # Construct target filename with .md extension
                target_filename = file.rsplit('.', 1)[0] + ".md"
                target_file = target_dir / target_filename
                
                print(f"Converting: {rel_path / file} -> {rel_path / target_filename}")
                
                try:
                    # Extract text from PDF
                    doc = pymupdf.open(source_file)
                    markdown_content = ""
                    
                    for page in doc:
                        text = page.get_text()
                        markdown_content += text + "\n\n"
                    
                    doc.close()
                    
                    # Write to Markdown file
                    with open(target_file, "w", encoding="utf-8") as f:
                        f.write(markdown_content)
                        
                except Exception as e:
                    print(f"Failed to convert {source_file}: {e}")

    print(f"\nConversion complete. Processed {pdf_count} PDF files.")

if __name__ == "__main__":
    SOURCE_DIR = "Data/PDF_Abstracts"
    DEST_DIR = "Data/Markdown_Abstracts"
    convert_pdfs_to_markdown(SOURCE_DIR, DEST_DIR)
