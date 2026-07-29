"""
speech.py
Speech processing services for MedAssist AI.
Implements:
1. Client-side browser Text-To-Speech (TTS) using Web Speech API.
2. Client-side browser Speech-To-Text (STT) using Web Speech Recognition.
3. Server-side gTTS (Google Text-to-Speech) as an MP3 generator fallback.

Note on Architecture:
Accessing the microphone via local Python libraries (e.g. speech_recognition, PyAudio)
will try to access the server's hardware microphone, causing failures when deployed
to cloud platforms like Streamlit Cloud, Render, or Docker. 
Therefore, client-side browser execution via embedded HTML/JavaScript is the only
production-viable way to support microphone voice input in Streamlit.
"""

import io
import logging
from typing import Optional
import config

logger = logging.getLogger(__name__)

# Try importing gtts
GTTS_AVAILABLE = False
try:
    from gtts import gTTS
    GTTS_AVAILABLE = True
except ImportError:
    logger.warning("gTTS library not found. Server-side text-to-speech fallback will be unavailable.")

# --- SERVER SIDE TTS (gTTS FALLBACK) ---

def generate_tts_audio_bytes(text: str, lang: str = "en") -> Optional[bytes]:
    """
    Generates TTS audio bytes (MP3 format) using Google TTS.
    Ideal for playing audio using st.audio(bytes, format="audio/mp3").
    """
    if not GTTS_AVAILABLE:
        logger.warning("gTTS is not available. Skipping audio generation.")
        return None
    try:
        # Standardize language codes for gTTS
        gtts_lang = "hi" if lang == "hi" else "en"
        
        # Clean text from Markdown markers (like **, *, #) to improve pronunciation flow
        clean_text = text.replace("**", "").replace("*", "").replace("#", "").strip()
        
        # Limit text size to prevent long loading times
        if len(clean_text) > 400:
            clean_text = clean_text[:400] + "..."
            
        logger.info(f"Generating gTTS audio bytes for text (lang={gtts_lang})")
        
        fp = io.BytesIO()
        tts = gTTS(text=clean_text, lang=gtts_lang, slow=False)
        tts.write_to_fp(fp)
        fp.seek(0)
        
        return fp.read()
    except Exception as e:
        logger.error(f"gTTS audio generation failed: {e}")
        return None

# --- CLIENT SIDE BROWSER SPEECH SYNTHESIS (TTS) ---

def get_tts_html(text: str, lang: str = "en") -> str:
    """
    Generates an HTML/JS snippet that triggers client-side Speech Synthesis.
    Rendered via st.components.v1.html(html, height=0) to play audio instantly.
    """
    # Clean text for JS consumption (escape quotes and remove newlines)
    clean_text = text.replace("**", "").replace("*", "").replace("#", "")
    clean_text = clean_text.replace("'", "\\'").replace('"', '\\"').replace("\n", " ")
    
    js_lang = "hi-IN" if lang == "hi" else "en-US"
    
    html_code = f"""
    <script>
        if ('speechSynthesis' in window) {{
            // Cancel any active speech first
            window.speechSynthesis.cancel();
            
            const utterance = new SpeechSynthesisUtterance('{clean_text}');
            utterance.lang = '{js_lang}';
            utterance.rate = 1.0;
            utterance.pitch = 1.0;
            
            window.speechSynthesis.speak(utterance);
        }} else {{
            console.error("Text-to-speech is not supported in this browser.");
        }}
    </script>
    """
    return html_code

# --- CLIENT SIDE BROWSER SPEECH RECOGNITION (STT) ---

def get_stt_html() -> str:
    """
    Generates a beautiful glassmorphic HTML/JS widget containing a microphone button.
    Uses HTML5 webkitSpeechRecognition. Output is rendered inside Streamlit,
    allowing users to dictate symptoms/questions and copy the text with one click.
    """
    html_code = """
    <div id="stt-container" style="
        font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
        background: rgba(255, 255, 255, 0.08);
        backdrop-filter: blur(10px);
        -webkit-backdrop-filter: blur(10px);
        border: 1px solid rgba(255, 255, 255, 0.15);
        border-radius: 12px;
        padding: 15px;
        color: white;
        text-align: center;
        max-width: 400px;
        margin: 10px auto;
    ">
        <h4 style="margin-top: 0; margin-bottom: 10px; font-weight: 500; font-size: 14px;">Voice Assistant / आवाज़ सहायक</h4>
        
        <button id="mic-btn" style="
            background: linear-gradient(135deg, #007bff, #00d2ff);
            border: none;
            border-radius: 50%;
            width: 55px;
            height: 55px;
            cursor: pointer;
            outline: none;
            box-shadow: 0 4px 15px rgba(0, 123, 255, 0.4);
            transition: all 0.3s ease;
            position: relative;
        ">
            <svg id="mic-icon" viewBox="0 0 24 24" width="26" height="26" fill="white" style="vertical-align: middle;">
                <path d="M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3z"/>
                <path d="M17 11c0 2.76-2.24 5-5 5s-5-2.24-5-5H5c0 3.53 2.61 6.43 6 6.92V21h2v-3.08c3.39-.49 6-3.39 6-6.92h-2z"/>
            </svg>
            <div id="pulse-ring" style="
                display: none;
                position: absolute;
                top: -5px;
                left: -5px;
                right: -5px;
                bottom: -5px;
                border: 3px solid #00d2ff;
                border-radius: 50%;
                animation: pulse 1.5s infinite;
            "></div>
        </button>
        
        <p id="status" style="font-size: 12px; margin: 10px 0; color: #b0c4de;">Click the mic to speak / बोलने के लिए माइक पर क्लिक करें</p>
        
        <textarea id="result-box" readonly style="
            width: 100%;
            height: 70px;
            background: rgba(0, 0, 0, 0.2);
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 6px;
            padding: 8px;
            color: white;
            font-size: 13px;
            resize: none;
            box-sizing: border-box;
            margin-bottom: 10px;
            text-align: left;
        " placeholder="Your speech will appear here..."></textarea>
        
        <button id="copy-btn" style="
            background: rgba(255, 255, 255, 0.15);
            color: white;
            border: 1px solid rgba(255, 255, 255, 0.2);
            padding: 6px 12px;
            border-radius: 4px;
            cursor: pointer;
            font-size: 12px;
            transition: background 0.2s;
        ">Copy Text / कॉपी करें</button>
    </div>

    <style>
        @keyframes pulse {
            0% { transform: scale(0.95); opacity: 0.8; }
            50% { transform: scale(1.08); opacity: 0.4; }
            100% { transform: scale(1.2); opacity: 0; }
        }
        #mic-btn:hover {
            transform: scale(1.05);
            box-shadow: 0 6px 20px rgba(0, 123, 255, 0.6);
        }
        #copy-btn:hover {
            background: rgba(255, 255, 255, 0.25);
        }
    </style>

    <script>
        const micBtn = document.getElementById('mic-btn');
        const pulseRing = document.getElementById('pulse-ring');
        const statusText = document.getElementById('status');
        const resultBox = document.getElementById('result-box');
        const copyBtn = document.getElementById('copy-btn');
        
        let recognition;
        let isRecording = false;

        // Initialize Speech Recognition
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        
        if (SpeechRecognition) {
            recognition = new SpeechRecognition();
            recognition.continuous = false;
            // Support both English and Hindi auto-detection or fallback
            recognition.lang = 'en-US'; 
            recognition.interimResults = false;
            
            recognition.onstart = () => {
                isRecording = true;
                pulseRing.style.display = 'block';
                statusText.innerText = "Listening... speak now / सुन रहे हैं... बोलिए";
                statusText.style.color = '#28a745';
            };
            
            recognition.onerror = (event) => {
                console.error("Speech Recognition Error:", event.error);
                statusText.innerText = "Error: " + event.error;
                statusText.style.color = '#dc3545';
                stopRecording();
            };
            
            recognition.onend = () => {
                stopRecording();
            };
            
            recognition.onresult = (event) => {
                const transcript = event.results[0][0].transcript;
                resultBox.value = transcript;
                statusText.innerText = "Speech recognized / आवाज़ पहचानी गई!";
                statusText.style.color = '#00d2ff';
                
                // Write to clipboard immediately for ease of use
                navigator.clipboard.writeText(transcript).catch(err => {
                    console.log('Could not auto-copy: ', err);
                });
            };
        } else {
            statusText.innerText = "Speech Recognition not supported in this browser.";
            statusText.style.color = '#dc3545';
            micBtn.disabled = true;
            micBtn.style.opacity = '0.5';
        }

        function stopRecording() {
            isRecording = false;
            pulseRing.style.display = 'none';
            if (statusText.innerText.indexOf("recognized") === -1 && statusText.innerText.indexOf("Error") === -1) {
                statusText.innerText = "Click the mic to speak / बोलने के लिए माइक पर क्लिक करें";
                statusText.style.color = '#b0c4de';
            }
        }

        micBtn.onclick = () => {
            if (!recognition) return;
            if (isRecording) {
                recognition.stop();
            } else {
                resultBox.value = '';
                // Check parent language settings if possible or default to English
                // Try to detect if the page is in Hindi (by checking URL or document tags, fallback to en)
                try {
                    const params = new URLSearchParams(window.location.search);
                    if (window.parent && window.parent.location) {
                        // cross-origin limits might block directly reading URL, but we try
                    }
                } catch(e) {}
                
                // Let's toggle language list if needed, or default
                recognition.start();
            }
        };

        copyBtn.onclick = () => {
            if (resultBox.value) {
                navigator.clipboard.writeText(resultBox.value)
                    .then(() => {
                        const oldText = copyBtn.innerText;
                        copyBtn.innerText = "Copied! / कॉपी हुआ!";
                        copyBtn.style.background = '#28a745';
                        setTimeout(() => {
                            copyBtn.innerText = oldText;
                            copyBtn.style.background = 'rgba(255, 255, 255, 0.15)';
                        }, 1500);
                    })
                    .catch(err => {
                        alert('Failed to copy text: ' + err);
                    });
            }
        };
    </script>
    """
    return html_code
