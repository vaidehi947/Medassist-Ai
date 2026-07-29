"""
models.py
LLM Interface wrapper for Gemini and OpenAI APIs, with a robust Mock fallback for offline usage.
Provides unified text generation, streaming, and embedding retrieval services.
"""

import os
import logging
from typing import Generator, List, Dict, Any, Optional
import config

logger = logging.getLogger(__name__)

# Configure Gemini
# pyrefly: ignore [missing-import]
try:
    import google.generativeai as genai
    if config.GEMINI_API_KEY:
        genai.configure(api_key=config.GEMINI_API_KEY)
    else:
        logger.warning("GEMINI_API_KEY not found in environment.")
except ImportError:
    genai = None
    logger.warning("google-generativeai module not found. Gemini models will be unavailable.")

# Configure OpenAI
# pyrefly: ignore [missing-import]
openai_client = None
try:
    from openai import OpenAI
    if config.OPENAI_API_KEY:
        openai_client = OpenAI(api_key=config.OPENAI_API_KEY)
    else:
        logger.warning("OPENAI_API_KEY not found in environment.")
except ImportError:
    logger.warning("openai module not found. OpenAI models will be unavailable.")

class LLMService:
    """Unified service interface for interacting with LLM models."""

    @staticmethod
    def get_available_providers() -> List[str]:
        """Returns a list of available providers based on API keys."""
        providers = []
        if config.GEMINI_API_KEY and genai is not None:
            providers.append("Gemini")
        if config.OPENAI_API_KEY and openai_client is not None:
            providers.append("OpenAI")
        # Always allow Mock for development/portfolio demo
        providers.append("Mock (Demo)")
        return providers

    @classmethod
    def generate_response(
        cls,
        prompt: str,
        system_prompt: str,
        chat_history: List[Dict[str, str]] = None,
        model_config: Dict[str, Any] = None,
        stream: bool = True
    ) -> Any:
        """
        Unified response generator supporting streaming and non-streaming.
        Returns a Generator (if stream=True) or a string (if stream=False).
        """
        if chat_history is None:
            chat_history = []
        if model_config is None:
            model_config = {
                "provider": config.DEFAULT_PROVIDER,
                "model_name": config.DEFAULT_MODEL,
                "temperature": config.DEFAULT_TEMPERATURE,
                "top_p": config.DEFAULT_TOP_P,
                "max_tokens": config.DEFAULT_MAX_TOKENS
            }

        provider = model_config.get("provider", "Gemini")
        model_name = model_config.get("model_name", "")
        temperature = model_config.get("temperature", config.DEFAULT_TEMPERATURE)
        top_p = model_config.get("top_p", config.DEFAULT_TOP_P)
        max_tokens = model_config.get("max_tokens", config.DEFAULT_MAX_TOKENS)

        logger.info(f"Generating LLM response using {provider} - {model_name}")

        # Routing to provider
        if provider == "Gemini" and config.GEMINI_API_KEY:
            return cls._generate_gemini(
                prompt, system_prompt, chat_history, model_name, temperature, top_p, max_tokens, stream
            )
        elif provider == "OpenAI" and config.OPENAI_API_KEY:
            return cls._generate_openai(
                prompt, system_prompt, chat_history, model_name, temperature, top_p, max_tokens, stream
            )
        else:
            # Fall back to Mock LLM if selected or if selected provider keys are missing
            logger.info("Using Mock LLM provider.")
            return cls._generate_mock(prompt, chat_history, stream)

    # --- GEMINI PROVIDER ---
    @staticmethod
    def _generate_gemini(
        prompt: str,
        system_prompt: str,
        chat_history: List[Dict[str, str]],
        model_name: str,
        temperature: float,
        top_p: float,
        max_tokens: int,
        stream: bool
    ) -> Any:
        try:
            # Initialize model
            generation_config = genai.types.GenerationConfig(
                temperature=temperature,
                top_p=top_p,
                max_output_tokens=max_tokens
            )
            
            # Map model name if empty
            if not model_name or "gemini" not in model_name:
                model_name = "gemini-1.5-flash"
                
            model = genai.GenerativeModel(
                model_name=model_name,
                generation_config=generation_config,
                system_instruction=system_prompt
            )

            # Format History
            # Gemini expects a chat history of structure {'role': 'user'|'model', 'parts': [text]}
            gemini_history = []
            for msg in chat_history:
                role = "user" if msg["role"] == "user" else "model"
                gemini_history.append({
                    "role": role,
                    "parts": [msg["content"]]
                })

            # Create chat session
            chat = model.start_chat(history=gemini_history)
            
            if stream:
                response = chat.send_message(prompt, stream=True)
                def generator() -> Generator[str, None, None]:
                    try:
                        for chunk in response:
                            if chunk.text:
                                yield chunk.text
                    except Exception as err:
                        logger.error(f"Error in Gemini stream: {err}")
                        yield f"\n\n*(Error reading stream: {str(err)})*"
                return generator()
            else:
                response = chat.send_message(prompt, stream=False)
                return response.text

        except Exception as e:
            logger.error(f"Gemini generation error: {e}")
            fallback_msg = f"Gemini API Error: {str(e)}. Please check your API keys or settings."
            if stream:
                def err_generator():
                    yield fallback_msg
                return err_generator()
            return fallback_msg

    # --- OPENAI PROVIDER ---
    @staticmethod
    def _generate_openai(
        prompt: str,
        system_prompt: str,
        chat_history: List[Dict[str, str]],
        model_name: str,
        temperature: float,
        top_p: float,
        max_tokens: int,
        stream: bool
    ) -> Any:
        try:
            if not openai_client:
                raise ValueError("OpenAI client is not initialized. Key is missing.")

            # Map model name if empty
            if not model_name or "gpt" not in model_name:
                model_name = "gpt-4o-mini"

            # Format messages
            messages = [{"role": "system", "content": system_prompt}]
            for msg in chat_history:
                role = "assistant" if msg["role"] == "assistant" else "user"
                messages.append({"role": role, "content": msg["content"]})
            messages.append({"role": "user", "content": prompt})

            response = openai_client.chat.completions.create(
                model=model_name,
                messages=messages,
                temperature=temperature,
                top_p=top_p,
                max_tokens=max_tokens,
                stream=stream
            )

            if stream:
                def generator() -> Generator[str, None, None]:
                    try:
                        for chunk in response:
                            content = chunk.choices[0].delta.content
                            if content:
                                yield content
                    except Exception as err:
                        logger.error(f"Error in OpenAI stream: {err}")
                        yield f"\n\n*(Error reading stream: {str(err)})*"
                return generator()
            else:
                return response.choices[0].message.content

        except Exception as e:
            logger.error(f"OpenAI generation error: {e}")
            fallback_msg = f"OpenAI API Error: {str(e)}. Please check your API keys or settings."
            if stream:
                def err_generator():
                    yield fallback_msg
                return err_generator()
            return fallback_msg

    # --- MOCK LLM (For offline / test cases) ---
    @staticmethod
    def _generate_mock(prompt: str, chat_history: List[Dict[str, str]], stream: bool) -> Any:
        # Standard mock responses
        p_lower = prompt.lower()
        
        # Simple rule-based mock medical replies
        if "fever" in p_lower:
            reply = (
                "Based on the medical guides, a fever is a temporary increase in body temperature, "
                "often due to an illness. For adults, a fever is generally defined as a temperature "
                "above 100.4°F (38°C).\n\n"
                "**Common recommendations:**\n"
                "- Drink plenty of fluids (water, broth, herbal tea) to stay hydrated.\n"
                "- Get plenty of rest.\n"
                "- Take over-the-counter fever reducers such as acetaminophen or ibuprofen (always check "
                "dosages and contraindications).\n\n"
                "Please note: If the fever exceeds 103°F (39.4°C) or lasts more than 3 days, consult a physician."
            )
        elif "diet" in p_lower or "nutrition" in p_lower:
            reply = (
                "A healthy diet consists of nutrient-rich foods from all major food groups. "
                "Here are general nutrition guidelines:\n\n"
                "1. **Eat a variety of vegetables and fruits** (aim for colorful plates).\n"
                "2. **Choose whole grains** (oats, brown rice, whole wheat) over refined grains.\n"
                "3. **Incorporate lean proteins** (poultry, fish, beans, lentils).\n"
                "4. **Limit added sugars, sodium, and saturated fats**.\n"
                "5. **Drink sufficient water** throughout the day.\n\n"
                "For specific nutritional plans, consult a registered dietitian."
            )
        elif "cough" in p_lower or "cold" in p_lower:
            reply = (
                "A cough or cold is typically a viral upper respiratory infection. "
                "Standard self-care tips include:\n\n"
                "- **Hydration**: Drink warm liquids like tea with honey to soothe the throat.\n"
                "- **Steam Inhalation**: Inhale steam or use a humidifier to moisten airways.\n"
                "- **Sore Throat Relief**: Gargle warm salt water.\n"
                "- **Rest**: Allow your immune system time to recover.\n\n"
                "Consult a doctor if you experience wheezing, shortness of breath, or a cough lasting over 3 weeks."
            )
        else:
            reply = (
                f"Thank you for asking about '{prompt}'. This is a demonstration reply from MedAssist AI. "
                "In a live configuration (with a valid Gemini or OpenAI API key configured in `.env`), "
                "this response would be powered by a state-of-the-art LLM integrated with active RAG search "
                "over medical literature.\n\n"
                "Always remember to maintain a healthy lifestyle, stay active, eat nutritious meals, and "
                "consult medical professionals for personalized advice."
            )

        if stream:
            import time
            def generator() -> Generator[str, None, None]:
                # Split by words to simulate typing stream
                words = reply.split(" ")
                for i, word in enumerate(words):
                    yield word + " "
                    time.sleep(0.04) # Simulate network lag
            return generator()
        else:
            return reply
