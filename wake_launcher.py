import sys
import time
import socket
import threading
import subprocess
from pathlib import Path
import numpy as np
import sounddevice as sd
import speech_recognition as sr

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None

# Prevent duplicate wake launchers from ever running at the same time
_LOCK_SOCKET = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
try:
    _LOCK_SOCKET.bind(("127.0.0.1", 47651))
except OSError:
    sys.exit(0)  # Another instance is already running, exit silently

MAIN_SCRIPT = Path(__file__).parent / "main.py"

WAKE_PHRASES = (
    "hey victor",
    "hi victor",
    "hello victor",
    "a victor",
    "hey picture",
    "hey vector",
    "victor",
)

SAMPLE_RATE = 16000
CHUNK_SECONDS = 2.0

victor_process = None
_tts_engine = None


def _init_tts():
    global _tts_engine
    if pyttsx3 and _tts_engine is None:
        try:
            _tts_engine = pyttsx3.init()
            _tts_engine.setProperty("rate", 175)
            voices = _tts_engine.getProperty("voices")
            if voices:
                _tts_engine.setProperty("voice", voices[0].id)
        except Exception:
            _tts_engine = None


def _speak_async(text: str):
    def _run():
        if not _tts_engine:
            return
        try:
            _tts_engine.say(text)
            _tts_engine.runAndWait()
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()


def _is_victor_running() -> bool:
    global victor_process
    return victor_process is not None and victor_process.poll() is None


def _launch_victor():
    global victor_process
    if _is_victor_running():
        return
    victor_process = subprocess.Popen(
        [sys.executable, str(MAIN_SCRIPT)],
        cwd=str(MAIN_SCRIPT.parent),
    )
    _speak_async("Sollunga Boss, your Victor is here.")


def main():
    _init_tts()
    recognizer = sr.Recognizer()

    while True:
        try:
            if _is_victor_running():
                time.sleep(1.0)
                continue

            recording = sd.rec(
                int(CHUNK_SECONDS * SAMPLE_RATE),
                samplerate=SAMPLE_RATE,
                channels=1,
                dtype="int16",
            )
            sd.wait()

            if np.max(np.abs(recording)) < 450:
                continue

            audio_data = sr.AudioData(recording.tobytes(), SAMPLE_RATE, 2)
            text = recognizer.recognize_google(audio_data, language="en-IN").lower().strip()

            if any(phrase in text for phrase in WAKE_PHRASES):
                _launch_victor()
                time.sleep(2.0)

        except sr.UnknownValueError:
            pass
        except sr.RequestError:
            time.sleep(1.5)
        except KeyboardInterrupt:
            break


if __name__ == "__main__":
    main()