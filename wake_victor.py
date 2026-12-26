import os
import sys
import time
import subprocess
import winsound
import numpy as np
import sounddevice as sd
import speech_recognition as sr

# Smart wake phrases (includes common STT mishearings like "vector", "victory")
WAKE_WORDS = [
    "hey victor",
    "victor wake up",
    "wake up victor",
    "hi victor",
    "hello victor",
    "victor",
    "vector",
    "victory",
]

# Turbo-tuned audio settings (reuses your existing sounddevice + numpy setup!)
SAMPLE_RATE = 16000
CHANNELS = 1
CHUNK_DURATION = 0.1
SILENCE_THRESHOLD = 0.018
SILENCE_LIMIT = 0.45        # Fast cutoff so wake word triggers instantly!
MAX_RECORD_SECONDS = 3.0    # Short window purely for wake phrases

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MAIN_SCRIPT = os.path.join(BASE_DIR, "main.py")

recognizer = sr.Recognizer()


def play_chime():
    """Instant futuristic double-beep feedback when wake word is heard."""
    try:
        winsound.Beep(880, 90)
        winsound.Beep(1320, 120)
    except Exception:
        pass


def is_victor_running(process) -> bool:
    """Checks if main.py is still actively running."""
    return process is not None and process.poll() is None


def record_wake_phrase() -> sr.AudioData | None:
    """Lightweight sounddevice listener tuned for fast wake-word detection."""
    frames = []
    pre_buffer = []
    speaking_started = False
    silent_chunks = 0
    max_silent_chunks = max(1, int(SILENCE_LIMIT / CHUNK_DURATION))
    max_total_chunks = int(MAX_RECORD_SECONDS / CHUNK_DURATION)
    chunk_samples = int(SAMPLE_RATE * CHUNK_DURATION)

    try:
        with sd.InputStream(samplerate=SAMPLE_RATE, channels=CHANNELS, dtype="float32") as stream:
            while True:
                data, _ = stream.read(chunk_samples)
                volume = float(np.sqrt(np.mean(data ** 2)))

                if volume > SILENCE_THRESHOLD:
                    if not speaking_started:
                        frames.extend(pre_buffer)
                        speaking_started = True
                    silent_chunks = 0
                    frames.append(data.copy())
                elif speaking_started:
                    silent_chunks += 1
                    frames.append(data.copy())
                    if silent_chunks >= max_silent_chunks or len(frames) >= max_total_chunks:
                        break
                else:
                    pre_buffer.append(data.copy())
                    if len(pre_buffer) > 4:
                        pre_buffer.pop(0)
    except Exception:
        return None

    if not frames or not speaking_started:
        return None

    audio_np = np.concatenate(frames, axis=0)
    audio_int16 = np.int16(np.clip(audio_np, -1.0, 1.0) * 32767)
    return sr.AudioData(audio_int16.tobytes(), SAMPLE_RATE, 2)


def start_wake_listener():
    print("=" * 52)
    print("  V.I.C.T.O.R  —  FAST WAKE WORD DAEMON ACTIVE")
    print("  Say: 'Hey Victor' or 'Victor wake up' anytime")
    print("  (Press Ctrl + C to stop)")
    print("=" * 52)
    print("[READY]: Standing by on desktop (sounddevice mode)...")

    victor_proc = None

    while True:
        # Pause listener while V.I.C.T.O.R HUD is active (prevents mic conflict)
        if is_victor_running(victor_proc):
            time.sleep(1)
            continue

        try:
            audio = record_wake_phrase()
            if audio is None:
                continue

            text = recognizer.recognize_google(audio, language="en-IN").lower().strip()
            print(f"[HEARD]: {text}")

            if any(word in text for word in WAKE_WORDS):
                print("[WAKE TRIGGERED]: Launching V.I.C.T.O.R!")
                play_chime()
                victor_proc = subprocess.Popen(
                    [sys.executable, MAIN_SCRIPT],
                    cwd=BASE_DIR,
                )
                time.sleep(2)

        except sr.UnknownValueError:
            continue
        except sr.RequestError as e:
            print(f"[NETWORK WAIT]: {e} (retrying...)")
            time.sleep(1.5)
        except KeyboardInterrupt:
            print("\n[SHUTDOWN]: Wake word listener stopped, Boss.")
            break
        except Exception as e:
            print(f"[ERROR]: {e}")
            time.sleep(0.5)


if __name__ == "__main__":
    start_wake_listener()