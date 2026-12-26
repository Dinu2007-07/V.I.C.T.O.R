import time
import subprocess
import sys
from pathlib import Path
import numpy as np
import sounddevice as sd

# Settings — tune CLAP_THRESHOLD if your mic is too sensitive or too quiet
CLAP_THRESHOLD = 0.25       # Loudness level (0.15 = soft clap, 0.35 = loud clap)
DOUBLE_CLAP_WINDOW = 1.0    # Max seconds between 1st and 2nd clap
MIN_GAP = 0.15              # Ignore echo from the same single clap
COOLDOWN = 5.0              # Seconds to wait after launching V.I.C.T.O.R

MAIN_SCRIPT = Path(__file__).parent / "main.py"

last_clap_time = 0.0
clap_count = 0
last_launch_time = 0.0
victor_process = None


def _is_victor_running() -> bool:
    global victor_process
    return victor_process is not None and victor_process.poll() is None


def _launch_victor():
    global victor_process, last_launch_time
    if _is_victor_running():
        print("[CLAP]: V.I.C.T.O.R is already running, Boss.")
        return
    print("\n[CLAP DETECTED]: Launching V.I.C.T.O.R...")
    victor_process = subprocess.Popen(
        [sys.executable, str(MAIN_SCRIPT)],
        cwd=str(MAIN_SCRIPT.parent),
    )
    last_launch_time = time.time()


def audio_callback(indata, frames, time_info, status):
    global last_clap_time, clap_count
    now = time.time()

    # Skip if recently launched or V.I.C.T.O.R is already open
    if (now - last_launch_time) < COOLDOWN or _is_victor_running():
        return

    # Peak amplitude of the current audio chunk
    peak = float(np.max(np.abs(indata)))

    if peak > CLAP_THRESHOLD:
        gap = now - last_clap_time
        if gap < MIN_GAP:
            return  # Same clap echo

        if gap <= DOUBLE_CLAP_WINDOW:
            clap_count += 1
        else:
            clap_count = 1

        last_clap_time = now
        print(f"[CLAP]: Detected clap #{clap_count} (level: {peak:.2f})")

        if clap_count >= 2:
            clap_count = 0
            _launch_victor()


def main():
    print("==========================================")
    print("  V.I.C.T.O.R Clap Launcher Active")
    print("  Clap TWICE (within 1s) to launch.")
    print("  Press Ctrl + C to stop.")
    print("==========================================")

    with sd.InputStream(callback=audio_callback, channels=1, samplerate=44100, blocksize=2048):
        try:
            while True:
                time.sleep(0.2)
        except KeyboardInterrupt:
            print("\n[CLAP]: Launcher stopped.")


if __name__ == "__main__":
    main()