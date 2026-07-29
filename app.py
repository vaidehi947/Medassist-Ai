"""
app.py
MedAssist AI - Main Entry Point.
Streamlit application that manages layout routing, authentication screen,
sidebar widgets, report uploads, settings toggles, and the admin dashboard.
"""

from models import LLMService
import os
import uuid
import streamlit as st
import config
import database
import auth
import chatbot
import utils
from ocr import extract_text_from_image
from rag import process_and_index_file, extract_text_from_pdf
from report_analyzer import analyze_medical_text

# Set Streamlit Page Config
st.set_page_config(
    page_title=config.APP_NAME,
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Inject Global Glassmorphic Stylesheet
utils.inject_custom_css()

# --- INITIALIZE SESSION STATES ---
if "user" not in st.session_state:
    st.session_state.user = None
if "active_chat_id" not in st.session_state:
    st.session_state.active_chat_id = None
if "language" not in st.session_state:
    st.session_state.language = "en"
if "llm_provider" not in st.session_state:
    st.session_state.llm_provider = config.DEFAULT_PROVIDER
if "llm_model" not in st.session_state:
    st.session_state.llm_model = config.DEFAULT_MODEL
if "llm_temp" not in st.session_state:
    st.session_state.llm_temp = config.DEFAULT_TEMPERATURE
if "llm_top_p" not in st.session_state:
    st.session_state.llm_top_p = config.DEFAULT_TOP_P
if "llm_max_tokens" not in st.session_state:
    st.session_state.llm_max_tokens = config.DEFAULT_MAX_TOKENS
if "view" not in st.session_state:
    st.session_state.view = "chat" # 'chat' or 'admin'

# Define standard folder uploads (double check)
os.makedirs(config.UPLOADS_DIR, exist_ok=True)


# ==========================================
# VIEW 1: AUTHENTICATION (LOGIN / SIGNUP)
# ==========================================

def render_auth_page():
    """Renders a beautiful centered login/signup interface."""
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        st.markdown("<h1 style='text-align: center; color: #007bff;'>🏥 MedAssist AI</h1>", unsafe_allow_html=True)
        st.markdown(f"<p style='text-align: center; color: grey; font-style: italic;'>{config.APP_TAGLINE}</p>", unsafe_allow_html=True)
        
        tab_login, tab_signup = st.tabs(["🔑 Sign In", "📝 Create Account"])
        
        # 1. Login Panel
        with tab_login:
            st.write("Welcome back! Please enter credentials:")
            login_user = st.text_input("Username / उपयोगकर्ता नाम", key="login_username")
            login_pass = st.text_input("Password / पासवर्ड", type="password", key="login_password")
            
            if st.button("Sign In / प्रवेश करें", type="primary", use_container_width=True):
                user = auth.authenticate_user(login_user, login_pass)
                if user:
                    st.session_state.user = user
                    # Default active chat selection
                    user_chats = database.get_user_chats(user["id"])
                    if user_chats:
                        st.session_state.active_chat_id = user_chats[0]["id"]
                    else:
                        # Auto-create first chat if empty
                        chat_id = str(uuid.uuid4())
                        database.create_chat(chat_id, user["id"], "Initial Consultation")
                        st.session_state.active_chat_id = chat_id
                        
                    st.success("Successfully logged in!")
                    st.rerun()
                else:
                    st.error("Invalid username or password. please try again.")
                    
        # 2. Signup Panel
        with tab_signup:
            st.write("Join MedAssist AI. Sign up below:")
            reg_user = st.text_input("Choose Username", key="reg_username")
            reg_pass = st.text_input("Choose Password", type="password", key="reg_password")
            confirm_pass = st.text_input("Confirm Password", type="password", key="reg_confirm")
            
            if st.button("Register Account", use_container_width=True):
                if reg_pass != confirm_pass:
                    st.error("Passwords do not match.")
                elif len(reg_user.strip()) < 3:
                    st.error("Username must be at least 3 characters long.")
                elif len(reg_pass.strip()) < 4:
                    st.error("Password must be at least 4 characters long.")
                else:
                    success = auth.register_user(reg_user, reg_pass, role='user')
                    if success:
                        st.success("Account created successfully! Please sign in using the Login tab.")
                    else:
                        st.error("Username already exists. Please choose a different name.")


# ==========================================
# VIEW 2: AUTHENTICATED CHAT & WORKSPACE
# ==========================================

def render_main_workspace():
    """Renders the main workspace: sidebar controller and center panels."""
    user = st.session_state.user
    language = st.session_state.language

    # --- SIDEBAR BUILDER ---
    with st.sidebar:
        # Profile Section
        st.markdown(f"### 🧑‍⚕️ Welcome, {user['username']}!")
        st.caption(f"Role: {user['role'].upper()} | Version: {config.APP_VERSION}")
        
        # Logout button
        if st.button("🚪 Logout / लॉगआउट करें", use_container_width=True):
            st.session_state.user = None
            st.session_state.active_chat_id = None
            st.rerun()
            
        st.markdown("---")
        
        # View Navigator (For admins only)
        if user["role"] == "admin":
            st.markdown("🔒 **Admin Tools:**")
            view_choice = st.radio(
                "Navigate Screen:",
                ["💬 Patient Chat", "📊 Admin Analytics"],
                index=0 if st.session_state.view == "chat" else 1
            )
            st.session_state.view = "chat" if "Chat" in view_choice else "admin"
            st.markdown("---")
        else:
            st.session_state.view = "chat"

        # If User is in Admin screen, we stop sidebar rendering of chat configs
        if st.session_state.view == "admin":
            st.markdown("🤖 *Active Settings loaded from environment configuration.*")
            return

        # 1. Chat Sessions Section
        st.markdown("### 📂 Chat History / बातचीत")
        if st.button("➕ New Chat Session", type="primary", use_container_width=True):
            new_id = str(uuid.uuid4())
            database.create_chat(new_id, user["id"], f"Consultation {datetime_label()}")
            st.session_state.active_chat_id = new_id
            st.rerun()

        # List user chats
        user_chats = database.get_user_chats(user["id"])
        
        for c in user_chats:
            chat_id = c["id"]
            title = c["title"]
            
            # Draw selected chat with highlighted label, others normal
            col_lbl, col_del = st.columns([8, 2])
            
            with col_lbl:
                lbl = f"💬 **{title}**" if chat_id == st.session_state.active_chat_id else f"📄 {title}"
                if st.button(lbl, key=f"sel_{chat_id}", use_container_width=True):
                    st.session_state.active_chat_id = chat_id
                    st.rerun()
                    
            with col_del:
                if st.button("🗑️", key=f"del_{chat_id}", help="Delete chat log"):
                    database.delete_chat(chat_id)
                    # Reset active chat pointer if active deleted
                    if st.session_state.active_chat_id == chat_id:
                        remaining = database.get_user_chats(user["id"])
                        st.session_state.active_chat_id = remaining[0]["id"] if remaining else None
                    st.rerun()

        st.markdown("---")
        
        # 2. Upload Document Section (RAG Context)
        st.markdown("### 📤 Upload Medical Guide (RAG)")
        uploaded_rag = st.file_uploader(
            "Index PDF / DOCX / TXT guidelines:",
            type=["pdf", "docx", "txt"],
            key="rag_uploader"
        )
        if uploaded_rag is not None:
            if st.button("Index Document", key="btn_rag_index", use_container_width=True):
                if st.session_state.active_chat_id:
                    # Save file locally
                    temp_path = os.path.join(config.UPLOADS_DIR, uploaded_rag.name)
                    with open(temp_path, "wb") as f:
                        f.write(uploaded_rag.getvalue())
                        
                    # Trigger pipeline indexing
                    with st.spinner("Analyzing and split-indexing document vectors..."):
                        success = process_and_index_file(
                            st.session_state.active_chat_id,
                            temp_path,
                            uploaded_rag.name,
                            uploaded_rag.name.split(".")[-1]
                        )
                        if success:
                            # Log upload in DB
                            database.log_uploaded_file(
                                st.session_state.active_chat_id,
                                uploaded_rag.name,
                                temp_path,
                                uploaded_rag.name.split(".")[-1]
                            )
                            st.success(f"Successfully indexed {uploaded_rag.name}!")
                            st.rerun()
                        else:
                            st.error("Document vector indexing failed. Try a different format.")
                else:
                    st.error("Please create a chat session first before indexing documents.")

        st.markdown("---")

        # 3. Medical Report / Prescription Explainer Section
        st.markdown("### 🧪 Report Analyzer & OCR")
        report_type = st.selectbox(
            "Select Document Type:",
            ["blood_report", "prescription", "general_document"],
            format_func=lambda x: "🩸 Lab / Blood Report" if x == "blood_report" else (
                "💊 Medication Prescription" if x == "prescription" else "📄 General Health File"
            )
        )
        
        uploaded_report = st.file_uploader(
            "Upload Report Scan / PDF:",
            type=["pdf", "png", "jpg", "jpeg"],
            key="report_uploader"
        )
        
        if uploaded_report is not None:
            if st.button("Analyze Document", key="btn_report_analyze", use_container_width=True):
                if not st.session_state.active_chat_id:
                    st.error("Please create a chat session first.")
                else:
                    # Save report file
                    file_ext = uploaded_report.name.split(".")[-1].lower()
                    report_path = os.path.join(config.UPLOADS_DIR, f"report_{uuid.uuid4()}.{file_ext}")
                    with open(report_path, "wb") as f:
                        f.write(uploaded_report.getvalue())

                    # Track uploader state and log in SQL
                    database.log_uploaded_file(
                        st.session_state.active_chat_id,
                        uploaded_report.name,
                        report_path,
                        file_ext
                    )

                    with st.spinner("Extracting text and performing clinical report analysis..."):
                        # Extract text (PDF via fitz, Images via OCR)
                        extracted_text = ""
                        if file_ext == "pdf":
                            pdf_pages = extract_text_from_pdf(report_path)
                            extracted_text = "\n".join([p["text"] for p in pdf_pages])
                        else:
                            # OCR Image extraction (EasyOCR or fallback)
                            extracted_text = extract_text_from_image(report_path, use_llm_vision=True)

                        if not extracted_text or extracted_text.startswith("Error"):
                            st.error("Text extraction failed. Ensure image is clear and contains readable text.")
                        else:
                            # Log user query note in DB chat thread
                            user_note = (
                                f"📋 *Uploaded medical document for analysis: {uploaded_report.name}*\n\n"
                                f"**Extracted Text preview:**\n`{extracted_text[:120]}...`"
                            )
                            database.add_message(st.session_state.active_chat_id, "user", user_note)
                            
                            # Run LLM analysis in non-streaming block to write directly to DB
                            model_config = get_active_model_config()
                            analysis_result = analyze_medical_text(
                                extracted_text=extracted_text,
                                doc_type=report_type,
                                language=language,
                                model_config=model_config,
                                stream=False
                            )
                            
                            # Save response to DB
                            database.add_message(st.session_state.active_chat_id, "assistant", analysis_result)
                            st.success("Report analysis appended to active chat thread!")
                            st.rerun()

        st.markdown("---")

        # 4. Settings Panel
        with st.expander("⚙️ Advanced Settings / सेटिंग्स"):
            # Provider selector
            prov_list = LLMService.get_available_providers()
            active_prov = st.selectbox("LLM Provider:", prov_list, index=0)
            st.session_state.llm_provider = active_prov
            
            # Model selection
            if "Gemini" in active_prov:
                models = config.SUPPORTED_MODELS["Gemini"]
            elif "OpenAI" in active_prov:
                models = config.SUPPORTED_MODELS["OpenAI"]
            else:
                models = ["mock-llm-engine"]
            active_model = st.selectbox("Model Name:", models, index=0)
            st.session_state.llm_model = active_model
            
            # Sliders
            st.session_state.llm_temp = st.slider("Temperature:", 0.0, 1.0, config.DEFAULT_TEMPERATURE, 0.05)
            st.session_state.llm_max_tokens = st.slider("Max Tokens:", 256, 4096, config.DEFAULT_MAX_TOKENS, 256)
            
            # Language selector
            lang_label = st.selectbox(
                "Language / भाषा:",
                list(config.SUPPORTED_LANGUAGES.values()),
                index=0 if language == "en" else 1
            )
            # Find key matching value
            st.session_state.language = next(k for k, v in config.SUPPORTED_LANGUAGES.items() if v == lang_label)
            
        st.markdown("---")
        
        # 5. Browser Audio Microphone (STT)
        from speech import get_stt_html
        stt_html = get_stt_html()
        st.components.v1.html(stt_html, height=270)
        
        # About
        st.markdown(
            f"<div style='text-align: center; color: grey; font-size: 11px; margin-top:20px;'>"
            f"<b>{config.APP_NAME} v{config.APP_VERSION}</b><br>{config.APP_TAGLINE}"
            f"</div>", 
            unsafe_allow_html=True
        )


# ==========================================
# VIEW 3: ADMIN ANALYTICS DASHBOARD
# ==========================================

def render_admin_dashboard():
    """Renders usage statistics, charts, query audits, and feedback logs."""
    st.title("📊 MedAssist AI Admin Dashboard")
    st.subheader("System Performance & Patient Feedback Audit Log")
    
    with st.spinner("Fetching active metrics..."):
        metrics = database.get_admin_analytics()
        
    if not metrics:
        st.error("Could not retrieve system metrics.")
        return
        
    # KPI metrics row
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Patients", metrics.get("total_users", 0))
    with col2:
        st.metric("Active Chat Threads", metrics.get("total_chats", 0))
    with col3:
        st.metric("Total Health Advices", metrics.get("total_messages", 0))
    with col4:
        st.metric("Indexed Documents", metrics.get("total_uploaded_files", 0))

    # KPI feedback metrics row
    st.write("### 👍 Advice Helpful vs Unhelpful Ratios")
    col_likes, col_dislikes, col_ratio = st.columns(3)
    likes = metrics.get("total_likes", 0)
    dislikes = metrics.get("total_dislikes", 0)
    total_feedbacks = likes + dislikes
    ratio = (likes / total_feedbacks * 100) if total_feedbacks > 0 else 100
    
    with col_likes:
        st.metric("Helpful Counts (Likes)", likes)
    with col_dislikes:
        st.metric("Unhelpful Counts (Dislikes)", dislikes)
    with col_ratio:
        st.metric("Approval Rating", f"{ratio:.1f}%")

    st.markdown("---")

    # Double columns tables
    c_left, c_right = st.columns(2)
    
    with c_left:
        st.write("#### 🔍 Most Asked Medical Queries")
        queries_list = metrics.get("most_asked_questions", [])
        if queries_list:
            import pandas as pd
            df_queries = pd.DataFrame(queries_list)
            df_queries.columns = ["Search Query / Symptoms", "Frequency Count"]
            st.dataframe(df_queries, use_container_width=True, hide_index=True)
        else:
            st.info("No query audits recorded yet.")
            
    with c_right:
        st.write("#### 👨‍⚕️ Top Active Patient Accounts")
        users_list = metrics.get("top_users", [])
        if users_list:
            import pandas as pd
            df_users = pd.DataFrame(users_list)
            df_users.columns = ["Patient Username", "Total Consultations"]
            st.dataframe(df_users, use_container_width=True, hide_index=True)
        else:
            st.info("No active accounts recorded.")

    st.markdown("---")
    
    st.write("#### 📋 Recent Patient Uploaded Lab Scans / Documents")
    uploads = metrics.get("recent_uploads", [])
    if uploads:
        import pandas as pd
        df_uploads = pd.DataFrame(uploads)
        df_uploads.columns = ["File Name", "Extension", "Date Ingested", "Chat Link ID", "Account User"]
        st.dataframe(df_uploads, use_container_width=True, hide_index=True)
    else:
        st.info("No clinical uploads logged.")

    st.markdown("---")

    st.write("#### 💬 Patient Feedback Details & Critiques")
    recent_feedback = metrics.get("recent_feedback", [])
    if recent_feedback:
        for f in recent_feedback:
            # Format text color based on thumbs up vs down
            fb_type = "👍 HELPFUL" if f["feedback"] == 1 else "👎 UNHELPFUL/UNCLARIFIED"
            col_text = "green" if f["feedback"] == 1 else "red"
            
            st.markdown(
                f"<div style='border:1px solid rgba(255,255,255,0.1); border-radius:8px; padding:12px; margin-bottom:10px;'>"
                f"<span style='color:{col_text}; font-weight:bold;'>{fb_type}</span> | "
                f"User: <b>{f['username']}</b> | Time: <small>{f['timestamp']}</small><br>"
                f"<b>Advice text preview:</b> <i>'{f['content'][:150]}...'</i><br>"
                f"<b>Patient critique comments:</b> {f['rating_comment'] or 'None provided'}"
                f"</div>",
                unsafe_allow_html=True
            )
    else:
        st.info("No patient critiques received yet.")


# ==========================================
# HELPERS
# ==========================================

def datetime_label() -> str:
    """Generates clean timestamp label."""
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M")

def get_active_model_config() -> dict:
    """Helper to return current model configurations from state."""
    return {
        "provider": st.session_state.get("llm_provider", config.DEFAULT_PROVIDER),
        "model_name": st.session_state.get("llm_model", config.DEFAULT_MODEL),
        "temperature": st.session_state.get("llm_temp", config.DEFAULT_TEMPERATURE),
        "top_p": st.session_state.get("llm_top_p", config.DEFAULT_TOP_P),
        "max_tokens": st.session_state.get("llm_max_tokens", config.DEFAULT_MAX_TOKENS)
    }


# ==========================================
# APPLICATION ROUTER ENGINE
# ==========================================

def main():
    if st.session_state.user is None:
        render_auth_page()
    else:
        # Load sidebar navigation
        render_main_workspace()
        
        # Route primary view container
        if st.session_state.view == "admin" and st.session_state.user["role"] == "admin":
            render_admin_dashboard()
        elif st.session_state.active_chat_id:
            chatbot.render_chat_page()
        else:
            st.info("Please create a chat session on the sidebar to start consulting.")

if __name__ == "__main__":
    main()
