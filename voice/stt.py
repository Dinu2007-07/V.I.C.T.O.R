import io
import wave
import time
import threading
import collections
import numpy as np
import sounddevice as sd
import speech_recognition as sr

SAMPLE_RATE = 16000
CHANNELS = 1
CHUNK_DURATION = 0.08
SILENCE_LIMIT = 0.85        # Balanced: catches full Tanglish sentences without cutting
MAX_RECORD_SECONDS = 10
MIN_SPEECH_CHUNKS = 2

chunk_samples = int(SAMPLE_RATE * CHUNK_DURATION)
recognizer = sr.Recognizer()


class PersistentMic:
    """Background persistent audio stream with fixed ring-buffer & auto-reconnect."""
    def __init__(self):
        self._buffer = collections.deque(maxlen=int(1.2 / CHUNK_DURATION))
        self._queue = collections.deque(maxlen=int(MAX_RECORD_SECONDS / CHUNK_DURATION))
        self._lock = threading.Lock()
        self._running = True
        self._threshold = None
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def _callback(self, indata, frames, time_info, status):
        data = indata.copy()
        with self._lock:
            self._buffer.append(data)
            self._queue.append(data)

    def _run_loop(self):
        while self._running:
            try:
                with sd.InputStream(
                    samplerate=SAMPLE_RATE,
                    channels=CHANNELS,
                    dtype="float32",
                    blocksize=chunk_samples,
                    callback=self._callback,
                ):
                    while self._running:
                        time.sleep(0.2)
            except Exception as e:
                print(f"[Mic Stream Reconnecting]: {e}")
                time.sleep(0.8)

    def get_threshold(self, sample_chunks: list) -> float:
        if self._threshold is not None:
            return self._threshold
        if not sample_chunks:
            return 0.02
        rms_vals = [float(np.sqrt(np.mean(c ** 2))) for c in sample_chunks]
        ambient = max(rms_vals) if rms_vals else 0.01
        self._threshold = max(0.014, min(0.055, ambient * 2.1))
        return self._threshold

    def record_int16(self, is_speaking_fn=None) -> np.ndarray | None:
        frames = []
        pre_buffer = []
        speaking_started = False
        speech_chunks = 0
        silent_chunks = 0
        max_silent_chunks = max(1, int(SILENCE_LIMIT / CHUNK_DURATION))
        max_total_chunks = int(MAX_RECORD_SECONDS / CHUNK_DURATION)

        with self._lock:
            self._queue.clear()
            init_samples = list(self._buffer)[-3:]

        threshold = self.get_threshold(init_samples)
        chunks_read = 0

        while chunks_read < max_total_chunks:
            if is_speaking_fn and is_speaking_fn():
                time.sleep(0.05)
                continue

            with self._lock:
                data = self._queue.popleft() if self._queue else None

            if data is None:
                time.sleep(0.015)
                continue

            chunks_read += 1
            volume = float(np.sqrt(np.mean(data ** 2)))

            if volume > threshold:
                if not speaking_started:
                    frames.extend(pre_buffer)
                    speaking_started = True
                speech_chunks += 1
                silent_chunks = 0
                frames.append(data)
            elif speaking_started:
                silent_chunks += 1
                frames.append(data)
                if silent_chunks >= max_silent_chunks:
                    break
            else:
                pre_buffer.append(data)
                if len(pre_buffer) > 4:
                    pre_buffer.pop(0)

        if not frames or not speaking_started or speech_chunks < MIN_SPEECH_CHUNKS:
            return None

        trim_chunks = max(0, silent_chunks - 2)
        if trim_chunks > 0 and len(frames) > trim_chunks:
            frames = frames[:-trim_chunks]

        audio_np = np.concatenate(frames, axis=0)
        peak = float(np.max(np.abs(audio_np)))
        if peak > 0.001:
            audio_np = (audio_np / peak) * 0.85

        return np.int16(np.clip(audio_np, -1.0, 1.0) * 32767)


_mic = PersistentMic()


def listen_wav_bytes(is_speaking_fn=None) -> bytes | None:
    """Returns crisp in-memory WAV bytes directly for Gemini native audio understanding."""
    audio_int16 = _mic.record_int16(is_speaking_fn=is_speaking_fn)
    if audio_int16 is None:
        return None
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(audio_int16.tobytes())
    return buf.getvalue()


def listen(language: str = "en-IN", is_speaking_fn=None) -> str:
    """Legacy text-only fallback (used for wake word / email prompts)."""
    audio_int16 = _mic.record_int16(is_speaking_fn=is_speaking_fn)
    if audio_int16 is None:
        return ""
    audio = sr.AudioData(audio_int16.tobytes(), SAMPLE_RATE, 2)
    try:
        return recognizer.recognize_google(audio, language=language).strip()
    except Exception:
        return ""