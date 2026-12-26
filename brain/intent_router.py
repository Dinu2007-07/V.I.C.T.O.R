import os
import json
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash",
]

SYSTEM_PROMPT = """
You are V.I.C.T.O.R's native multilingual Voice & Intent Router.
You understand English, Tamil, and Tanglish (Tamil written/spoken in English mix) effortlessly.
Given either the user's DIRECT VOICE AUDIO or text command (plus the active window title if provided),
output ONLY valid JSON describing the exact desktop action(s) to take.

Supported JSON actions:
1. Open app:        {"action": "open_app", "target": "<app name>", "heard": "<short transcript>"}
2. Close app:       {"action": "close_app", "target": "<app name or 'active'>", "heard": "<short transcript>"}
3. Focus app:       {"action": "focus_app", "target": "<app name>", "heard": "<short transcript>"}
4. Click UI item:   {"action": "click_ui", "element": "<button/tab/link name>", "heard": "<short transcript>"}
5. Press key:       {"action": "press_key", "key": "<enter|escape|space|tab|etc>", "heard": "<short transcript>"}
6. Type text:       {"action": "type_text", "text": "<text to type>", "heard": "<short transcript>"}
7. Take photo:      {"action": "take_photo", "heard": "<short transcript>"}
8. Camera vision:   {"action": "camera_vision", "prompt": "<question>", "heard": "<short transcript>"}
9. Screen vision:   {"action": "screen_vision", "prompt": "<question>", "heard": "<short transcript>"}
10. WhatsApp send:  {"action": "whatsapp_send", "contact": "<name>", "message": "<msg>", "heard": "<short transcript>"}
11. WhatsApp call:  {"action": "whatsapp_call", "contact": "<name>", "heard": "<short transcript>"}
12. Read emails:    {"action": "email_read", "heard": "<short transcript>"}
13. Multi-step:     {"action": "multi", "steps": [<action1>, <action2>], "heard": "<short transcript>"}
14. General chat:   {"action": "chat", "reply": "<concise natural 1-2 sentence reply>", "heard": "<short transcript>"}
15. Unclear audio:  {"action": "clarify", "reply": "Sorry Boss, I didn't catch that clearly. Please repeat.", "heard": ""}

Rules:
- If the audio is just silence, noise, or meaningless coughs, return "action": "clarify" with empty "heard".
- Understand Tanglish naturally:
  - "camera on panni oru photo edu" -> multi: [open_app camera, take_photo]
  - "LinkedIn open panni notifications paaru" -> multi: [open_app linkedin, click_ui notifications]
  - "idhai moodu" / "close it" -> close_app active
  - "Vinod-ku WhatsApp-la Hi anuppu" -> whatsapp_send contact Vinod message Hi
- Keep "reply" concise and friendly (address user as Boss).
"""


def route_intent(text_input: str) -> dict:
    """Text-based intent routing."""
    contents = [SYSTEM_PROMPT, f"User command: {text_input}"]
    return _call_models(contents)


def route_audio_intent(audio_wav_bytes: bytes, active_window: str = "") -> dict:
    """Direct Audio -> Native Gemini Hearing + Intent Routing in a SINGLE fast API call."""
    ctx = f"Active window: {active_window}" if active_window else "Active window: Desktop"
    audio_part = types.Part.from_bytes(data=audio_wav_bytes, mime_type="audio/wav")
    contents = [SYSTEM_PROMPT, ctx, audio_part]
    return _call_models(contents)


def _call_models(contents: list) -> dict:
    for model_name in MODELS:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(
                    temperature=0.1,
                    response_mime_type="application/json",
                ),
            )
            return json.loads(response.text.strip())
        except Exception as e:
            print(f"[IntentRouter {model_name} Error]: {e}")
            continue
    return {"action": "chat", "reply": "I hit a temporary network snag, Boss."}