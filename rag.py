"""
rag.py
Retrieval Augmented Generation (RAG) orchestration for MedAssist AI.
Manages document text extraction (PDF, DOCX, TXT), recursive character chunking,
vector store uploading, and similarity context generation for LLM ingestion.
"""

import os
import logging
from typing import List, Dict, Any
# Try importing document parser libraries
FITZ_AVAILABLE = False
try:
    # pyrefly: ignore [missing-import]
    import fitz # PyMuPDF
    FITZ_AVAILABLE = True
except ImportError:
    pass

PDFPLUMBER_AVAILABLE = False
try:
    # pyrefly: ignore [missing-import]
    import pdfplumber
    PDFPLUMBER_AVAILABLE = True
except ImportError:
    pass

DOCX_AVAILABLE = False
try:
    # pyrefly: ignore [missing-import]
    import docx
    DOCX_AVAILABLE = True
except ImportError:
    pass

import config
from embeddings import EmbeddingService
from vector_store import MedicalVectorStore

logger = logging.getLogger(__name__)

# Log warnings if libraries are missing
if not FITZ_AVAILABLE:
    logger.warning("PyMuPDF (fitz) is not installed. PDF parsing will fall back to pdfplumber or mock.")
if not PDFPLUMBER_AVAILABLE:
    logger.warning("pdfplumber is not installed. PDF parsing fallbacks will be limited.")
if not DOCX_AVAILABLE:
    logger.warning("python-docx is not installed. DOCX parsing will be unavailable.")

# --- DOCUMENT TEXT EXTRACTORS ---

def extract_text_from_pdf(file_path: str) -> List[Dict[str, Any]]:
    """
    Extracts text page-by-page from a PDF file using PyMuPDF (fitz)
    with a fallback to pdfplumber if fitz fails or returns blank text.
    Returns a list of dicts: [{'page': page_num, 'text': text_content}].
    """
    pages_text = []
    
    # 1. Attempt using PyMuPDF (fitz) - Fast & lightweight
    try:
        logger.info(f"Extracting PDF text via PyMuPDF: {file_path}")
        doc = fitz.open(file_path)
        for i, page in enumerate(doc):
            text = page.get_text()
            if text.strip():
                pages_text.append({
                    "page": i + 1,
                    "text": text.strip()
                })
        doc.close()
    except Exception as e:
        logger.error(f"PyMuPDF text extraction failed: {e}. Trying pdfplumber...")
        pages_text = []

    # 2. Fallback to pdfplumber if fitz failed or returned no text
    if not pages_text:
        try:
            logger.info(f"Extracting PDF text via pdfplumber fallback: {file_path}")
            with pdfplumber.open(file_path) as pdf:
                for i, page in enumerate(pdf.pages):
                    text = page.extract_text()
                    if text and text.strip():
                        pages_text.append({
                            "page": i + 1,
                            "text": text.strip()
                        })
        except Exception as e:
            logger.error(f"pdfplumber text extraction failed: {e}")
            
    return pages_text


def extract_text_from_docx(file_path: str) -> List[Dict[str, Any]]:
    """Extracts text paragraph-by-paragraph from DOCX files."""
    pages_text = []
    try:
        logger.info(f"Extracting DOCX text: {file_path}")
        doc = docx.Document(file_path)
        full_text = []
        for i, para in enumerate(doc.paragraphs):
            if para.text.strip():
                full_text.append(para.text.strip())
                
        # Since docx has no strict physical pages like PDF, we chunk it into virtual pages of ~3000 chars
        docx_text = "\n".join(full_text)
        virtual_page_size = 3000
        virtual_pages = [docx_text[i:i+virtual_page_size] for i in range(0, len(docx_text), virtual_page_size)]
        
        for idx, text in enumerate(virtual_pages):
            pages_text.append({
                "page": idx + 1,
                "text": text
            })
    except Exception as e:
        logger.error(f"DOCX text extraction failed: {e}")
    return pages_text


def extract_text_from_txt(file_path: str) -> List[Dict[str, Any]]:
    """Extracts text from UTF-8 text files."""
    pages_text = []
    try:
        logger.info(f"Extracting TXT text: {file_path}")
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
            
        # Segment TXT into virtual pages of ~3000 chars
        virtual_page_size = 3000
        virtual_pages = [content[i:i+virtual_page_size] for i in range(0, len(content), virtual_page_size)]
        
        for idx, text in enumerate(virtual_pages):
            pages_text.append({
                "page": idx + 1,
                "text": text
            })
    except Exception as e:
        logger.error(f"TXT text extraction failed: {e}")
    return pages_text

# --- TEXT CHUNKING ENGINE ---

def chunk_text(pages_text: List[Dict[str, Any]], filename: str, chunk_size: int = 1000, chunk_overlap: int = 200) -> List[Dict[str, Any]]:
    """
    Splits text from pages into overlapping chunks.
    Injects metadata (filename, page number, chunk index) into each chunk.
    """
    chunks = []
    
    for page_data in pages_text:
        page_num = page_data["page"]
        text = page_data["text"]
        
        if not text:
            continue
            
        start = 0
        chunk_idx = 0
        
        while start < len(text):
            # Create end index based on chunk size
            end = start + chunk_size
            
            # If we aren't at the end of the text, try to split at a logical boundary (like a space or newline)
            if end < len(text):
                # Look backward up to 100 chars for a space or newline
                boundary = text.rfind(" ", end - 100, end)
                if boundary != -1:
                    end = boundary
            
            chunk_content = text[start:end].strip()
            
            if len(chunk_content) > 50: # Avoid saving tiny, meaningless chunks
                chunks.append({
                    "text": chunk_content,
                    "metadata": {
                        "source": filename,
                        "page": page_num,
                        "chunk_index": chunk_idx
                    }
                })
                chunk_idx += 1
                
            start = end - chunk_overlap
            
            # Prevent infinite loops in case overlap matches size or indexing issues
            if start >= end:
                start = end
                
    return chunks

# --- PIPELINE ORCHESTRATOR ---

def process_and_index_file(chat_id: str, file_path: str, filename: str, file_type: str) -> bool:
    """
    Complete indexing pipeline:
    Extract text -> Split into chunks -> Compute embeddings -> Save in Session Vector DB.
    """
    logger.info(f"RAG Pipeline trigger. File: {filename}, Type: {file_type}, Chat Session: {chat_id}")
    
    # 1. Extract raw page-text lists
    file_type_lower = file_type.lower()
    if file_type_lower == "pdf":
        pages_text = extract_text_from_pdf(file_path)
    elif file_type_lower in ["docx", "doc"]:
        pages_text = extract_text_from_docx(file_path)
    elif file_type_lower in ["txt", "md"]:
        pages_text = extract_text_from_txt(file_path)
    else:
        logger.warning(f"Unsupported file format for direct RAG pipeline: {file_type}")
        return False
        
    if not pages_text:
        logger.error("No text could be extracted from the uploaded document.")
        return False
        
    # 2. Slice text into chunks
    chunks = chunk_text(pages_text, filename)
    if not chunks:
        logger.warning("No readable text chunks generated after chunking filter.")
        return False
        
    logger.info(f"Generated {len(chunks)} text chunks for indexing.")
    
    # 3. Separate text and metadata lists
    texts = [c["text"] for c in chunks]
    metadata = [c["metadata"] for c in chunks]
    
    # 4. Generate Embeddings
    try:
        embeddings = EmbeddingService.get_embeddings(texts)
    except Exception as e:
        logger.error(f"Failed to generate embeddings during document ingestion: {e}")
        return False
        
    # 5. Insert into Namespaced Vector DB
    try:
        v_store = MedicalVectorStore(chat_id)
        v_store.add_documents(embeddings, metadata)
        logger.info(f"Document {filename} indexed successfully in session {chat_id} vector store.")
        return True
    except Exception as e:
        logger.error(f"Failed to save document chunks into vector database: {e}")
        return False


def retrieve_context(chat_id: str, query: str, k: int = 4) -> str:
    """
    Performs query embedding, queries the session-specific vector index,
    and formats the retrieved documents as a clinical context block for prompt injection.
    """
    if not query or len(query.strip()) < 3:
        return ""

    logger.info(f"Retrieving RAG context for chat {chat_id} query: '{query}'")
    
    try:
        # Generate query embedding
        query_emb = EmbeddingService.get_embedding(query, is_query=True)
        
        # Load Vector Store
        v_store = MedicalVectorStore(chat_id)
        
        # Semantic search
        matches = v_store.similarity_search(query_emb, k=k)
        
        if not matches:
            logger.info("No matching RAG context found in vector store.")
            return ""
            
        # Format context string
        context_blocks = []
        for i, match in enumerate(matches):
            source = match.get("source", "Unknown Doc")
            page = match.get("page", "Unknown Page")
            text = match.get("text", "")
            score = match.get("score", 0.0)
            
            logger.info(f"Match {i+1}: Source: {source}, Page: {page}, Sim Score: {score:.4f}")
            
            # Format block
            block = f"[Context Source: {source} (Page {page}, Similarity: {score:.2%})]\nContent:\n{text}"
            context_blocks.append(block)
            
        return "\n\n---\n\n".join(context_blocks)
        
    except Exception as e:
        logger.error(f"Error during RAG context retrieval: {e}")
        return ""
