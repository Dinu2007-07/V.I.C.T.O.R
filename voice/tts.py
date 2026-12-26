import os
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import asyncio
import tempfile
import edge_tts
import pygame

# Best clarity + commanding authority (back to ChristopherNeural)
VOICE_EN = "en-US-ChristopherNeural"
VOICE_TA = "ta-IN-ValluvarNeural"

# Clean Doom tuning: bold & deep without sounding muffled
# Clean, bold Doom tone at natural human conversation speed
RATE_EN = "+10%"
PITCH_EN = "-12Hz"
RATE_TA = "+8%"
PITCH_TA = "-10Hz"


def _detect_voice_and_tuning(text: str):
    """Use Tamil neural voice if Tamil characters are present, else bold English voice."""
    for ch in text:
        if "\u0B80" <= ch <= "\u0BFF":
            return VOICE_TA, RATE_TA, PITCH_TA
    return VOICE_EN, RATE_EN, PITCH_EN


async def _generate_audio(text: str, out_path: str, voice: str, rate: str, pitch: str):
    communicate = edge_tts.Communicate(text, voice=voice, rate=rate, pitch=pitch)
    await communicate.save(out_path)


def speak(text: str):
    if not text or not text.strip():
        return

    voice, rate, pitch = _detect_voice_and_tuning(text)
    temp_file = None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as f:
            temp_file = f.name

        asyncio.run(_generate_audio(text.strip(), temp_file, voice, rate, pitch))

        pygame.mixer.init()
        pygame.mixer.music.set_volume(1.0)
        pygame.mixer.music.load(temp_file)
        pygame.mixer.music.play()

        while pygame.mixer.music.get_busy():
            pygame.time.Clock().tick(20)

        pygame.mixer.music.unload()
        pygame.mixer.quit()
    except Exception as e:
        print(f"[TTS Error]: {e}")
    finally:
        if temp_file and os.path.exists(temp_file):
            try:
                os.remove(temp_file)
            except Exception:
                pass


if __name__ == "__main__":
    speak("Yes Boss, your Victor is here. All systems are under my command.")