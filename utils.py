"""
utils.py
UI and helper utilities for MedAssist AI.
Manages Streamlit layout modifications, custom CSS injections,
theme-specific styling rules, animations, and custom HTML/JS widget templates.
"""

import streamlit as st
import logging

logger = logging.getLogger(__name__)

def inject_custom_css():
    """
    Overrides default Streamlit interface elements to create a premium,
    modern healthcare visual theme (glassmorphic cards, custom buttons, soft shadows).
    """
    st.markdown(
        """
        <style>
        /* Import Outfit or Inter typography from Google Fonts */
        @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap');
        
        html, body, [class*="css"] {
            font-family: 'Outfit', 'Inter', sans-serif;
        }

        /* --- GLOBAL BRANDING & CARD STYLE --- */
        .medical-card {
            background: rgba(255, 255, 255, 0.05);
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 16px;
            padding: 20px;
            margin: 12px 0px;
            box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.2);
            transition: transform 0.2s, box-shadow 0.2s;
        }
        .medical-card:hover {
            transform: translateY(-2px);
            box-shadow: 0 12px 40px 0 rgba(0, 123, 255, 0.15);
            border: 1px solid rgba(0, 123, 255, 0.25);
        }

        /* Light Theme Overrides (Applied when Streamlit is in Light Mode) */
        @media (prefers-color-scheme: light) {
            .medical-card {
                background: rgba(255, 255, 255, 0.85);
                border: 1px solid rgba(0, 0, 0, 0.05);
                box-shadow: 0 8px 24px 0 rgba(149, 157, 165, 0.15);
            }
            .medical-card:hover {
                box-shadow: 0 12px 32px 0 rgba(0, 123, 255, 0.12);
                border: 1px solid rgba(0, 123, 255, 0.2);
            }
        }

        /* --- STREAMLIT OVERRIDES --- */
        
        /* Hide Default Streamlit Branding Footers */
        footer {visibility: hidden;}
        #MainMenu {visibility: hidden;}
        header {visibility: hidden;}
        
        /* Make chat window centered and clean */
        .block-container {
            padding-top: 1.5rem !important;
            padding-bottom: 2rem !important;
            max-width: 850px !important;
        }
        
        /* Chat bubble border radii and styling */
        div[data-testid="stChatMessage"] {
            border-radius: 12px !important;
            padding: 15px !important;
            box-shadow: 0 2px 10px rgba(0,0,0,0.05) !important;
            margin-bottom: 12px !important;
            animation: fadeIn 0.4s ease-out;
        }

        div[data-testid="stChatMessage"][data-test-user="assistant"] {
            background-color: rgba(0, 123, 255, 0.08) !important;
            border-left: 4px solid #007bff !important;
        }
        
        div[data-testid="stChatMessage"][data-test-user="user"] {
            background-color: rgba(255, 255, 255, 0.04) !important;
            border-left: 4px solid rgba(255, 255, 255, 0.3) !important;
        }

        /* Sidebar Styling Override */
        section[data-testid="stSidebar"] {
            background-color: #0c111d !important; /* Premium dark background */
            border-right: 1px solid rgba(255, 255, 255, 0.05);
        }

        section[data-testid="stSidebar"] .stButton>button {
            border-radius: 8px !important;
            background-color: rgba(255, 255, 255, 0.03) !important;
            color: #eceff4 !important;
            border: 1px solid rgba(255, 255, 255, 0.1) !important;
            width: 100%;
            text-align: left;
            transition: all 0.2s;
        }
        
        section[data-testid="stSidebar"] .stButton>button:hover {
            background-color: rgba(0, 123, 255, 0.2) !important;
            border-color: #007bff !important;
            color: white !important;
        }

        /* Float Chat Input box slightly */
        div[data-testid="stChatInput"] {
            border-radius: 24px !important;
            border: 1px solid rgba(0, 123, 255, 0.2) !important;
            box-shadow: 0 4px 20px rgba(0,0,0,0.15) !important;
        }

        /* Custom buttons styling */
        .stButton>button {
            border-radius: 8px !important;
            font-weight: 500 !important;
            transition: all 0.2s !important;
        }

        /* Pulse and Fade-In Animations */
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(6px); }
            to { opacity: 1; transform: translateY(0); }
        }

        /* Custom Banner for Alert Override */
        .emergency-banner {
            background: linear-gradient(135deg, #8b0000, #b22222) !important;
            border-radius: 12px;
            padding: 20px;
            color: white;
            box-shadow: 0 4px 25px rgba(178, 34, 34, 0.4);
            border-left: 8px solid #ff4d4d;
            margin-bottom: 20px;
            animation: pulseBanner 2s infinite alternate;
        }
        @keyframes pulseBanner {
            0% { box-shadow: 0 4px 20px rgba(178, 34, 34, 0.4); }
            100% { box-shadow: 0 4px 30px rgba(178, 34, 34, 0.7); }
        }

        /* --- COPY & EXPORT FLOATING WIDGETS --- */
        .action-row {
            display: flex;
            gap: 10px;
            justify-content: flex-end;
            margin-top: -5px;
            margin-bottom: 15px;
        }
        </style>
        """,
        unsafe_allow_html=True
    )

def render_emergency_card(text_content: str):
    """Renders a customized critical emergency card using styling overrides."""
    st.markdown(
        f"""
        <div class="emergency-banner">
            {text_content}
        </div>
        """,
        unsafe_allow_html=True
    )

def render_glassmorphic_card(html_title: str, html_body: str):
    """Renders a structured, beautiful glassmorphic container."""
    st.markdown(
        f"""
        <div class="medical-card">
            <h3 style="margin-top:0; font-weight: 600; color: #007bff;">{html_title}</h3>
            <div>{html_body}</div>
        </div>
        """,
        unsafe_allow_html=True
    )
