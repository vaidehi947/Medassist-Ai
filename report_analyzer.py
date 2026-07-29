"""
report_analyzer.py
Processes raw extracted text from OCR or PDF uploads and formats it into clinical reports.
Explains biomarkers, defines medical terms, states precautions, and lists doctor questions.
"""

import logging
from typing import Dict, Any, Union, Generator
import prompts
import config
from models import LLMService
from medical_guardrails import MedicalGuardrails

logger = logging.getLogger(__name__)

def analyze_medical_text(
    extracted_text: str,
    doc_type: str, # 'blood_report', 'prescription', 'general_document'
    language: str = "en",
    model_config: Dict[str, Any] = None,
    stream: bool = True
) -> Union[str, Generator[str, None, None]]:
    """
    Analyzes medical report text or prescription text and returns a detailed explanation.
    Uses LLMService to process prompt directives from prompts.py.
    """
    if not extracted_text or len(extracted_text.strip()) < 10:
        err_msg = (
            "The extracted document text is too brief or empty. "
            "Please ensure the file contains readable medical parameters, numeric values, or prescription headings."
        ) if language == "en" else (
            "निकाला गया दस्तावेज़ टेक्स्ट बहुत छोटा या खाली है। "
            "कृपया सुनिश्चित करें कि फ़ाइल में पठनीय मेडिकल पैरामीटर, संख्यात्मक मान या नुस्खे के शीर्षक शामिल हैं।"
        )
        if stream:
            def err_gen():
                yield err_msg
            return err_gen()
        return err_msg

    logger.info(f"Analyzing medical text. Type: {doc_type}, Language: {language}, Streaming: {stream}")

    # 1. Determine Prompt Templates
    if doc_type == "prescription":
        system_instruction = prompts.SYSTEM_PROMPT_EN if language == "en" else prompts.SYSTEM_PROMPT_HI
        analysis_prompt = (
            f"Here is the text extracted from a prescription:\n\n"
            f"```\n{extracted_text}\n```\n\n"
            f"Please structure your output using the following guidelines:\n"
            f"{prompts.PRESCRIPTION_EXPLAINER_PROMPT}"
        )
    else: # 'blood_report' or standard document
        if language == "hi":
            system_instruction = prompts.SYSTEM_PROMPT_HI
            analysis_prompt = (
                f"यहाँ एक मेडिकल लैब रिपोर्ट/ब्लड रिपोर्ट का निकाला गया टेक्स्ट है:\n\n"
                f"```\n{extracted_text}\n```\n\n"
                f"कृपया इस पाठ का विश्लेषण करें और निर्देश के अनुसार विवरण तैयार करें:\n"
                f"{prompts.REPORT_ANALYZER_PROMPT_HI}"
            )
        else:
            system_instruction = prompts.SYSTEM_PROMPT_EN
            analysis_prompt = (
                f"Here is the text extracted from a medical lab report/blood report:\n\n"
                f"```\n{extracted_text}\n```\n\n"
                f"Please analyze this text and construct the report breakdown according to these instructions:\n"
                f"{prompts.REPORT_ANALYZER_PROMPT_EN}"
            )

    # 2. Check if the extracted text triggers emergency symptoms first
    is_emergency, trigger_kw = MedicalGuardrails.contains_emergency(extracted_text)
    if is_emergency:
        emergency_msg = MedicalGuardrails.get_emergency_response(language)
        if stream:
            def emergency_gen():
                yield emergency_msg
            return emergency_gen()
        return emergency_msg

    # 3. Call LLM Service
    response_or_stream = LLMService.generate_response(
        prompt=analysis_prompt,
        system_prompt=system_instruction,
        chat_history=[],
        model_config=model_config,
        stream=stream
    )

    # 4. Attach disclaimer to output (handling streaming vs non-streaming appropriately)
    if stream:
        def stream_with_disclaimer() -> Generator[str, None, None]:
            buffer = ""
            for chunk in response_or_stream:
                buffer += chunk
                yield chunk
            # Append disclaimer at the end
            disclaimer = prompts.SYSTEM_PROMPT_EN if language == "en" else prompts.SYSTEM_PROMPT_HI
            # We use standard medical disclaimer formatting from medical_guardrails.py
            formatted_disclaimer = MedicalGuardrails.add_disclaimer("", language)
            yield formatted_disclaimer
        return stream_with_disclaimer()
    else:
        analyzed_output = MedicalGuardrails.add_disclaimer(response_or_stream, language)
        return analyzed_output
