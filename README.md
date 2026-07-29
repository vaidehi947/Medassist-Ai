# MedAssist AI 🏥
### *Your Intelligent Healthcare Information Assistant*

MedAssist AI is a production-grade, Generative AI-powered medical chatbot designed to serve as a comprehensive informational healthcare advisor. Built using **Streamlit** (Frontend), **Python** (Backend), and state-of-the-art LLMs (**Gemini API** & **OpenAI GPT**), the application integrates features like **Retrieval Augmented Generation (RAG)**, namespaced vector database searches (**FAISS**), Optical Character Recognition (**EasyOCR**), browser-based Speech-to-Text/Text-to-Speech (STT/TTS), and rigorous clinical safety guardrails.

---

> [!WARNING]  
> **CRITICAL MEDICAL DISCLAIMER:**  
> MedAssist AI is strictly an informational and educational tool. It **does not diagnose diseases, issue clinical treatments, or replace professional human medical consultations**. All response outputs are appended with standard medical disclaimers. If a user describes life-threatening emergency symptoms, the system immediately locks the AI generation stream and instructs them to contact local emergency services (112/102/911).

---

## 🛠️ Technology Stack
- **Frontend Framework**: Streamlit (with Vanilla CSS UI overrides)
- **Backend Language**: Python 3.10+
- **LLM Integrations**: Gemini API (`google-generativeai`) and OpenAI API (`openai`)
- **RAG Pipeline**: FAISS (`faiss-cpu`) or a custom NumPy vector store index
- **Embeddings**: Gemini text embeddings (`models/embedding-001`) or Sentence Transformers (`all-MiniLM-L6-v2`)
- **OCR Engine**: EasyOCR (PyTorch) or Multimodal LLM Vision API fallbacks
- **Database**: SQLite3 (SQL schema tracking messages, files, feedback logs, queries)
- **Audio Interfaces**: Client-side HTML5 Web Speech API (STT & TTS) + server gTTS backup
- **PDF Generation**: `fpdf2` for stylized PDF summaries and transcript exports

---

## 📐 System Architecture Diagram
```
                     +---------------------------------------+
                     |         Patient Browser Client        |
                     |  (Microphone / Speakers / PDF Upload) |
                     +-------------------+-------------------+
                                         |
                                         | HTTP / WebSockets
                                         v
                     +-------------------+-------------------+
                     |           Streamlit Frontend          |
                     |   (Theme Injections & Speech Widgets) |
                     +-------------------+-------------------+
                                         |
                                         v
                     +-------------------+-------------------+
                     |      Medical Guardrails Validator      |
                     |     (Emergency Keyword Interceptor)   |
                     +-------------------+-------------------+
                               |                   |
                     Safe Path |                   | Emergency Path
                               v                   v
            +------------------+---+      +--------+------------+
            |      RAG Context     |      |  Bypass normal chat |
            |  Retrieval Pipeline  |      |   Emergency Alert  |
            +----------+-----------+      +---------------------+
                       |
        +--------------+--------------+
        |                             |
        v                             v
+-------+--------------+      +-------+--------------+
|   Vector Database    |      |  Generative AI LLM   |
| (FAISS/NumPy index)  |      |  (Gemini or OpenAI)  |
+-------+--------------+      +-------+--------------+
        |                             |
        +--------------+--------------+
                       |
                       v
            +----------+-----------+
            |    SQLite Database   |
            | (Chat Logs & Audits) |
            +----------+-----------+
```

---

## ✨ Primary Features
1. **Clinical Medical Consultation**: Conversational assistant responding in simple, layperson terms.
2. **Retrieval-Augmented Generation (RAG)**: Indexing of textbooks, papers, or guidelines (PDF/DOCX/TXT) to query details with accurate citations.
3. **Medical Report Explanation**: OCR scan readings (blood reports, CBC, urine results) formatted into parameters, biomarker tables, and explanations.
4. **Prescription Decoder**: Decodes drug names, frequency instructions, interactions, and side effects.
5. **Bilingual Speech Support**: Supports English and Hindi queries, speech inputs, and browser text-to-speech outputs.
6. **Safety Guardrails**: Keyword emergency detection that intercepts and alerts users immediately when life-threatening symptoms are typed.
7. **Actionable Patient Feedback**: Option to upvote or downvote responses. Downvotes capture patient critiques directly into database audits.
8. **Admin Panel Analytics**: Multi-KPI analytical dashboard tracing active users, chat trends, common keywords, document uploads, and feedback scores.
9. **Multi-Format Exports**: Downloads logs as formatted PDFs, TXT, or Markdown documents.

---

## 📁 Folder Structure
```
medassist/
│
├── .env                  # Local environment configuration secrets
├── requirements.txt      # Third-party Python dependencies
├── config.py             # Global constants, paths, and guardrail configs
├── database.py           # SQLite connection pools and CRUD execution
├── auth.py               # Password encryption and session controls
├── models.py             # Adapters for Gemini, OpenAI, and Mock engines
├── medical_guardrails.py # Safety keyword scans and disclaimers
├── prompts.py            # Clinical report parameters and instructions
├── ocr.py                # OCR scanner (EasyOCR & Multimodal Vision)
├── report_analyzer.py    # Formatting engine for reports and prescriptions
├── embeddings.py         # Vector generators (Gemini & HuggingFace)
├── vector_store.py       # Namespaced FAISS vector indices
├── rag.py                # Text splitters and RAG query orchestrators
├── speech.py             # Client HTML5 voice engines (STT / TTS)
├── pdf_export.py         # Document builders for PDFs and transcripts
├── utils.py              # Visual CSS design overrides and templates
├── app.py                # Page routes and workspace layout controller
├── verify_setup.py       # Verification test diagnostics script
│
├── database/             # SQLite DB and vector index folders (Auto-generated)
├── uploads/              # Temporary file upload directories (Auto-generated)
├── assets/               # CSS and visual layout assets (Auto-generated)
└── templates/            # HTML widgets (Auto-generated)
```

---

## 🚀 Installation and Setup

### 1. Clone or Move to Workspace
Open your terminal in the workspace directory containing the files:
```bash
cd c:\Users\LENOVO\OneDrive\Desktop\medassist
```

### 2. Configure Virtual Environment (Recommended)
Set up a clean virtual sandbox environment:
```bash
# Create environment
python -m venv venv

# Activate on Windows (PowerShell)
.\venv\Scripts\Activate.ps1
```

### 3. Install Dependencies
Install all package prerequisites:
```bash
pip install -r requirements.txt
```

### 4. Setup Environment Variables
Open the [.env](file:///c:/Users/LENOVO/OneDrive/Desktop/medassist/.env) file and replace placeholder strings with your actual API keys:
```ini
GEMINI_API_KEY="AIzaSyYourActualGeminiKey..."
OPENAI_API_KEY="sk-proj-YourActualOpenAIKey..."
```
*Note: The application will run under **Mock (Demo) Mode** if no API keys are provided.*

---

## 🧪 Running System Verification
Validate database initialization, vector indexing, password encryption, and safety guardrails:
```bash
python verify_setup.py
```
If all diagnostics output `🟢 [PASS]`, the workspace is fully functional.

---

## 🏃 Running the Application
Spin up the local Streamlit development server:
```bash
streamlit run app.py
```
Open the output URL (usually `http://localhost:8501`) in your browser to interact with the application.

---

## 📈 Usage Guide

### 1. Accessing Admin Analytics Dashboard
1. Log in with the default admin account:
   - **Username**: `admin`
   - **Password**: `admin123`
2. Select **📊 Admin Analytics** on the sidebar to view user statistics, query frequencies, and patient critiques.

### 2. General Patient Flow
1. Sign up a new account under the **📝 Create Account** tab.
2. Select **➕ New Chat Session** in the sidebar.
3. Chat naturally. Ask questions about nutrition, exercise, or generic symptoms.
4. Test emergency thresholds: enter *"I think I'm having a heart attack and chest pain"* to trigger immediate guardrail blocks.
5. Index document: Upload a medical guide PDF in the sidebar and click **Index Document**. Search details using chat prompts.
6. Decode lab report: Upload a report image under **Report Analyzer** and select **Analyze Document**. The decoded summary table will be added directly into your chat log.

---

## 🔮 Future Improvements
- **Clinical Term Standardization**: Map report parameters to SNOMED-CT or LOINC definitions.
- **Multilingual TTS Expansion**: Add localized voice synthesizers for Indian regional languages (Telugu, Tamil, Bengali).
- **Appointment Booking Mock**: Seamlessly link critical symptom referrals to mock scheduling forms.
- **OCR Quality Enhancements**: Implement contrast/greyscale pre-processing filters before sending images to OCR readers.

---

## 📄 License
This application is open-sourced under the MIT License.
