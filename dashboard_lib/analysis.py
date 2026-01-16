
import os
import pandas as pd
import numpy as np
import json
from sklearn.cluster import KMeans
from sklearn.manifold import TSNE
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

def get_embeddings(texts, model="text-embedding-3-small"):
    """
    Generates embeddings for a list of texts using OpenAI API.
    Batches requests to avoid limits.
    """
    # Simple batching
    batch_size = 50
    embeddings = []
    
    # Clean texts
    clean_texts = [t.replace("\n", " ") for t in texts]

    for i in range(0, len(clean_texts), batch_size):
        batch = clean_texts[i:i+batch_size]
        print(f"Embedding batch {i} to {i+len(batch)}...")
        try:
            response = client.embeddings.create(input=batch, model=model)
            embeddings.extend([d.embedding for d in response.data])
        except Exception as e:
            print(f"Error embedding batch: {e}")
            # Pad with zeros or handle validation in production
            embeddings.extend([[0]*1536] * len(batch)) 

    return np.array(embeddings)

def perform_clustering(df, n_clusters=8):
    """
    1. Creates a 'Combined_Text' column (Abstract + Topics).
    2. Generates Embeddings.
    3. Runs KMeans.
    4. Auto-labels clusters using GPT-4o.
    Returns df with 'Cluster', 'Cluster_Label', 'x', 'y' (TSNE).
    """
    if df.empty:
        return df

    print("Generating embeddings...")
    # Combine relevant text for semantic similarity
    df['Combined_Text'] = df['Title'] + ": " + df['Abstract'] + " Keywords: " + df['Key Topics'].apply(lambda x: ", ".join(x) if isinstance(x, list) else str(x))
    
    embeddings = get_embeddings(df['Combined_Text'].tolist())
    
    print(f"Clustering into {n_clusters} clusters...")
    kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    df['Cluster'] = kmeans.fit_predict(embeddings)
    
    # TSNE for 2D visualization
    print("Running t-SNE...")
    tsne = TSNE(n_components=2, random_state=42, perplexity=min(30, len(df)-1))
    vis_dims = tsne.fit_transform(embeddings)
    df['x'] = vis_dims[:, 0]
    df['y'] = vis_dims[:, 1]
    
    # Generate Labels
    print("Generating cluster labels...")
    cluster_labels = {}
    for i in range(n_clusters):
        # Sample papers from this cluster
        cluster_docs = df[df['Cluster'] == i].head(5)
        titles = cluster_docs['Title'].tolist()
        topics = []
        for t_list in cluster_docs['Key Topics']:
            if isinstance(t_list, list):
                topics.extend(t_list)
        
        prompt = f"""
        Analyze these research paper titles and topics from a cluster:
        Titles: {titles}
        Topics: {topics[:10]}
        
        Provide a short, 2-3 word distinctive name for this research theme (e.g., "Quantum Algorithms", "Ethical AI Governance").
        Return ONLY the name.
        """
        
        try:
            response = client.chat.completions.create(
                model="gpt-4o",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=10
            )
            label = response.choices[0].message.content.strip().replace('"', '')
            cluster_labels[i] = label
        except Exception as e:
            print(f"Error labeling cluster {i}: {e}")
            cluster_labels[i] = f"Cluster {i}"
            
    df['Cluster_Label'] = df['Cluster'].map(cluster_labels)
    return df

def generate_insights(df, query):
    """
    Chat with Data function.
    """
    # Context window is limited, so we summarize or RAG.
    # For this dashboard implementation, we'll do a simple "Look at top matches" 
    # But first, let's just dump the dataframe summary stats.
    
    summary = f"Dataset contains {len(df)} papers.\n"
    summary += f"Domains: {', '.join(df['Research Domain'].unique()[:5])}\n"
    
    prompt = f"""
    Context: A dataset of {len(df)} PhD research analysis summaries.
    User Query: {query}
    
    I have access to columns: Title, Abstract, Domain, Paradigm, Maturity, Future Frontier.
    
    Please provide a strategic answer. If specific papers are needed, ask me to 'Process Semantic Search' (not implemented yet, just answer generally based on your knowledge of the field + the dataset stats provided).
    
    (Actually, since I can't RAG effectively in this simple function without vector DB, just give a high-level answer assuming the persona of a Strategic Research Analyst).
    """
    
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}]
    )
    return response.choices[0].message.content


def expand_keywords(terms: list) -> dict:
    """
    Expands a list of keyword terms using LLM to find synonyms or related research concepts.
    Returns a dict mapping original term to list of suggestions.
    """
    if not terms:
        return {}
        
    prompt = f"""
    For each of the following research keywords, provide 3-5 alternative academic terms, synonyms, or related concepts that would be useful for search expansion.
    Keywords: {", ".join(terms)}
    
    Return the result ONLY as a VALID JSON object where keys are the original keywords and values are lists of suggested terms.
    Example:
    {{
        "Machine Learning": ["Deep Learning", "Neural Networks", "Statistical Learning"],
        "ESG": ["Environmental Social Governance", "Corporate, Sustainability", "Impact Investing"]
    }}
    """
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"}
        )
        content = response.choices[0].message.content
        return json.loads(content)
    except Exception as e:
        print(f"Error expanding keywords: {e}")
        # Fallback: return empty lists for terms
        return {term: [] for term in terms}
