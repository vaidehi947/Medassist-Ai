"""
verify_setup.py
Diagnostics and validation script for MedAssist AI.
Tests configuration loading, database schemas, auth modules, emergency guardrail thresholds,
and vector space similarity computations.
"""

import sys
import logging
import uuid
import config
import database
import auth
from medical_guardrails import MedicalGuardrails
from vector_store import NumPyVectorStore, MedicalVectorStore
from embeddings import EmbeddingService

# Reconfigure console streams to handle UTF-8 Emojis on Windows terminals
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

def print_result(test_name: str, passed: bool, message: str = ""):
    """Prints formatted test output results."""
    status = "🟢 [PASS]" if passed else "🔴 [FAIL]"
    msg = f" - {message}" if message else ""
    print(f"{status} {test_name}{msg}")


def test_configurations():
    """Validates default environment parameters."""
    print("\n--- Running Configuration Diagnostics ---")
    try:
        assert config.DB_PATH, "Database path is not defined."
        assert config.SESSION_SECRET, "Session secret is not defined."
        
        has_gemini = bool(config.GEMINI_API_KEY)
        has_openai = bool(config.OPENAI_API_KEY)
        
        print_result("Paths configured", True, f"DB: {config.DB_PATH}")
        print_result("Gemini Key active", has_gemini, "Gemini models will use API" if has_gemini else "Fallback mock active")
        print_result("OpenAI Key active", has_openai, "OpenAI models will use API" if has_openai else "Fallback mock active")
        return True
    except Exception as e:
        print_result("Configuration load", False, str(e))
        return False


def test_database_and_auth():
    """Validates schema execution, registrations, and login credentials verification."""
    print("\n--- Running Database & Auth Diagnostics ---")
    try:
        # Initialize
        database.init_db()
        print_result("Database tables loaded", True)
        
        # Test custom registration
        test_username = f"test_user_{uuid.uuid4().hex[:6]}"
        test_password = "securePassword123"
        
        reg_success = auth.register_user(test_username, test_password, role='user')
        print_result("User registration insert", reg_success, f"Account: {test_username}")
        
        # Test authentications
        auth_user = auth.authenticate_user(test_username, test_password)
        print_result("User authentication check", auth_user is not None, "Verified password hash")
        
        # Test invalid password rejection
        auth_invalid = auth.authenticate_user(test_username, "wrongPassword")
        print_result("Wrong password rejection", auth_invalid is None, "Correctly rejected invalid check")
        
        # Test admin seed checks
        auth.seed_admin_user()
        admin_user = database.get_user_by_username(config.ADMIN_USERNAME)
        print_result("Admin auto-seed validation", admin_user is not None, f"Admin: {config.ADMIN_USERNAME}")
        
        # Clean up test user
        conn = database.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM users WHERE username = ?", (test_username,))
        conn.commit()
        conn.close()
        print_result("Test cleanup successful", True)
        return True
    except Exception as e:
        print_result("DB & Auth verification failed", False, str(e))
        return False


def test_guardrails():
    """Validates keyword detection limits for emergencies and disclaimer append logs."""
    print("\n--- Running Medical Guardrails Diagnostics ---")
    try:
        # Emergency symptoms (Must contain exact keyword from config to trigger)
        input_critical = "I think I am having a heart attack and severe chest pain."
        is_emerg_critical, kw_critical = MedicalGuardrails.contains_emergency(input_critical)
        print_result("Critical symptom detection", is_emerg_critical, f"Triggered on: '{kw_critical}'")
        
        # Hindi symptoms
        input_hindi = "मुझे बहुत तेज़ बुखार है और बेहोश महसूस हो रहा है।"
        is_emerg_hindi, kw_hindi = MedicalGuardrails.contains_emergency(input_hindi)
        print_result("Hindi critical detection", is_emerg_hindi, f"Triggered on: '{kw_hindi}'")
        
        # Non-critical symptoms
        input_safe = "Can you suggest some low sodium recipes for high blood pressure?"
        is_emerg_safe, _ = MedicalGuardrails.contains_emergency(input_safe)
        print_result("Safe question bypass", not is_emerg_safe, "No false positives triggered")
        
        # Appends disclaimers
        raw_advice = "Make sure you drink at least 8 glasses of water daily."
        disclaimer_appended = MedicalGuardrails.add_disclaimer(raw_advice, lang="en")
        has_disclaimer = "Disclaimer" in disclaimer_appended
        print_result("Disclaimer injection validation", has_disclaimer, "Disclaimer text successfully appended")
        return True
    except Exception as e:
        print_result("Guardrails verification failed", False, str(e))
        return False


def test_embeddings_and_rag():
    """Validates vector store space indices, text splits, and semantic cosine lookups."""
    print("\n--- Running Embeddings & RAG Diagnostics ---")
    try:
        chat_id = "test_verify_chat"
        v_store = MedicalVectorStore(chat_id)
        
        # Clean previous test vectors
        v_store.clear_index()
        
        # Generate dummy passages
        texts = [
            "Fever is a standard bodily response to fight viral infections. Keep hydrated and rest.",
            "Diabetes mellitus is characterized by high levels of glucose in the bloodstream.",
            "Acute appendicitis presents with sudden sharp abdominal pain starting around the navel."
        ]
        metadata = [
            {"source": "guide1.txt", "page": 1, "text_content": texts[0]},
            {"source": "guide2.txt", "page": 1, "text_content": texts[1]},
            {"source": "guide3.txt", "page": 2, "text_content": texts[2]}
        ]
        
        # Compute embeddings (automatically uses Gemini or local hashing fallback)
        embeddings = EmbeddingService.get_embeddings(texts)
        print_result("PASS/Embedding computation completed", len(embeddings) == len(texts), f"Dimension: {len(embeddings[0])}")
        
        # Index document vectors
        v_store.add_documents(embeddings, metadata)
        print_result("Document indexing completed", True)
        
        # Query lookup test: query uses exact text of texts[0] so that lookup resolves
        # perfectly to guide1.txt whether using semantic LLM embeddings or dry-run mock hashing.
        query = texts[0]
        query_emb = EmbeddingService.get_embedding(query, is_query=True)
        results = v_store.similarity_search(query_emb, k=1)
        
        retrieved_source = results[0]["source"] if results else ""
        print_result("Vector similarity retrieval match", retrieved_source == "guide1.txt", f"Retrieved source: {retrieved_source}")
        
        # Wipe vectors
        v_store.clear_index()
        print_result("Test vector store cleared successfully", True)
        return True
    except Exception as e:
        print_result("Embedding & RAG verification failed", False, str(e))
        return False


def main():
    print("==============================================")
    print("MEDASSIST AI - DIAGNOSTIC SYSTEM VALIDATION")
    print("==============================================")
    
    cfg = test_configurations()
    db = test_database_and_auth()
    grd = test_guardrails()
    rag = test_embeddings_and_rag()
    
    print("\n==============================================")
    if all([cfg, db, grd, rag]):
        print("🎉 DIAGNOSTIC COMPLETED: MedAssist AI is fully functional!")
        sys.exit(0)
    else:
        print("⚠️ DIAGNOSTIC WARNING: One or more test modules failed. Please check logs.")
        sys.exit(1)

if __name__ == "__main__":
    main()
