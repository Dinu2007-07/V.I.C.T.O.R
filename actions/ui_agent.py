import os
import io
import json
import time
import ctypes
from dotenv import load_dotenv
from google import genai
from google.genai import types
from PIL import Image
import mss

try:
    import pyautogui
    pyautogui.FAILSAFE = False
except ImportError:
    pyautogui = None

try:
    import pyperclip
except ImportError:
    pyperclip = None

# Fix Windows 125%/150% Display Scaling coordinate mismatch
try:
    ctypes.windll.user32.SetProcessDPIAware()
except Exception:
    pass

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash",
]


def _capture_fast_jpeg() -> tuple[bytes, int, int]:
    """Captures screen directly in RAM using mss and compresses to fast JPEG (zero disk I/O)."""
    with mss.mss() as sct:
        monitor = sct.monitors[1]
        raw = sct.grab(monitor)
        img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
        orig_w, orig_h = img.size

    # Downscale only for faster API upload; coordinates are normalized 0-1000 so mapping stays exact
    img.thumbnail((1280, 1280))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=70)
    return buf.getvalue(), orig_w, orig_h


def _paste_text(text: str):
    if pyperclip and pyautogui:
        pyperclip.copy(text)
        pyautogui.hotkey("ctrl", "v")
    elif pyautogui:
        pyautogui.write(text, interval=0.015)


def execute_visual_action(instruction: str) -> str:
    """
    Captures live screen in RAM, gets exact normalized 0-1000 coordinates from Gemini Vision,
    and executes DPI-accurate click/double_click/type with zero disk writes.
    """
    if not pyautogui:
        return "PyAutoGUI is missing, Boss."

    try:
        jpeg_bytes, screen_w, screen_h = _capture_fast_jpeg()

        prompt = f"""
You are a precise Windows UI automation agent.
Look at the screenshot and locate the exact UI element to fulfill: "{instruction}"

Return ONLY valid JSON:
{{
  "action": "click" | "double_click" | "type" | "not_found",
  "x": <integer 0 to 1000, horizontal center of target element>,
  "y": <integer 0 to 1000, vertical center of target element>,
  "text": "<text to type if action is 'type', else empty string>",
  "reason": "<short 1-sentence description of the element>"
}}

If the target element is NOT clearly visible on screen, return "action": "not_found".
"""
        img_part = types.Part.from_bytes(data=jpeg_bytes, mime_type="image/jpeg")

        data = None
        last_err = None
        for model_name in MODELS:
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=[img_part, prompt],
                    config=types.GenerateContentConfig(
                        temperature=0.0,
                        response_mime_type="application/json",
                    ),
                )
                data = json.loads(response.text.strip())
                break
            except Exception as e:
                last_err = e
                continue

        if not data:
            print(f"[UI Agent Model Error]: {last_err}")
            return "Could not analyze the screen UI right now, Boss."

        action = data.get("action", "not_found")
        reason = data.get("reason", "Could not locate that on screen.")

        if action == "not_found":
            return f"Boss, I looked at the screen but {reason}"

        norm_x = max(0, min(1000, int(data.get("x", 500))))
        norm_y = max(0, min(1000, int(data.get("y", 500))))
        real_x = int((norm_x / 1000) * screen_w)
        real_y = int((norm_y / 1000) * screen_h)

        if action == "click":
            pyautogui.click(real_x, real_y)
            return f"Clicked it, Boss. {reason}"

        if action == "double_click":
            pyautogui.doubleClick(real_x, real_y)
            return f"Double clicked it, Boss. {reason}"

        if action == "type":
            pyautogui.click(real_x, real_y)
            time.sleep(0.15)
            text_to_type = data.get("text", "")
            if text_to_type:
                _paste_text(text_to_type)
                pyautogui.press("enter")
            return f"Typed '{text_to_type}', Boss."

        return "Unsupported visual action, Boss."

    except Exception as e:
        print(f"[UI Agent Error]: {e}")
        return "I hit an error while reading the screen UI, Boss."