
import plotly.express as px
import plotly.graph_objects as go
import networkx as nx
import pandas as pd
import numpy as np
import textwrap

def plot_investment_matrix(df):
    """
    Bubble Chart Matrix:
    X: Application Maturity (1-5)
    Y: Research Domain
    Size: Fixed (bubbles)
    Color: Paradigm
    """
    if df.empty:
        return go.Figure()

    # Wrap Scatter Labels
    # Use a helper to wrap long domain names
    df['Domain_Wrapped'] = df['Research Domain'].apply(
        lambda x: "<br>".join(textwrap.wrap(str(x), width=30))
    )

    # Add jitter to maturity to avoid heavy overlap
    # Maturity is typically integer 1-5, but we want to show them spread out in the "cell".
    df['Maturity_Jitter'] = df['Application Maturity'] + np.random.uniform(-0.2, 0.2, size=len(df))
    
    # Calculate dynamic height based on number of domains
    n_domains = len(df['Research Domain'].unique())
    height = max(600, n_domains * 50)

    fig = px.scatter(
        df, 
        x="Maturity_Jitter", 
        y="Domain_Wrapped",
        size=[15]*len(df), # Larger bubbles
        color="Paradigm",
        hover_data=["Title", "Future Frontier", "Application Maturity"],
        title="Investment Readiness Matrix (Maturity x Domain)",
        labels={"Maturity_Jitter": "Maturity Stage", "Domain_Wrapped": "Research Domain", "Paradigm": "Paradigm"},
        height=height
    )
    
    # X-Axis: 0 to 5 with labels
    tick_vals = [0, 1, 2, 3, 4, 5]
    tick_text = [
        "0: Unknown", 
        "1: Basic<br>Research", 
        "2: Proof of<br>Concept", 
        "3: Prototype<br>(Alpha)", 
        "4: Pilot<br>(Beta)", 
        "5: Production<br>Ready"
    ]

    fig.update_layout(
        xaxis=dict(
            tickmode='array',
            tickvals=tick_vals,
            ticktext=tick_text,
            range=[-0.5, 5.5],
            showgrid=True,
            zeroline=False,
            gridwidth=1,
            gridcolor='rgba(0,0,0,0.1)'
        ),
        yaxis=dict(
            automargin=True,
            showgrid=True,
            gridwidth=1,
            gridcolor='rgba(0,0,0,0.1)',
            type='category' # Ensure categorical
        ),
        margin=dict(l=20, r=20, t=60, b=60),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )
    
    # Add Visual Bands / Grid
    # Vertical lines separating stages
    for x in [0.5, 1.5, 2.5, 3.5, 4.5]:
        fig.add_vline(x=x, line_width=1, line_color="rgba(0,0,0,0.1)", line_dash="solid")
    
    # Highlight "Investment Ready" Zone (e.g. 4 and 5)
    fig.add_vrect(
        x0=3.5, x1=5.5, 
        fillcolor="green", opacity=0.05, 
        layer="below", line_width=0,
        annotation_text="Investment Target", annotation_position="top right"
    )

    return fig

def plot_network_graph(df):
    """
    Nodes: Research Domains (or Specific Topics)
    Edges: Shared Methodologies or Foundational Theories
    """
    if df.empty:
        return go.Figure()

    G = nx.Graph()
    
    # Create simple linkage: Papers linked to Domain. 
    # Or Domain linked to Domain via shared theories.
    # Let's do Topic Co-occurrence if many topics, or Domain connectivity.
    
    # Let's create a graph of Domains connected by shared Foundational Theories
    domains = df['Research Domain'].unique()
    for d in domains:
        G.add_node(d, size=len(df[df['Research Domain']==d]), type='Domain')
        
    # Edges
    # Iterate papers, link their domain to their theories? No, that makes a bipartite graph.
    # Let's link Domain A to Domain B if they share a Theory.
    
    # Build dictionary of Theory -> List of Domains
    theory_map = {}
    for idx, row in df.iterrows():
        dom = row['Research Domain']
        theories = row.get('Foundational Theories', [])
        if isinstance(theories, list):
            for t in theories:
                if t not in theory_map:
                    theory_map[t] = set()
                theory_map[t].add(dom)
                
    for theory, doms in theory_map.items():
        dom_list = list(doms)
        for i in range(len(dom_list)):
            for j in range(i+1, len(dom_list)):
                d1 = dom_list[i]
                d2 = dom_list[j]
                if G.has_edge(d1, d2):
                    G[d1][d2]['weight'] += 1
                else:
                    G.add_edge(d1, d2, weight=1)

    # Spring Layout
    pos = nx.spring_layout(G, seed=42)
    
    edge_x = []
    edge_y = []
    for edge in G.edges():
        x0, y0 = pos[edge[0]]
        x1, y1 = pos[edge[1]]
        edge_x.extend([x0, x1, None])
        edge_y.extend([y0, y1, None])
    
    edge_trace = go.Scatter(
        x=edge_x, y=edge_y,
        line=dict(width=0.5, color='#888'),
        hoverinfo='none',
        mode='lines')

    node_x = []
    node_y = []
    node_text = []
    node_size = []
    
    for node in G.nodes():
        x, y = pos[node]
        node_x.append(x)
        node_y.append(y)
        count = G.nodes[node].get('size', 5)
        node_text.append(f"{node} ({count} papers)")
        node_size.append(min(50, count * 2 + 10))

    node_trace = go.Scatter(
        x=node_x, y=node_y,
        mode='markers+text',
        text=[n[:15] for n in G.nodes()], # Short label
        textposition="top center",
        hovertext=node_text,
        marker=dict(
            showscale=True,
            colorscale='YlGnBu',
            size=node_size,
            color=node_size,
            line_width=2))

    fig = go.Figure(data=[edge_trace, node_trace],
             layout=go.Layout(
                title='Research Intersection Map (Domains linked by Shared Theories)',
                showlegend=False,
                hovermode='closest',
                margin=dict(b=20,l=5,r=5,t=40),
                xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                yaxis=dict(showgrid=False, zeroline=False, showticklabels=False))
                )
    return fig

def plot_sankey(df):
    """
    Flow: Domain -> Paradigm -> Industry Impact
    """
    if df.empty:
        return go.Figure()
        
    # Aggregate counts
    # Source: Domain, Target: Paradigm
    # Source: Paradigm, Target: Industry
    
    # We need indices for all labels
    all_domains = list(df['Research Domain'].unique())
    all_paradigms = list(df['Paradigm'].unique())
    
    # Flatten Industry list
    all_industries = set()
    for items in df['Industry Impact Areas']:
        if isinstance(items, list):
            for i in items:
                all_industries.add(i)
    all_industries = list(all_industries)
    
    labels = all_domains + all_paradigms + all_industries
    label_map = {l: i for i, l in enumerate(labels)}
    
    sources = []
    targets = []
    values = []
    
    # Link Domain -> Paradigm
    grouped1 = df.groupby(['Research Domain', 'Paradigm']).size().reset_index(name='count')
    for _, row in grouped1.iterrows():
        if row['Research Domain'] in label_map and row['Paradigm'] in label_map:
            sources.append(label_map[row['Research Domain']])
            targets.append(label_map[row['Paradigm']])
            values.append(row['count'])
            
    # Link Paradigm -> Industry
    # This is trickier because Industry is a list. Need to explode.
    df_exploded = df.explode('Industry Impact Areas')
    grouped2 = df_exploded.groupby(['Paradigm', 'Industry Impact Areas']).size().reset_index(name='count')
    for _, row in grouped2.iterrows():
        p = row['Paradigm']
        i = row['Industry Impact Areas']
        if p in label_map and i in label_map:
            sources.append(label_map[p])
            targets.append(label_map[i])
            values.append(row['count'])
            
    fig = go.Figure(data=[go.Sankey(
        node = dict(
          pad = 15,
          thickness = 20,
          line = dict(color = "black", width = 0.5),
          label = labels,
          color = "blue"
        ),
        link = dict(
          source = sources,
          target = targets,
          value = values
      ))])
      
    fig.update_layout(title_text="Research Flow: Domain -> Paradigm -> Impact", height=800)
    return fig

def plot_radar_maturity(df):
    """
    Radar chart of average metrics by Domain
    """
    if df.empty:
        return go.Figure()
        
    # Group by Domain
    metrics = df.groupby('Research Domain')[['Application Maturity']].mean().reset_index()
    
    # Normalize or just plot raw 1-5
    categories = metrics['Research Domain'].tolist()
    
    fig = go.Figure()
    
    fig.add_trace(go.Scatterpolar(
          r=metrics['Application Maturity'],
          theta=categories,
          fill='toself',
          name='Avg Maturity'
    ))
    
    fig.update_layout(
      polar=dict(
        radialaxis=dict(
          visible=True,
          range=[0, 5]
        )),
      title="Metrics by Research Domain"
    )
    return fig

def plot_interactive_wordcloud(df):
    """
    Simulated Word Cloud using Plotly (so it's clickable).
    Uses random positions but sized by frequency.
    """
    if df.empty:
        return go.Figure()

    # Aggregate Tag Counts
    all_tags = []
    for tags in df['Key Topics']:
        if isinstance(tags, list):
            all_tags.extend(tags)
        else:
            all_tags.append(str(tags))
    
    # Also include specific 'Tags' column if exists
    if 'Tags' in df.columns:
         for tags in df['Tags']:
            if isinstance(tags, list):
                all_tags.extend(tags)
            elif isinstance(tags, str):
                all_tags.append(tags)

    from collections import Counter
    tag_counts = Counter(all_tags)
    
    # Top 50 tags
    top_tags = tag_counts.most_common(50)
    
    words = [t[0] for t in top_tags]
    freqs = [t[1] for t in top_tags]
    
    # Assign random positions (simple word cloud)
    # A true packing algorithm is complex, so we just scatter them.
    x_pos = np.random.uniform(0, 100, len(words))
    y_pos = np.random.uniform(0, 100, len(words))
    
    # Create Figure
    fig = go.Figure(go.Scatter(
        x=x_pos,
        y=y_pos,
        mode='text',
        text=words,
        hovertext=[f"Count: {f}" for f in freqs],
        textfont=dict(
            size=[max(10, f * 1.5) for f in freqs], # Scale font by freq
            color=[f for f in freqs] # Color by freq
        )
    ))
    
    fig.update_layout(
        title="Topic Cloud (Click to Filter)",
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        hovermode='closest',
        height=500
    )
    
    return fig

def plot_treemap(df, column, title="Treemap"):
    """
    Treemap for a categorical column (e.g. Paradigm, Research Domain).
    Sizes box by count.
    """
    if df.empty:
        return go.Figure()
        
    # Aggregate
    if column == 'Tags': # Special case for list
        all_tags = []
        for tags in df['Key Topics']: # Fallback if Tags missing
            if isinstance(tags, list): all_tags.extend(tags)
        
        from collections import Counter
        counts = Counter(all_tags).most_common(30)
        labels = [c[0] for c in counts]
        values = [c[1] for c in counts]
        parents = ["All"] * len(labels)
        labels.insert(0, "All")
        parents.insert(0, "")
        values.insert(0, 0)
        
        fig = go.Figure(go.Treemap(
            labels=labels,
            parents=parents,
            values=values,
            textinfo="label+value"
        ))
    else:
        # Standard Column
        counts = df[column].value_counts().reset_index()
        counts.columns = [column, 'Count']
        
        fig = px.treemap(
            counts, 
            path=[px.Constant("All"), column], 
            values='Count',
            title=title
        )
        
    fig.update_layout(margin = dict(t=50, l=25, r=25, b=25))
    return fig

