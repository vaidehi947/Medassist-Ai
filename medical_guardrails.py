"""
medical_guardrails.py
Handles medical emergency detection, validation, and disclaimer insertion.
Enforces the safety guidelines for MedAssist AI in English and Hindi.
"""

import re
import logging
from typing import Tuple, List
import config

logger = logging.getLogger(__name__)

# Hindi translation mappings for guardrails
HINDI_EMERGENCY_KEYWORDS = [
    "सीने में दर्द", "दिल का दौरा", "हार्ट अटैक", "सांस लेने में तकलीफ", "सांस फूलना",
    "खून बहना", "रक्तस्राव", "आत्महत्या", "जान देने", "जहर", "ज़हर", "बेहोश",
    "अचेत", "दौरा", "झटके आना", "नवजात को बुखार", "शिशु को तेज बुखार"
]

# Emergency messages in English & Hindi
EMERGENCY_RESPONSES = {
    "en": (
        "🚨 **CRITICAL MEDICAL EMERGENCY DETECTED** 🚨\n\n"
        "Your message contains indications of a potentially life-threatening medical emergency "
        "(e.g., severe chest pain, breathing difficulties, stroke symptoms, uncontrolled bleeding, convulsions, or self-harm).\n\n"
        "**IMMEDIATE RECOMMENDATION:**\n"
        "1. **Please contact emergency services (like 911, 112, 102) immediately.**\n"
        "2. Visit the nearest hospital, clinic, or emergency care facility.\n"
        "3. Do not rely on an AI for medical assistance during an emergency.\n"
        "4. If you are alone, call a trusted friend or family member to assist you.\n\n"
        "*MedAssist AI cannot provide emergency medical triage. Please seek human medical attention immediately.*"
    ),
    "hi": (
        "🚨 **गंभीर आपातकालीन चिकित्सा स्थिति का पता चला** 🚨\n\n"
        "आपके संदेश में जीवन के लिए संभावित खतरनाक चिकित्सा स्थिति के संकेत मिले हैं "
        "(जैसे कि सीने में तेज दर्द, सांस लेने में गंभीर समस्या, पक्षाघात/स्ट्रोक, अनियंत्रित रक्तस्राव, दौरे या आत्म-नुकसान)।\n\n"
        "**तत्काल निर्देश:**\n"
        "1. **कृपया तुरंत आपातकालीन सेवाओं (जैसे 112, 102) पर संपर्क करें।**\n"
        "2. नजदीकी अस्पताल या आपातकालीन चिकित्सा केंद्र (ER) में जाएं।\n"
        "3. आपातकालीन स्थिति में सलाह के लिए किसी AI (कृत्रिम बुद्धिमत्ता) पर निर्भर न रहें।\n"
        "4. यदि आप अकेले हैं, तो मदद के लिए किसी विश्वसनीय मित्र या परिवार के सदस्य को बुलाएं।\n\n"
        "*मेडअसिस्ट एआई आपातकालीन चिकित्सा सेवाएं प्रदान करने में असमर्थ है। कृपया तुरंत डॉक्टर से संपर्क करें।*"
    )
}

DISCLAIMERS = {
    "en": (
        "\n\n*Disclaimer: MedAssist AI is for educational and informational purposes only. "
        "It does not provide medical diagnoses, treatment courses, or replace professional doctor consults. "
        "Always consult a qualified health professional for medical advice.*"
    ),
    "hi": (
        "\n\n*अस्वीकरण: मेडअसिस्ट एआई केवल शैक्षिक और सूचनात्मक उद्देश्यों के लिए है। "
        "यह चिकित्सा निदान, उपचार पाठ्यक्रम प्रदान नहीं करता है, या पेशेवर डॉक्टर की सलाह का स्थान नहीं लेता है। "
        "चिकित्सा संबंधी किसी भी सलाह के लिए हमेशा योग्य चिकित्सक से संपर्क करें।*"
    )
}

class MedicalGuardrails:
    """Class to apply safety guardrails, detect emergencies, and attach disclaimers."""

    @staticmethod
    def contains_emergency(text: str) -> Tuple[bool, str]:
        """
        Scans input text for emergency keywords.
        Returns a tuple of (is_emergency: bool, matched_keyword: str).
        """
        if not text:
            return False, ""
            
        text_lower = text.lower().strip()
        
        # 1. Search English Keywords
        for kw in config.EMERGENCY_KEYWORDS:
            # Use regex word boundaries for precise matching to avoid false positives (e.g. 'bleeding heart' vs 'bleeding')
            # For multi-word keywords, we compile matching expressions
            pattern = r'\b' + re.escape(kw) + r'\b'
            if re.search(pattern, text_lower):
                logger.warning(f"Emergency guardrail triggered by English keyword: '{kw}'")
                return True, kw
                
        # 2. Search Hindi Keywords (since Hindi text doesn't use standard \b word boundaries, we search substrings)
        for kw in HINDI_EMERGENCY_KEYWORDS:
            if kw in text:
                logger.warning(f"Emergency guardrail triggered by Hindi keyword: '{kw}'")
                return True, kw
                
        return False, ""

    @staticmethod
    def get_emergency_response(lang: str = "en") -> str:
        """Returns the appropriate emergency alert template based on selected language."""
        return EMERGENCY_RESPONSES.get(lang, EMERGENCY_RESPONSES["en"])

    @staticmethod
    def add_disclaimer(text: str, lang: str = "en") -> str:
        """Appends the standard medical disclaimer warning to an existing response."""
        disclaimer = DISCLAIMERS.get(lang, DISCLAIMERS["en"])
        if disclaimer not in text:
            return text + disclaimer
        return text
