"""
ocr.py
OCR Engine for MedAssist AI.
Processes image uploads (prescriptions, blood report images) to extract readable text.
Uses EasyOCR with fallback to Gemini/OpenAI Multimodal Vision APIs or local text mock.
"""

import os
import logging
from typing import Optional
from PIL import Image
import config

logger = logging.getLogger(__name__)

# Try to load EasyOCR
EASYOCR_AVAILABLE = False
reader_instance = None

try:
    # pyrefly: ignore [missing-import]
    import easyocr
    # We initialize the reader lazily on first run to avoid slowing down startup
    EASYOCR_AVAILABLE = True
    logger.info("EasyOCR library imported successfully.")
except ImportError:
    logger.warning("EasyOCR not found. The app will fall back to LLM Vision or simple mock OCR.")

def get_easyocr_reader():
    """Lazily initializes and returns the EasyOCR reader instance."""
    global reader_instance
    if reader_instance is None and EASYOCR_AVAILABLE:
        try:
            logger.info("Initializing EasyOCR Reader (English)...")
            # We load English language. It will download the models on first run (~100MB)
            reader_instance = easyocr.Reader(['en'], gpu=False)
            logger.info("EasyOCR Reader initialized successfully.")
        except Exception as e:
            logger.error(f"Failed to initialize EasyOCR reader: {e}")
            reader_instance = None
    return reader_instance

def extract_text_from_image(image_path: str, use_llm_vision: bool = True) -> str:
    """
    Extracts text from an image file.
    If use_llm_vision is True and API keys are available, it uses the LLM Multimodal Vision
    capability which provides superior hand-written and complex layout parsing.
    Otherwise, it falls back to EasyOCR, or a warning message.
    """
    if not os.path.exists(image_path):
        return f"Error: Image path {image_path} does not exist."

    logger.info(f"Extracting text from image: {image_path} (LLM Vision Fallback: {use_llm_vision})")

    # 1. Option A: Use LLM Multimodal Vision (High Quality, handles messy handwritings)
    if use_llm_vision:
        extracted_text = _extract_via_llm_vision(image_path)
        if extracted_text and not extracted_text.startswith("Error"):
            logger.info("Text successfully extracted via LLM Vision.")
            return extracted_text

    # 2. Option B: Use local EasyOCR
    reader = get_easyocr_reader()
    if reader:
        try:
            logger.info("Running local EasyOCR extraction...")
            results = reader.readtext(image_path, detail=0)
            extracted_text = "\n".join(results)
            if extracted_text.strip():
                return extracted_text
            return "OCR completed, but no text could be detected in the image."
        except Exception as e:
            logger.error(f"EasyOCR extraction failed: {e}")

    # 3. Fallback: Mock parsing message if all else fails
    logger.warning("All OCR options failed or are unavailable.")
    return (
        "Error: OCR processing failed. Please ensure PyTorch and EasyOCR are correctly installed, "
        "or provide a valid Gemini/OpenAI API key in settings to enable Multimodal LLM Vision extraction."
    )

def _extract_via_llm_vision(image_path: str) -> Optional[str]:
    """Helper method to run text extraction using multimodal LLMs."""
    try:
        img = Image.open(image_path)
        
        # Scenario A: Gemini (Preferred for multimodal speed/cost)
        if config.GEMINI_API_KEY:
            logger.info("Using Gemini 1.5 Flash Vision for OCR extraction...")
            # pyrefly: ignore [missing-import]
            import google.generativeai as genai
            model = genai.GenerativeModel("gemini-1.5-flash")
            
            prompt = (
                "You are an expert OCR parser. Extract all textual information from this medical image "
                "(prescription, clinical lab report, blood work, or doctor note). "
                "Output the extracted text exactly as it appears. Do not summarize or explain it."
            )
            response = model.generate_content([prompt, img])
            return response.text
            
        # Scenario B: OpenAI
        elif config.OPENAI_API_KEY:
            logger.info("Using OpenAI GPT-4o-mini for OCR extraction...")
            # pyrefly: ignore [missing-import]
            from openai import OpenAI
            import base64
            
            client = OpenAI(api_key=config.OPENAI_API_KEY)
            
            # Encode image to base64
            with open(image_path, "rb") as image_file:
                base64_image = base64.b64encode(image_file.read()).decode('utf-8')
                
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": "Extract all textual information from this medical image exactly as it appears. Do not summarize."
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{base64_image}"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=2048
            )
            return response.choices[0].message.content
            
    except Exception as e:
        logger.error(f"LLM Vision extraction failed: {e}")
        return f"Error: LLM Vision processing failed: {str(e)}"
        
    return None
