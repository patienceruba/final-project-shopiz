import os
import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer

# -----------------------------
# Paths
# -----------------------------
csv_path = os.path.join(os.path.dirname(__file__), "dataset_updated.csv")

if not os.path.exists(csv_path):
    raise FileNotFoundError(f"CSV not found at {csv_path}")

# -----------------------------
# Load dataset
# -----------------------------
df = pd.read_csv(csv_path)

if "question" in df.columns:
    sentences = df["question"].astype(str).tolist()
elif df.columns.size > 0:
    sentences = df.iloc[:, 0].astype(str).tolist()
    print(f"'question' column not found, using first column: {df.columns[0]}")
else:
    raise ValueError("CSV is empty or has no columns")

# -----------------------------
# Load SBERT model (UPDATED)
# -----------------------------
print("Loading SBERT model...")
model = SentenceTransformer("all-MiniLM-L6-v2")

# -----------------------------
# Encode sentences
# -----------------------------
print(f"Encoding {len(sentences)} sentences...")
embeddings = model.encode(
    sentences,
    batch_size=64,
    show_progress_bar=True,
    normalize_embeddings=True
)

# -----------------------------
# Save embeddings
# -----------------------------
embeddings_path = os.path.join(os.path.dirname(__file__), "embeddings.npy")
np.save(embeddings_path, embeddings)

print(f"Saved embeddings: {embeddings.shape} at {embeddings_path}")
