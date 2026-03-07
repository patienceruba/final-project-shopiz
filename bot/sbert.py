import pandas as pd
import numpy as np
from sentence_transformers import SentenceTransformer
import os
import faiss


class SBERTIndex:
    _model = None
    _embeddings = None
    _index = None
    _sentences = None

    @classmethod
    def initialize(cls):
        if cls._model is None:
            # -----------------------------
            # Load SBERT model (UPDATED)
            # -----------------------------
            cls._model = SentenceTransformer("all-MiniLM-L6-v2")
            print("SBERT model loaded!")

            # -----------------------------
            # Load embeddings
            # -----------------------------
            embeddings_path = os.path.join(
                os.path.dirname(__file__), "embeddings.npy"
            )
            cls._embeddings = np.load(embeddings_path).astype("float32")

            # Normalize embeddings for cosine similarity
            faiss.normalize_L2(cls._embeddings)

            print("Embeddings loaded:", cls._embeddings.shape)

            # -----------------------------
            # Build FAISS index (COSINE)
            # -----------------------------
            dim = cls._embeddings.shape[1]  # should be 384
            cls._index = faiss.IndexFlatIP(dim)
            cls._index.add(cls._embeddings)

            print("FAISS cosine index built!")

            # -----------------------------
            # Load sentences
            # -----------------------------
            csv_path = os.path.join(
                os.path.dirname(__file__), "dataset_updated.csv"
            )
            df = pd.read_csv(csv_path)

            if "instruction" in df.columns:
                cls._sentences = df["instruction"].astype(str).tolist()
            else:
                cls._sentences = df.iloc[:, 0].astype(str).tolist()

            print(
                f"Loaded {len(cls._sentences)} sentences for similarity search."
            )

    @classmethod
    def query(cls, text, top_k=5):
        cls.initialize()

        # Encode & normalize query
        query_emb = cls._model.encode(
            [text],
            normalize_embeddings=True
        ).astype("float32")

        scores, indices = cls._index.search(query_emb, top_k)

        return [
            {
                "text": cls._sentences[i],
                "score": float(scores[0][rank])
            }
            for rank, i in enumerate(indices[0])
        ]
