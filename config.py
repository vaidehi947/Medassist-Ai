"""
config.py
Configuration and environment setup for MedAssist AI.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Project Paths
BASE_DIR = Path(__file__).resolve().parent

DATABASE_DIR = BASE_DIR / "database"
UPLOADS_DIR = BASE_DIR / "uploads"
ASSETS_DIR = BASE_DIR / "assets"
TEMPLATES_DIR = BASE_DIR / "templates"

# Create directories if they do not exist
for directory in [DATABASE_DIR, UPLOADS_DIR, ASSETS_DIR, TEMPLATES_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

# Database Configuration
DB_PATH = os.environ.get("DATABASE_PATH", str(DATABASE_DIR / "medassist.db"))

# LLM Configuration
import streamlit as st

try:
    GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"]
except Exception:
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

try:
    OPENAI_API_KEY = st.secrets["OPENAI_API_KEY"]
except Exception:
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")

print("Gemini Loaded:", bool(GEMINI_API_KEY))
print("Gemini Length:", len(GEMINI_API_KEY))

# Default Admin Configuration
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")

# Security
SESSION_SECRET = os.environ.get("SESSION_SECRET", "default-medassist-secret-key-12345")

# Supported AI Models
SUPPORTED_MODELS = {
    "Gemini": [
        "gemini-2.5-flash",
        "gemini-2.5-pro",
    ],
    "OpenAI": [
        "gpt-4o-mini",
        "gpt-4o",
    ]
}

# Default Model Selection
DEFAULT_PROVIDER = "Gemini" if GEMINI_API_KEY else ("OpenAI" if OPENAI_API_KEY else "Gemini")
DEFAULT_MODEL = SUPPORTED_MODELS[DEFAULT_PROVIDER][0] if DEFAULT_PROVIDER in SUPPORTED_MODELS else "gemini-2.5-flash"

# Model Defaults
DEFAULT_TEMPERATURE = 0.3
DEFAULT_TOP_P = 0.95
DEFAULT_MAX_TOKENS = 2048

# Multilingual Settings
SUPPORTED_LANGUAGES = {
    "en": "English",
    "hi": "Hindi (हिन्दी)"
}
DEFAULT_LANGUAGE = "en"

# App Info
APP_NAME = "MedAssist AI"
APP_TAGLINE = "Your Intelligent Healthcare Information Assistant"
APP_VERSION = "1.0.0"

# Medical Guardrails Configuration
EMERGENCY_KEYWORDS = [
    "chest pain", "heart attack", "stroke", "bleeding", "suicide", "poison",
    "difficulty breathing", "unconscious", "convulsions", "high fever in infants",
    "severe chest pain", "cardiac arrest", "arm numbness", "slurred speech",
    "face drooping", "killing myself", "take my life", "swallowed poison",
    "cannot breathe", "choking", "seizure", "unresponsive"
]

MEDICAL_DISCLAIMER = (
    "\n\n*Disclaimer: MedAssist AI is an informational tool and does not provide medical diagnosis, "
    "treatment advice, or replace professional consultation with a healthcare provider. If you are "
    "experiencing a medical emergency, please contact emergency services immediately.*"
)

EMERGENCY_RESPONSE = (
    "🚨 **CRITICAL MEDICAL EMERGENCY DETECTED** 🚨\n\n"
    "You have described symptoms that may indicate a serious medical emergency (e.g., chest pain, "
    "difficulty breathing, possible stroke, seizure, or self-harm/poisoning).\n\n"
    "**IMMEDIATE ACTIONS REQUIRED:**\n"
    "1. **Call Emergency Services (such as 911, 102, 112) immediately.**\n"
    "2. Go to the nearest Emergency Room or Hospital immediately.\n"
    "3. Do not attempt to treat these symptoms yourself.\n"
    "4. If you are alone, contact a neighbor, family member, or friend to help you or call emergency services.\n\n"
    "*MedAssist AI cannot provide advice for life-threatening conditions. Please seek professional human medical care right away.*"
)
