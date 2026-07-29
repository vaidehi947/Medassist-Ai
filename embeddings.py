

import logging
from typing import List, Union
import numpy as np # type: ignore
import config

logger = logging.getLogger(__name__)

# Try importing sentence transformers
SENTENCE_TRANSFORMERS_AVAILABLE = False
st_model_instance = None

try:
    # pyrefly: ignore [missing-import]
    from sentence_transformers import SentenceTransformer # type: ignore
    SENTENCE_TRANSFORMERS_AVAILABLE = True
    logger.info("SentenceTransformers library imported successfully.")
except ImportError:
    logger.warning("SentenceTransformers library not found. Using Gemini Embeddings or hash vector fallback.")

def get_sentence_transformer():
    """Lazily loads the local SentenceTransformer model."""
    global st_model_instance
    if st_model_instance is None and SENTENCE_TRANSFORMERS_AVAILABLE:
        try:
            logger.info("Loading SentenceTransformer model 'all-MiniLM-L6-v2' (approx. 90MB)...")
            st_model_instance = SentenceTransformer('all-MiniLM-L6-v2')
            logger.info("SentenceTransformer model loaded successfully.")
        except Exception as e:
            logger.error(f"Failed to load SentenceTransformer: {e}")
            st_model_instance = None
    return st_model_instance

class EmbeddingService:
    """Service class to generate vector representations of document chunks or queries."""

    @classmethod
    def get_embeddings(cls, texts: List[str], provider: str = None) -> List[List[float]]:
        """
        Generates list of embeddings (list of floats) for a list of texts.
        Auto-detects the provider if not specified.
        """
        if not texts:
            return []
            
        if provider is None:
            provider = "Gemini" if config.GEMINI_API_KEY else "SentenceTransformers"

        logger.info(f"Generating embeddings for {len(texts)} texts using provider: {provider}")

        # 1. Gemini Embeddings
        if provider == "Gemini" and config.GEMINI_API_KEY:
            try:
                # pyrefly: ignore [missing-import]
                import google.generativeai as genai
                result = genai.embed_content(
                    model="models/embedding-001",
                    content=texts,
                    task_type="retrieval_document"
                )
                embeddings = result.get('embedding', [])
                if embeddings:
                    return [list(emb) for emb in embeddings]
            except Exception as e:
                logger.error(f"Gemini embedding failed, falling back: {e}")

        # 2. Sentence Transformers
        if SENTENCE_TRANSFORMERS_AVAILABLE:
            model = get_sentence_transformer()
            if model:
                try:
                    embeddings = model.encode(texts)
                    return [emb.tolist() for emb in embeddings]
                except Exception as e:
                    logger.error(f"SentenceTransformers embedding failed: {e}")

        # 3. Fallback: Hashing Embeddings (deterministic math hash vector)
        logger.warning("Using hashing math fallback for embedding generation.")
        return [cls._generate_hash_embedding(text) for text in texts]

    @classmethod
    def get_embedding(cls, text: str, provider: str = None, is_query: bool = False) -> List[float]:
        """Generates a single embedding vector for a piece of text."""
        # Query task type differs slightly in Gemini API
        if provider is None:
            provider = "Gemini" if config.GEMINI_API_KEY else "SentenceTransformers"

        if provider == "Gemini" and config.GEMINI_API_KEY:
            try:
                # pyrefly: ignore [missing-import]
                import google.generativeai as genai
                task = "retrieval_query" if is_query else "retrieval_document"
                result = genai.embed_content(
                    model="models/embedding-001",
                    content=text,
                    task_type=task
                )
                embedding = result.get('embedding', [])
                if embedding:
                    return list(embedding[0]) if isinstance(embedding[0], (list, np.ndarray)) else list(embedding)
            except Exception as e:
                logger.error(f"Gemini single embedding failed: {e}")

        # Standard bulk generation logic as fallback
        embs = cls.get_embeddings([text], provider)
        if embs:
            return embs[0]
        return cls._generate_hash_embedding(text)

    @staticmethod
    def _generate_hash_embedding(text: str, dimensions: int = 384) -> List[float]:
        """
        Creates a deterministic hash-based unit vector for a given string.
        Ensures search math (like dot product or cosine similarity) is still computable
        in case libraries are unavailable.
        """
        import hashlib
        # Initialize seed based on hash
        sha = hashlib.sha256(text.encode('utf-8')).digest()
        seed = int.from_bytes(sha[:4], byteorder='big')
        
        # Pseudo-random numbers seeded by the string
        rng = np.random.default_rng(seed)
        vector = rng.normal(0, 1, dimensions)
        
        # Normalize to unit vector
        norm = np.linalg.norm(vector)
        if norm > 0:
            vector = vector / norm
            
        return vector.tolist()
