"""
vector_store.py
Vector database interface for MedAssist AI.
Supports FAISS with a pure-NumPy Cosine Similarity fallback.
Stores and retrieves document chunks based on semantic similarity, namespaced by chat session.
"""

import os
import pickle
import logging
from typing import List, Dict, Any, Tuple
import numpy as np
import config

logger = logging.getLogger(__name__)

# Try to import FAISS
FAISS_AVAILABLE = False
try:
    # pyrefly: ignore [missing-import]
    import faiss
    FAISS_AVAILABLE = True
    logger.info("FAISS library imported successfully.")
except ImportError:
    logger.warning("FAISS library not found. Falling back to Numpy-based Vector Store.")


class NumPyVectorStore:
    """A lightweight, fully functional cosine-similarity vector store using NumPy."""
    def __init__(self, dimension: int = 384):
        self.dimension = dimension
        self.embeddings: List[np.ndarray] = []
        self.metadata: List[Dict[str, Any]] = []

    def add_vectors(self, vectors: List[List[float]], metadata: List[Dict[str, Any]]):
        """Adds a list of embeddings and their corresponding text metadata."""
        for vec, meta in zip(vectors, metadata):
            arr = np.array(vec, dtype=np.float32)
            # Normalize vector for faster cosine similarity via dot product
            norm = np.linalg.norm(arr)
            if norm > 0:
                arr = arr / norm
            self.embeddings.append(arr)
            self.metadata.append(meta)

    def search(self, query_vector: List[float], k: int = 4) -> List[Tuple[Dict[str, Any], float]]:
        """Performs Cosine Similarity search using dot product on normalized vectors."""
        if not self.embeddings:
            return []

        q_arr = np.array(query_vector, dtype=np.float32)
        q_norm = np.linalg.norm(q_arr)
        if q_norm > 0:
            q_arr = q_arr / q_norm

        # Stack embeddings matrix
        matrix = np.vstack(self.embeddings) # shape: (num_elements, dimension)
        
        # Dot product of matrix with query vector (all vectors normalized, so result is Cosine Similarity)
        similarities = np.dot(matrix, q_arr)
        
        # Get top-k indices
        top_k_indices = np.argsort(similarities)[::-1][:k]
        
        results = []
        for idx in top_k_indices:
            results.append((self.metadata[idx], float(similarities[idx])))
            
        return results

    def save(self, filepath: str):
        """Saves the index data as a pickle file."""
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, 'wb') as f:
            pickle.dump({
                'embeddings': self.embeddings,
                'metadata': self.metadata,
                'dimension': self.dimension
            }, f)

    def load(self, filepath: str):
        """Loads index data from a pickle file."""
        if not os.path.exists(filepath):
            return
        with open(filepath, 'rb') as f:
            data = pickle.load(f)
            self.embeddings = data.get('embeddings', [])
            self.metadata = data.get('metadata', [])
            self.dimension = data.get('dimension', 384)


class MedicalVectorStore:
    """
    High-level Vector database manager.
    Encapsulates FAISS (or NumPy fallback) and separates indexes by chat_id session.
    """
    def __init__(self, chat_id: str):
        self.chat_id = chat_id
        self.index_dir = config.DATABASE_DIR / "vectors"
        self.index_dir.mkdir(exist_ok=True)
        
        # Files where index is saved
        self.faiss_file = str(self.index_dir / f"index_{chat_id}.faiss")
        self.meta_file = str(self.index_dir / f"meta_{chat_id}.pkl")
        self.numpy_file = str(self.index_dir / f"numpy_{chat_id}.pkl")
        
        # Initialize internal stores
        self.numpy_store = NumPyVectorStore()
        self.faiss_index = None
        self.faiss_metadata: List[Dict[str, Any]] = []
        
        self.load_index()

    def add_documents(self, embeddings: List[List[float]], metadata: List[Dict[str, Any]]):
        """Indexes document chunks along with their metadata."""
        if not embeddings:
            return

        dimension = len(embeddings[0])

        if FAISS_AVAILABLE:
            try:
                # Initialize FAISS IndexIDMap (allows mapping arbitrary metadata indices)
                emb_arr = np.array(embeddings, dtype=np.float32)
                
                if self.faiss_index is None:
                    # IndexFlatIP uses Inner Product (Cosine Similarity if normalized)
                    # Normalize vectors
                    faiss.normalize_L2(emb_arr)
                    base_index = faiss.IndexFlatIP(dimension)
                    self.faiss_index = faiss.IndexIDMap(base_index)
                else:
                    faiss.normalize_L2(emb_arr)

                # Generate IDs starting from current metadata size
                start_id = len(self.faiss_metadata)
                ids = np.arange(start_id, start_id + len(embeddings), dtype=np.int64)
                
                self.faiss_index.add_with_ids(emb_arr, ids)
                self.faiss_metadata.extend(metadata)
                self.save_index()
                return
            except Exception as e:
                logger.error(f"FAISS add failed, falling back to NumPy store: {e}")

        # Numpy Fallback
        self.numpy_store.dimension = dimension
        self.numpy_store.add_vectors(embeddings, metadata)
        self.save_index()

    def similarity_search(self, query_embedding: List[float], k: int = 4) -> List[Dict[str, Any]]:
        """Semantic retrieval of document contexts matching query embedding."""
        if FAISS_AVAILABLE and self.faiss_index is not None:
            try:
                q_arr = np.array([query_embedding], dtype=np.float32)
                faiss.normalize_L2(q_arr)
                
                # Search: scores represent cosine similarities (inner product of normalized vectors)
                scores, indices = self.faiss_index.search(q_arr, k)
                
                results = []
                for score, idx in zip(scores[0], indices[0]):
                    if idx != -1 and idx < len(self.faiss_metadata):
                        meta = self.faiss_metadata[idx].copy()
                        meta['score'] = float(score)
                        results.append(meta)
                return results
            except Exception as e:
                logger.error(f"FAISS search failed, falling back to NumPy: {e}")

        # NumPy fallback search
        numpy_results = self.numpy_store.search(query_embedding, k)
        results = []
        for meta, score in numpy_results:
            m = meta.copy()
            m['score'] = score
            results.append(m)
        return results

    def save_index(self):
        """Saves current index state to disk."""
        if FAISS_AVAILABLE and self.faiss_index is not None:
            try:
                faiss.write_index(self.faiss_index, self.faiss_file)
                with open(self.meta_file, 'wb') as f:
                    pickle.dump(self.faiss_metadata, f)
                return
            except Exception as e:
                logger.error(f"Error saving FAISS index: {e}")

        # Save NumPy store
        self.numpy_store.save(self.numpy_file)

    def load_index(self):
        """Loads index from disk if it exists."""
        if FAISS_AVAILABLE and os.path.exists(self.faiss_file) and os.path.exists(self.meta_file):
            try:
                self.faiss_index = faiss.read_index(self.faiss_file)
                with open(self.meta_file, 'rb') as f:
                    self.faiss_metadata = pickle.load(f)
                return
            except Exception as e:
                logger.error(f"Error loading FAISS index: {e}")

        # Load NumPy store
        if os.path.exists(self.numpy_file):
            self.numpy_store.load(self.numpy_file)
            
    def clear_index(self):
        """Wipes the index files and resets the local stores."""
        self.numpy_store = NumPyVectorStore()
        self.faiss_index = None
        self.faiss_metadata = []
        
        for file in [self.faiss_file, self.meta_file, self.numpy_file]:
            if os.path.exists(file):
                try:
                    os.remove(file)
                except Exception as e:
                    logger.error(f"Failed to remove vector store file {file}: {e}")
        logger.info(f"Vector store cleared for chat session {self.chat_id}.")
