import re
import nltk
from nltk.corpus import stopwords
from wordcloud import WordCloud
import matplotlib.pyplot as plt
from typing import Dict, List, Tuple
from pathlib import Path

# Ensure stopwords are downloaded
try:
    nltk.data.find('corpora/stopwords')
except LookupError:
    nltk.download('stopwords')

def clean_text(text: str) -> str:
    """
    Cleans the text by removing special characters and converting to lowercase.
    """
    # Remove special characters and digits, keep only words
    text = re.sub(r'[^a-zA-Z\s]', '', text)
    return text.lower()

def get_word_frequencies(text: str, extra_stop_words: List[str] = None) -> Dict[str, int]:
    """
    Calculates word frequencies after removing stop words.
    """
    text = clean_text(text)
    words = text.split()
    
    stop_words = set(stopwords.words('english'))
    # Add common research/academic stop words if needed
    custom_stops = {'et', 'al', 'fig', 'figure', 'table', 'doi', 'https', 'http', 'www', 'com'} 
    stop_words.update(custom_stops)
    
    if extra_stop_words:
        stop_words.update([w.lower() for w in extra_stop_words])
    
    filtered_words = [word for word in words if word not in stop_words and len(word) > 2]
    
    freq_dist = nltk.FreqDist(filtered_words)
    return dict(freq_dist.most_common(50)) # Return top 50 

def generate_word_cloud(frequencies: Dict[str, int], output_path: Path, width: int = 800, height: int = 400) -> str:
    """
    Generates a word cloud image from frequencies and saves it to output_path.
    Returns the absolute path to the saved image.
    """
    # Create word cloud
    wc = WordCloud(
        width=width, 
        height=height, 
        background_color='white',
        max_words=100,
        contour_width=3, 
        contour_color='steelblue',
        relative_scaling=1
    )
    
    wc.generate_from_frequencies(frequencies)
    
    # Save to file
    if output_path.suffix.lower() == '.svg':
        with open(output_path, 'w') as f:
            f.write(wc.to_svg(embed_font=True))
    else:
        wc.to_file(str(output_path))
    
    return str(output_path)
