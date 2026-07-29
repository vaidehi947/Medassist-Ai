"""
chatbot.py
Chat Interface orchestrator for MedAssist AI.
Manages Streamlit chat history, RAG injection, emergency scans,
speech synthesis triggers, feedback submissions, and document exporting.
"""

import streamlit as st # type: ignore
import database
import config
from models import LLMService
from medical_guardrails import MedicalGuardrails
from prompts import SYSTEM_PROMPT_EN, SYSTEM_PROMPT_HI
from rag import retrieve_context
from speech import get_tts_html, generate_tts_audio_bytes
from pdf_export import export_chat_to_pdf, export_chat_to_txt, export_chat_to_md

def render_chat_page():
    """Renders the main chat screen with messaging stream, feedback, and settings."""
    user = st.session_state.get("user")
    active_chat_id = st.session_state.get("active_chat_id")
    language = st.session_state.get("language", "en")
    
    if not user or not active_chat_id:
        st.warning("Please sign in or select a chat thread to begin.")
        return

    # Fetch chat session metadata
    chats = database.get_user_chats(user["id"])
    active_chat = next((c for c in chats if c["id"] == active_chat_id), None)
    chat_title = active_chat["title"] if active_chat else "Medical Consult"

    st.title(f"💬 {chat_title}")
    
    # Check if there are RAG documents uploaded in this chat session
    uploaded_files = database.get_chat_uploaded_files(active_chat_id)
    if uploaded_files:
        st.markdown(
            f"⚡ *RAG active: Searching {len(uploaded_files)} local document(s) for clinical context.*"
        )

    # 1. Fetch & display message history
    messages = database.get_chat_messages(active_chat_id)
    
    # Store messages inside temporary session state to prevent double queries during re-runs
    st.session_state.current_messages = messages

    for i, msg in enumerate(messages):
        role = msg["role"]
        content = msg["content"]
        msg_id = msg["id"]
        feedback = msg["feedback"]
        rating_comment = msg["rating_comment"]
        
        with st.chat_message(role):
            st.markdown(content)
            
            # Action controls row (only for AI assistant replies)
            if role == "assistant":
                col1, col2, col3, col4, col5 = st.columns([1, 1, 1, 3, 5])
                
                # Speech synthesis button
                with col1:
                    if st.button("🔊", key=f"speak_{msg_id}", help="Listen to advice"):
                        tts_html = get_tts_html(content, lang=language)
                        st.components.v1.html(tts_html, height=0)
                
                # Feedback Upvote
                with col2:
                    like_color = "🟢" if feedback == 1 else "👍"
                    if st.button(like_color, key=f"like_{msg_id}", help="Helpful advice"):
                        database.update_message_feedback(msg_id, 1)
                        st.success("Feedback registered!")
                        st.rerun()
                        
                # Feedback Downvote
                with col3:
                    dislike_color = "🔴" if feedback == -1 else "👎"
                    if st.button(dislike_color, key=f"dislike_{msg_id}", help="Unhelpful or unclear"):
                        database.update_message_feedback(msg_id, -1)
                        st.session_state[f"show_feedback_comment_{msg_id}"] = True
                        st.rerun()
                
                # Text comments input (shows if user disliked advice)
                if st.session_state.get(f"show_feedback_comment_{msg_id}", False):
                    with st.container():
                        comment = st.text_input(
                            "Help us improve (optional description):",
                            value=rating_comment if rating_comment else "",
                            key=f"input_comment_{msg_id}"
                        )
                        if st.button("Submit feedback", key=f"submit_feedback_{msg_id}"):
                            database.update_message_feedback(msg_id, -1, comment)
                            st.session_state[f"show_feedback_comment_{msg_id}"] = False
                            st.toast("Thank you for your feedback!")
                            st.rerun()

    # 2. Main Chat Input Box
    input_placeholder = (
        "Describe symptoms or ask health questions..." if language == "en" 
        else "लक्षणों का वर्णन करें या स्वास्थ्य संबंधी प्रश्न पूछें..."
    )
    
    if user_query := st.chat_input(placeholder=input_placeholder):
        # Immediate audit logging
        database.log_search_query(user["id"], user_query)
        
        # Save user message to database
        database.add_message(active_chat_id, "user", user_query)
        st.session_state.current_messages.append({"role": "user", "content": user_query})
        
        # Render patient query instantly
        with st.chat_message("user"):
            st.markdown(user_query)

        # 3. Emergency Guardrails Audit
        is_emergency, trigger_word = MedicalGuardrails.contains_emergency(user_query)
        
        # If emergency detected, block generation and yield clinical warning banner
        if is_emergency:
            emergency_text = MedicalGuardrails.get_emergency_response(language)
            database.add_message(active_chat_id, "assistant", emergency_text)
            
            with st.chat_message("assistant"):
                st.markdown(emergency_text)
            st.rerun()
            
        else:
            # 4. Standard Generation Pathway
            # Retrieve RAG context from uploads namespaced inside active chat
            context_str = retrieve_context(active_chat_id, user_query)
            
            # Base System Prompts
            system_prompt = SYSTEM_PROMPT_EN if language == "en" else SYSTEM_PROMPT_HI
            
            # Format Prompt with Context if documents are loaded
            if context_str:
                formatted_prompt = (
                    f"Use the following retrieved medical reference contexts to answer the patient query.\n"
                    f"Cite documents if relevant details are extracted.\n\n"
                    f"--- MEDICAL CONTEXTS ---\n"
                    f"{context_str}\n\n"
                    f"--- PATIENT QUERY ---\n"
                    f"{user_query}"
                )
            else:
                formatted_prompt = user_query
                
            # Retrieve model configurations from session state
            model_config = {
                "provider": st.session_state.get("llm_provider", config.DEFAULT_PROVIDER),
                "model_name": st.session_state.get("llm_model", config.DEFAULT_MODEL),
                "temperature": st.session_state.get("llm_temp", config.DEFAULT_TEMPERATURE),
                "top_p": st.session_state.get("llm_top_p", config.DEFAULT_TOP_P),
                "max_tokens": st.session_state.get("llm_max_tokens", config.DEFAULT_MAX_TOKENS)
            }
            
            # Generate stream
            with st.chat_message("assistant"):
                message_placeholder = st.empty()
                full_response = ""
                
                # Fetch generator
                response_stream = LLMService.generate_response(
                    prompt=formatted_prompt,
                    system_prompt=system_prompt,
                    chat_history=messages[-8:], # Feed last 8 turns of context
                    model_config=model_config,
                    stream=True
                )
                
                # Stream write chunks to screen
                for chunk in response_stream:
                    full_response += chunk
                    message_placeholder.markdown(full_response + "▌")
                
                # Append standard disclaimer
                final_response = MedicalGuardrails.add_disclaimer(full_response, language)
                message_placeholder.markdown(final_response)
                
            # Save Assistant Response to database
            database.add_message(active_chat_id, "assistant", final_response)
            st.rerun()

    # 5. Export and Download Row at bottom of chat screen
    if st.session_state.current_messages:
        st.markdown("---")
        st.write("📥 **Export Conversation / बातचीत डाउनलोड करें:**")
        
        # Prepare exports
        pdf_data = export_chat_to_pdf(chat_title, st.session_state.current_messages)
        txt_data = export_chat_to_txt(chat_title, st.session_state.current_messages)
        md_data = export_chat_to_md(chat_title, st.session_state.current_messages)
        
        col_pdf, col_txt, col_md = st.columns(3)
        
        with col_pdf:
            st.download_button(
                label="PDF Report (English)",
                data=pdf_data,
                file_name=f"medassist_{active_chat_id}.pdf",
                mime="application/pdf"
            )
            
        with col_txt:
            st.download_button(
                label="Text File (TXT)",
                data=txt_data.encode("utf-8"),
                file_name=f"medassist_{active_chat_id}.txt",
                mime="text/plain"
            )
            
        with col_md:
            st.download_button(
                label="Markdown File (MD)",
                data=md_data.encode("utf-8"),
                file_name=f"medassist_{active_chat_id}.md",
                mime="text/markdown"
            )
