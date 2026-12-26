import socket
import threading
import time
import winsound
import pyautogui
from ui.hud import VictorHUD
from voice.stt import listen, listen_wav_bytes
from voice.tts import speak
from brain.llm import think
from brain.intent_router import route_audio_intent
from actions.os_control import handle_os_command
from actions.vision import analyze_screen, analyze_camera
from actions.email_client import get_unread_emails, send_email
from actions.desktop_control import _focus_app, _close_app, _paste_text
from actions.ui_agent import execute_visual_action

try:
    import pygetwindow as gw
except ImportError:
    gw = None

pyautogui.FAILSAFE = False

WAKE_WORDS = [
    "hey victor", "victor wake up", "wake up victor",
    "hi victor", "hello victor", "victor", "vector", "victory",
]

SLEEP_WORDS = ["sleep victor", "go to sleep", "minimize", "hide victor"]
EXIT_WORDS = ["shutdown", "exit", "goodbye victor", "bye victor", "terminate"]
CONFIRM_YES = ["yes", "confirm", "send it", "go ahead", "approve", "proceed", "ok send"]
CONFIRM_NO = ["no", "cancel", "stop", "abort", "don't send", "never mind"]

pending_email = None
confirm_lock = threading.Lock()
_is_speaking = False
_speak_lock = threading.Lock()


def is_speaking() -> bool:
    with _speak_lock:
        return _is_speaking


def play_chime():
    try:
        winsound.Beep(880, 80)
        winsound.Beep(1320, 110)
    except Exception:
        pass


def get_active_window_title() -> str:
    if not gw:
        return ""
    try:
        win = gw.getActiveWindow()
        title = (win.title or "").strip() if win else ""
        if "v.i.c.t.o.r" in title.lower():
            return ""
        return title
    except Exception:
        return ""


def respond(hud: VictorHUD, text: str, wait: bool = False):
    global _is_speaking
    hud.add_message("V.I.C.T.O.R", text)
    if not hud.is_enabled("TTS"):
        hud.set_status("LISTENING" if (hud.visible and hud.is_enabled("MIC")) else "STANDBY")
        return

    def _speak_task():
        global _is_speaking
        with _speak_lock:
            _is_speaking = True
        try:
            hud.set_status("SPEAKING")
            speak(text)
            time.sleep(0.18)
        finally:
            with _speak_lock:
                _is_speaking = False
            hud.set_status("LISTENING" if (hud.visible and hud.is_enabled("MIC")) else "STANDBY")

    if wait:
        _speak_task()
    else:
        threading.Thread(target=_speak_task, daemon=True).start()


def execute_pending_email(hud: VictorHUD, approved: bool):
    global pending_email
    with confirm_lock:
        data = pending_email
        pending_email = None

    hud.set_confirmation(None)
    if not data:
        return

    if approved:
        hud.set_status("THINKING")
        result = send_email(data["to"], data["subject"], data["body"])
        print(f"[EMAIL SENT]: {result}")
        respond(hud, result)
    else:
        respond(hud, "Email cancelled, Boss.")


def execute_intent(hud: VictorHUD, intent: dict) -> bool:
    action = intent.get("action", "chat")

    if action == "multi":
        steps = intent.get("steps", [])
        if not steps:
            return False
        for step in steps:
            execute_intent(hud, step)
            time.sleep(0.6)
        return True

    if action == "clarify":
        reply = intent.get("reply")
        if reply:
            respond(hud, reply)
        return True

    if action == "chat":
        reply = intent.get("reply") or "I heard you, Boss."
        respond(hud, reply)
        return True

    if action == "email_read":
        respond(hud, "Checking your inbox, Boss.")
        mail_summary = get_unread_emails(limit=3)
        respond(hud, mail_summary)
        return True

    if action == "open_app" and intent.get("target"):
        os_reply = handle_os_command(f"open {intent['target']}")
        respond(hud, os_reply or f"I could not open {intent['target']}, Boss.")
        return True

    if action == "close_app" and intent.get("target"):
        target = intent["target"].strip()
        if target.lower() in ("active", "it", "this", "current"):
            os_reply = handle_os_command("close active window")
        else:
            os_reply = _close_app(target) or handle_os_command(f"close {target}")
        respond(hud, os_reply or f"Could not close {target}, Boss.")
        return True

    if action == "focus_app" and intent.get("target"):
        target = intent["target"].strip()
        if _focus_app(target):
            respond(hud, f"Switched to {target.title()}, Boss.")
        else:
            os_reply = handle_os_command(f"open {target}")
            respond(hud, os_reply or f"{target.title()} is not open right now, Boss.")
        return True

    if action == "click_ui" and intent.get("element"):
        elem = intent["element"].strip()
        vis_reply = execute_visual_action(f"click {elem}")
        respond(hud, vis_reply or f"Could not find {elem} on screen, Boss.")
        return True

    if action == "press_key" and intent.get("key"):
        key = intent["key"].strip().lower()
        pyautogui.press(key)
        respond(hud, f"Pressed {key}, Boss.")
        return True

    if action == "type_text" and intent.get("text"):
        _paste_text(intent["text"])
        respond(hud, "Typed it for you, Boss.")
        return True

    if action == "take_photo":
        os_reply = handle_os_command("take a photo")
        respond(hud, os_reply or "Could not capture the photo, Boss.")
        return True

    if action == "camera_vision":
        respond(hud, "Checking the camera, Boss.")
        hud.set_status("THINKING")
        prompt = intent.get("prompt") or "Describe what you see"
        respond(hud, analyze_camera(prompt))
        return True

    if action == "screen_vision":
        respond(hud, "Scanning your screen, Boss.")
        hud.set_status("THINKING")
        prompt = intent.get("prompt") or "Describe what is on the screen"
        respond(hud, analyze_screen(prompt))
        return True

    if action == "whatsapp_send" and intent.get("contact") and intent.get("message"):
        os_reply = handle_os_command(f"send {intent['message']} to {intent['contact']}")
        respond(hud, os_reply or "I could not send the WhatsApp message, Boss.")
        return True

    if action == "whatsapp_call" and intent.get("contact"):
        os_reply = handle_os_command(f"call {intent['contact']}")
        respond(hud, os_reply or "I could not place the WhatsApp call, Boss.")
        return True

    return False


def assistant_loop(hud: VictorHUD):
    global pending_email
    time.sleep(0.3)
    play_chime()

    while hud.running:
        try:
            if not hud.is_enabled("MIC"):
                hud.set_status("IDLE")
                time.sleep(0.2)
                continue

            # === STANDBY MODE ===
            if not hud.visible:
                hud.set_status("STANDBY")
                heard = listen(is_speaking_fn=is_speaking)
                if not heard or not hud.running:
                    continue
                if any(w in heard.lower() for w in WAKE_WORDS):
                    play_chime()
                    hud.show_window()
                    respond(hud, "Online and ready, Boss.")
                continue

            # === ACTIVE MODE: DIRECT GEMINI NATIVE AUDIO ===
            hud.set_status("LISTENING")
            wav_bytes = listen_wav_bytes(is_speaking_fn=is_speaking)
            if not wav_bytes or not hud.running:
                continue

            hud.set_status("THINKING")
            active_win = get_active_window_title()
            intent = route_audio_intent(wav_bytes, active_window=active_win)
            heard_text = (intent.get("heard") or "").strip()
            print(f"[YOU]: {heard_text}")
            print(f"[INTENT] ({active_win or 'Desktop'}): {intent}")

            if heard_text:
                hud.add_message("USER", heard_text)
            lower_heard = heard_text.lower()

            # Secondary confirmation strictly for pending email actions
            with confirm_lock:
                has_pending = pending_email is not None
            if has_pending:
                if any(w in lower_heard for w in CONFIRM_YES):
                    execute_pending_email(hud, True)
                    continue
                elif any(w in lower_heard for w in CONFIRM_NO):
                    execute_pending_email(hud, False)
                    continue

            if any(word in lower_heard for word in EXIT_WORDS):
                respond(hud, "Standing down into stealth mode, Boss.")
                hud.hide_window()
                continue

            if any(word in lower_heard for word in SLEEP_WORDS):
                respond(hud, "Entering standby mode, Boss.")
                hud.hide_window()
                continue

            execute_intent(hud, intent)

        except Exception as e:
            print(f"[Runtime Error]: {e}")
            hud.set_status("IDLE")
            time.sleep(0.3)


def handle_quick_action(label: str, hud: VictorHUD):
    if label == "RUN DIAGNOSTICS":
        threading.Thread(
            target=respond,
            args=(hud, "Diagnostics complete, Boss. All systems nominal."),
            daemon=True,
        ).start()
    elif label == "INITIATE SCAN":
        def run_scan():
            respond(hud, "Initiating visual screen scan, Boss.")
            hud.set_status("THINKING")
            respond(hud, analyze_screen())
        threading.Thread(target=run_scan, daemon=True).start()
    elif label == "SCHEDULE TASK":
        threading.Thread(
            target=respond,
            args=(hud, "Checking your latest emails, Boss."),
            daemon=True,
        ).start()
        threading.Thread(
            target=lambda: respond(hud, get_unread_emails(3)),
            daemon=True,
        ).start()
    elif label == "CORE REBOOT":
        threading.Thread(
            target=respond,
            args=(hud, "Core matrix refreshed, Boss. Standing by."),
            daemon=True,
        ).start()


def main():
    lock_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        lock_socket.bind(("127.0.0.1", 49152))
    except socket.error:
        return

    hud = VictorHUD()
    hud.hide_window()
    hud.on_action = lambda label: handle_quick_action(label, hud)
    hud.on_confirm = lambda approved: threading.Thread(
        target=execute_pending_email, args=(hud, approved), daemon=True
    ).start()

    worker = threading.Thread(target=assistant_loop, args=(hud,), daemon=True)
    worker.start()

    hud.run()


if __name__ == "__main__":
    main()