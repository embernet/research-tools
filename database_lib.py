
import sqlite3
import json
import os
from pathlib import Path
from datetime import datetime

# Adjust to be relative to the file location or passed in via config
# Assuming this lib is in research-tools/ and Data/ is a sibling
DB_PATH = Path(__file__).parent.parent / "Data" / "research.db"
DATA_DIR = Path(__file__).parent.parent / "Data"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # Documents Table
    c.execute('''
    CREATE TABLE IF NOT EXISTS documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_hash TEXT,
        pdf_path TEXT UNIQUE,  -- Relative to Data/
        md_path TEXT,          -- Relative to Data/
        analysis_path TEXT,    -- Relative to Data/
        title TEXT,
        author TEXT,
        university TEXT,
        date TEXT,
        collaborators TEXT, -- JSON list
        supervisors TEXT,   -- JSON list
        notes TEXT,
        tags TEXT,          -- JSON list
        ai_keywords TEXT,   -- JSON list
        bucket TEXT DEFAULT 'inbox',
        is_favorite BOOLEAN DEFAULT 0,
        status TEXT DEFAULT 'NEW',
        last_analyzed DATETIME,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # Buckets Table - Custom buckets (system buckets like 'inbox', 'bin' handled in code)
    c.execute('''
    CREATE TABLE IF NOT EXISTS buckets (
        name TEXT PRIMARY KEY,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Migration: Check for is_favorite column
    try:
        c.execute("SELECT is_favorite FROM documents LIMIT 1")
    except sqlite3.OperationalError:
        print("Migrating: Adding is_favorite column to documents table")
        c.execute("ALTER TABLE documents ADD COLUMN is_favorite BOOLEAN DEFAULT 0")

    conn.commit()
    conn.close()

def get_connection():
    return sqlite3.connect(DB_PATH)

def dict_factory(cursor, row):
    d = {}
    for idx, col in enumerate(cursor.description):
        d[col[0]] = row[idx]
    return d

# --- Sync Logic ---

def scan_and_sync_documents():
    """
    Scans the Data directory for PDFs and adds them to the DB if not present.
    """
    print(f"Scanning {DATA_DIR} for documents...")
    if not DATA_DIR.exists():
        print(f"Data directory {DATA_DIR} does not exist.")
        return

    conn = get_connection()
    c = conn.cursor()
    
    # Get existing paths
    c.execute("SELECT pdf_path FROM documents")
    existing_paths = set(row[0] for row in c.fetchall())
    
    new_docs = []
    
    papers_dir = DATA_DIR / "Papers"
    if not papers_dir.exists():
        print(f"Papers directory {papers_dir} does not exist. creating...")
        papers_dir.mkdir(exist_ok=True)
        
    for root, dirs, files in os.walk(papers_dir):
        # Skip hidden folders
        if '.gemini' in root or '__pycache__' in root:
            continue
            
        for file in files:
            if file.lower().endswith('.pdf'):
                abs_path = Path(root) / file
                try:
                    # Keep path relative to DATA_DIR so main.py can serve it
                    rel_path = str(abs_path.relative_to(DATA_DIR))
                except ValueError:
                    continue 
                
                if rel_path not in existing_paths:
                    # Found new file
                    # Try to find associated Analysis file
                    # Logic matches main.py: Analysis/SubPath/ANALYSIS_Stem.md
                    
                    # Construct potential analysis path
                    # Structure: Data/Folder/File.pdf -> Data/Analysis/Folder/ANALYSIS_File.md
                    # But root is Data/Folder. relative is Folder/File.pdf
                    
                    stem = abs_path.stem
                    # If file is at Data/A/B.pdf, rel_path is A/B.pdf. parts=('A', 'B.pdf')
                    # Analysis at Data/Analysis/A/ANALYSIS_B.md
                    
                    rel_parts = Path(rel_path).parent.parts
                    analysis_rel = Path("Analysis") / Path(*rel_parts) / f"ANALYSIS_{stem}.md"
                    analysis_abs = DATA_DIR / analysis_rel
                    
                    analysis_db_path = str(analysis_rel) if analysis_abs.exists() else None
                    
                    new_docs.append((
                        rel_path,
                        file, # use filename as initial title
                        analysis_db_path
                    ))

    if new_docs:
        print(f"Found {len(new_docs)} new documents.")
        c.executemany('''
            INSERT INTO documents (pdf_path, title, analysis_path, bucket) 
            VALUES (?, ?, ?, 'inbox')
        ''', new_docs)
        conn.commit()
    
    conn.close()


# --- Document Access ---

def get_all_documents(bucket_filter=None):
    conn = get_connection()
    conn.row_factory = dict_factory
    c = conn.cursor()
    
    query = "SELECT * FROM documents"
    params = []
    
    if bucket_filter:
        if bucket_filter == 'favorites':
            query += " WHERE is_favorite = 1 AND bucket != 'bin'"
        elif bucket_filter == 'all':
             query += " WHERE bucket != 'bin'"
        elif bucket_filter == 'bin':
             query += " WHERE bucket = 'bin'"
        elif bucket_filter == 'inbox':
             # Inbox should exclude favorites and bin
             query += " WHERE bucket = 'inbox' AND is_favorite = 0"
        else:
            query += " WHERE bucket = ?"
            params.append(bucket_filter)
            
    query += " ORDER BY created_at DESC"
    
    c.execute(query, params)
    rows = c.fetchall()
    conn.close()
    
    return _parse_json_fields(rows)

def get_document(doc_id):
    conn = get_connection()
    conn.row_factory = dict_factory
    c = conn.cursor()
    c.execute("SELECT * FROM documents WHERE id = ?", (doc_id,))
    row = c.fetchone()
    conn.close()
    
    if row:
        return _parse_json_fields([row])[0]
    return None

def _parse_json_fields(rows):
    for row in rows:
        for col in ['collaborators', 'supervisors', 'tags', 'ai_keywords']:
            if row.get(col):
                try:
                    row[col] = json.loads(row[col])
                except:
                    row[col] = []
            else:
                row[col] = []
    return rows

def upsert_document(pdf_path, updates):
    """
    Creates or updates a document by PDF Path.
    """
    conn = get_connection()
    c = conn.cursor()
    
    # Check if exists
    c.execute("SELECT id FROM documents WHERE pdf_path = ?", (pdf_path,))
    row = c.fetchone()
    
    # Serialize specific fields
    serialized_updates = {}
    for k, v in updates.items():
        if k in ['collaborators', 'supervisors', 'tags', 'ai_keywords']:
            if not isinstance(v, str):
                serialized_updates[k] = json.dumps(v)
            else:
                serialized_updates[k] = v
        else:
            serialized_updates[k] = v

    if row:
        # Update
        doc_id = row[0]
        set_clause = ", ".join([f"{k} = ?" for k in serialized_updates.keys()])
        values = list(serialized_updates.values())
        values.append(doc_id)
        c.execute(f"UPDATE documents SET {set_clause} WHERE id = ?", values)
    else:
        # Insert
        keys = list(serialized_updates.keys())
        keys.append('pdf_path')
        placeholders = ",".join(["?" for _ in keys])
        values = list(serialized_updates.values())
        values.append(pdf_path)
        
        columns = ", ".join(keys)
        c.execute(f"INSERT INTO documents ({columns}) VALUES ({placeholders})", values)
        doc_id = c.lastrowid
        
    conn.commit()
    conn.close()
    return doc_id

def update_document_by_id(doc_id, updates):
    conn = get_connection()
    c = conn.cursor()
    
    serialized_updates = {}
    for k, v in updates.items():
        if k in ['collaborators', 'supervisors', 'tags', 'ai_keywords']:
            if not isinstance(v, str):
                serialized_updates[k] = json.dumps(v)
            else:
                serialized_updates[k] = v
        else:
            serialized_updates[k] = v
            
    set_clause = ", ".join([f"{k} = ?" for k in serialized_updates.keys()])
    values = list(serialized_updates.values())
    values.append(doc_id)

    c.execute(f"UPDATE documents SET {set_clause} WHERE id = ?", values)
    conn.commit()
    conn.close()
    
def toggle_favorite(doc_id, is_fav):
    conn = get_connection()
    c = conn.cursor()
    
    # Check current bucket if we are favoriting
    updates = {'is_favorite': is_fav}
    
    if is_fav:
        c.execute("SELECT bucket FROM documents WHERE id = ?", (doc_id,))
        row = c.fetchone()
        if row and row[0] == 'bin':
             updates['bucket'] = 'inbox'
             
    conn.close() # update_document_by_id opens its own connection, so close this one
    
    update_document_by_id(doc_id, updates)

def move_document_to_bucket(doc_id, bucket_name):
    # If bucket is 'bin', we just set bucket='bin'. 
    # Logic: moving to bin removes from other buckets.
    
    updates = {'bucket': bucket_name}
    if bucket_name == 'bin':
        updates['is_favorite'] = False 
        
    update_document_by_id(doc_id, updates)

def move_bucket_contents(source_bucket, target_bucket):
    """
    Moves all documents from source_bucket to target_bucket.
    """
    conn = get_connection()
    c = conn.cursor()
    
    updates = "bucket = ?"
    params = [target_bucket, source_bucket]
    
    # If moving to bin, also remove favorite status
    if target_bucket == 'bin':
        updates += ", is_favorite = 0"
        
    c.execute(f"UPDATE documents SET {updates} WHERE bucket = ?", params)
    conn.commit()
    conn.close()

# --- Bucket Management ---

def get_custom_buckets():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT name FROM buckets ORDER BY name")
    rows = c.fetchall()
    conn.close()
    return [r[0] for r in rows]

def create_bucket(name):
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("INSERT INTO buckets (name) VALUES (?)", (name,))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def get_bucket_counts():
    conn = get_connection()
    c = conn.cursor()
    
    counts = {
        "all": 0,
        "inbox": 0,
        "favorites": 0,
        "bin": 0,
        "custom": {}
    }
    
    try:
        # 1. All Papers (excluding bin)
        c.execute("SELECT COUNT(*) FROM documents WHERE bucket != 'bin'")
        counts["all"] = c.fetchone()[0]
        
        # 2. Inbox (bucket='inbox' AND is_favorite=0)
        c.execute("SELECT COUNT(*) FROM documents WHERE bucket = 'inbox' AND is_favorite = 0")
        counts["inbox"] = c.fetchone()[0]
        
        # 3. Favorites (is_favorite=1 AND bucket!='bin')
        c.execute("SELECT COUNT(*) FROM documents WHERE is_favorite = 1 AND bucket != 'bin'")
        counts["favorites"] = c.fetchone()[0]
        
        # 4. Bin
        c.execute("SELECT COUNT(*) FROM documents WHERE bucket = 'bin'")
        counts["bin"] = c.fetchone()[0]
        
        # 5. Custom Buckets
        c.execute("SELECT bucket, COUNT(*) FROM documents WHERE bucket NOT IN ('inbox', 'bin') GROUP BY bucket")
        rows = c.fetchall()
        for bucket, count in rows:
            counts["custom"][bucket] = count
            
    except Exception as e:
        print(f"Error getting bucket counts: {e}")
        
    conn.close()
    return counts

def delete_bucket(name):
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM buckets WHERE name = ?", (name,))
    # Move documents in this bucket to inbox
    c.execute("UPDATE documents SET bucket = 'inbox' WHERE bucket = ?", (name,))
    conn.commit()
    conn.close()

def search_documents(query, scopes):
    if not query:
        return []
        
    conn = get_connection()
    c = conn.cursor()
    
    conditions = []
    params = []
    
    term = f"%{query}%"
    
    if 'filename' in scopes:
        conditions.append("pdf_path LIKE ?")
        params.append(term)
        
    if 'path' in scopes:
        conditions.append("pdf_path LIKE ?")
        params.append(term)
        
    if 'metadata' in scopes:
        for field in ['title', 'author', 'university', 'notes', 'tags', 'ai_keywords', 'collaborators', 'supervisors']:
            conditions.append(f"{field} LIKE ?")
            params.append(term)
    
    if not conditions:
        return []
        
    sql = "SELECT id FROM documents WHERE " + " OR ".join(conditions)
    c.execute(sql, params)
    rows = c.fetchall()
    conn.close()
    
    return [r[0] for r in rows]
