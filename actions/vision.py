import os
import io
import json
import time
import base64
import tempfile
import subprocess
import cv2
import mss
from PIL import Image
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

MODELS = [
    "gemini-flash-lite-latest",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash-lite",
]


def _image_to_base64(img: Image.Image) -> str:
    """Compresses image so upload is super fast on 5G hotspot."""
    img.thumbnail((1024, 1024))
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG", quality=75)
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


def _ask_gemini_vision(img: Image.Image, prompt: str) -> str:
    """Uses native Windows curl.exe to bypass Python urllib3/DNS/DLL issues."""
    if not API_KEY:
        return "GEMINI_API_KEY missing in .env file, Boss."

    b64_img = _image_to_base64(img)
    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": f"{prompt} Keep the reply concise (2-3 sentences), suitable for voice output."
                    },
                    {
                        "inline_data": {
                            "mime_type": "image/jpeg",
                            "data": b64_img,
                        }
                    },
                ]
            }
        ]
    }

    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as tmp:
        json.dump(payload, tmp)
        tmp_path = tmp.name

    try:
        last_error = ""
        for model in MODELS:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model}:generateContent?key={API_KEY}"
            )
            try:
                result = subprocess.run(
                    [
                        "curl.exe",
                        "-sS",
                        "-X", "POST",
                        "-H", "Content-Type: application/json",
                        "--max-time", "30",
                        "-d", f"@{tmp_path}",
                        url,
                    ],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=35,
                )
                if result.returncode != 0:
                    last_error = result.stderr.strip() or f"curl failed ({result.returncode})"
                    time.sleep(0.5)
                    continue

                data = json.loads(result.stdout)
                if "error" in data:
                    code = data["error"].get("code")
                    msg = data["error"].get("message", "Unknown API error")
                    last_error = f"{model} ({code}): {msg}"
                    if code == 404:
                        continue  # Try next model
                    return f"Vision API error: {last_error}"

                return data["candidates"][0]["content"]["parts"][0]["text"].strip()
            except Exception as e:
                last_error = str(e)
                time.sleep(0.5)

        return f"Vision API failed: {last_error}"
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def _capture_screen() -> Image.Image:
    with mss.mss() as sct:
        monitor = sct.monitors[1]
        screenshot = sct.grab(monitor)
        return Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")


def _capture_camera() -> Image.Image | None:
    """Safely captures a single frame using Windows DirectShow (CAP_DSHOW) with fallback."""
    backends = [cv2.CAP_DSHOW, cv2.CAP_ANY]
    indices = [0, 1]

    for index in indices:
        for backend in backends:
            cap = None
            try:
                cap = cv2.VideoCapture(index, backend)
                if not cap.isOpened():
                    continue

                # Warm up camera sensor so the frame isn't black
                ret, frame = False, None
                for _ in range(5):
                    ret, frame = cap.read()
                    time.sleep(0.05)

                if ret and frame is not None:
                    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    return Image.fromarray(rgb_frame)
            except Exception as e:
                print(f"[Camera Attempt idx={index}, backend={backend} Error]: {e}")
            finally:
                if cap is not None:
                    cap.release()

    return None


def analyze_screen(prompt: str = "Describe what is on my screen clearly and briefly.") -> str:
    try:
        img = _capture_screen()
        return _ask_gemini_vision(img, prompt)
    except Exception as e:
        return f"Screen vision error: {e}"


def analyze_camera(prompt: str = "Describe what you see in front of the camera clearly and briefly.") -> str:
    try:
        img = _capture_camera()
        if img is None:
            return "Could not access the webcam, Boss. Please check Windows Camera privacy settings or close other apps using it."
        return _ask_gemini_vision(img, prompt)
    except Exception as e:
        return f"Camera vision error: {e}"