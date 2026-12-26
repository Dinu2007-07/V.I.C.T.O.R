import re
import time
import subprocess
import webbrowser
import urllib.parse
import ctypes
from datetime import datetime
from pathlib import Path

try:
    import pywhatkit
except ImportError:
    pywhatkit = None

try:
    import pyautogui
    pyautogui.FAILSAFE = False
except ImportError:
    pyautogui = None

try:
    import pyperclip
except ImportError:
    pyperclip = None

try:
    import psutil
except ImportError:
    psutil = None

try:
    import screen_brightness_control as sbc
except ImportError:
    sbc = None

from brain.llm import analyze_screen
from actions.desktop_control import (
    handle_desktop_control,
    _open_via_start_menu,
    _focus_app,
    _find_window,
)
from actions.ui_agent import execute_visual_action

try:
    from actions.email_control import handle_email_command
except ImportError:
    handle_email_command = None

# Optional STT auto-correction for frequent contacts
CONTACT_ALIASES = {
    "vinod": "Vinoth",
    "vinodh": "Vinoth",
    "ashwin": "Aswin",
    "ash vin": "Aswin",
    "santosh": "Santhosh",
}

APP_COMMANDS = {
    "chrome": ["start", "chrome"],
    "google chrome": ["start", "chrome"],
    "vs code": ["code"],
    "vscode": ["code"],
    "visual studio code": ["code"],
    "notepad": ["notepad"],
    "calculator": ["calc"],
    "calc": ["calc"],
    "file explorer": ["explorer"],
    "explorer": ["explorer"],
    "terminal": ["wt"],
    "powershell": ["start", "powershell"],
    "cmd": ["start", "cmd"],
    "task manager": ["taskmgr"],
    "settings": ["start", "ms-settings:"],
    "camera": ["start", "microsoft.windows.camera:"],
    "whatsapp": ["start", "whatsapp:"],
    "linkedin": "START_MENU",
}

PROCESS_NAMES = {
    "chrome": "chrome.exe",
    "google chrome": "chrome.exe",
    "vs code": "Code.exe",
    "vscode": "Code.exe",
    "notepad": "notepad.exe",
    "calculator": "CalculatorApp.exe",
    "calc": "CalculatorApp.exe",
    "camera": "WindowsCamera.exe",
    "whatsapp": "WhatsApp.exe",
}

WEBSITES = {
    "youtube": "https://www.youtube.com",
    "github": "https://github.com",
    "gmail": "https://mail.google.com",
    "instagram messages": "https://www.instagram.com/direct/inbox/",
    "instagram": "https://www.instagram.com",
    "chatgpt": "https://chatgpt.com",
    "google": "https://www.google.com",
}

VK_CONTROL = 0x11
VK_W = 0x57
VK_MENU = 0x12
VK_TAB = 0x09
VK_LWIN = 0x5B
VK_DOWN = 0x28
VK_UP = 0x26
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF


def _press_vk(vk_code: int, times: int = 1):
    for _ in range(times):
        ctypes.windll.user32.keybd_event(vk_code, 0, 0, 0)
        ctypes.windll.user32.keybd_event(vk_code, 0, 2, 0)


def _press_hotkey(vk1: int, vk2: int):
    ctypes.windll.user32.keybd_event(vk1, 0, 0, 0)
    ctypes.windll.user32.keybd_event(vk2, 0, 0, 0)
    ctypes.windll.user32.keybd_event(vk2, 0, 2, 0)
    ctypes.windll.user32.keybd_event(vk1, 0, 2, 0)


def _paste_or_type(text: str):
    if pyperclip and pyautogui:
        pyperclip.copy(text)
        pyautogui.hotkey("ctrl", "v")
    elif pyautogui:
        pyautogui.write(text, interval=0.03)


def _close_active_tab():
    _press_hotkey(VK_CONTROL, VK_W)


def _focus_victor_hud():
    ps_cmd = (
        "$wshell = New-Object -ComObject WScript.Shell; "
        "$wshell.AppActivate('V.I.C.T.O.R')"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_cmd],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _get_desktop_dir() -> Path:
    onedrive_desktop = Path.home() / "OneDrive" / "Desktop"
    if onedrive_desktop.exists():
        return onedrive_desktop
    normal_desktop = Path.home() / "Desktop"
    normal_desktop.mkdir(parents=True, exist_ok=True)
    return normal_desktop


def _take_screenshot(save_path: Path | None = None) -> Path:
    if save_path is None:
        desktop = _get_desktop_dir()
        filename = f"victor_shot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        save_path = desktop / filename
    ps_cmd = (
        "Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
        "$b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds; "
        "$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height; "
        "$g = [System.Drawing.Graphics]::FromImage($bmp); "
        "$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size); "
        f"$bmp.Save('{save_path}'); $g.Dispose(); $bmp.Dispose()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], check=True)
    return save_path


def _open_whatsapp_chat(contact: str) -> bool:
    if not pyautogui:
        return False
    search_name = CONTACT_ALIASES.get(contact.lower().strip(), contact.strip())
    subprocess.Popen(["start", "whatsapp:"], shell=True)
    time.sleep(3.5)
    pyautogui.hotkey("ctrl", "f")
    time.sleep(0.4)
    pyautogui.hotkey("ctrl", "a")
    pyautogui.press("backspace")
    _paste_or_type(search_name)
    time.sleep(1.5)
    pyautogui.press("down")
    time.sleep(0.25)
    pyautogui.press("enter")
    time.sleep(1.0)
    return True


def _send_whatsapp_desktop(contact: str, message: str) -> bool:
    try:
        if not _open_whatsapp_chat(contact):
            return False
        _paste_or_type(message)
        time.sleep(0.25)
        pyautogui.press("enter")
        return True
    except Exception as e:
        print(f"[WhatsApp Send Error]: {e}")
        return False


def _call_whatsapp_desktop(contact: str) -> bool:
    try:
        if not _open_whatsapp_chat(contact):
            return False
        w, h = pyautogui.size()
        pyautogui.hotkey("ctrl", "shift", "c")
        time.sleep(0.4)
        call_x = int(w * 0.90)
        call_y = int(h * 0.085)
        pyautogui.click(call_x, call_y)
        return True
    except Exception as e:
        print(f"[WhatsApp Call Error]: {e}")
        return False


def _get_system_stats(query: str) -> str:
    if not psutil:
        return "psutil is not installed yet, Boss. Run pip install psutil."
    parts = []
    if any(w in query for w in ("battery", "charge", "power", "status", "stats")):
        battery = psutil.sensors_battery()
        if battery:
            status = "charging" if battery.power_plugged else "on battery"
            parts.append(f"Battery is at {battery.percent:.0f} percent and {status}")
        else:
            parts.append("Battery information is unavailable")
    if any(w in query for w in ("cpu", "processor", "status", "stats")):
        cpu = psutil.cpu_percent(interval=0.4)
        parts.append(f"CPU usage is {cpu:.0f} percent")
    if any(w in query for w in ("ram", "memory", "status", "stats")):
        ram = psutil.virtual_memory()
        parts.append(f"RAM usage is {ram.percent:.0f} percent")
    if not parts:
        cpu = psutil.cpu_percent(interval=0.4)
        ram = psutil.virtual_memory()
        parts.append(f"CPU is at {cpu:.0f} percent and RAM is at {ram.percent:.0f} percent")
    return ", ".join(parts) + ", Boss."


def _adjust_brightness(lower: str) -> str:
    if not sbc:
        return "screen brightness control is not installed yet, Boss."
    try:
        current = sbc.get_brightness(display=0)[0]
        if "up" in lower or "increase" in lower:
            new_val = min(100, current + 15)
        elif "down" in lower or "decrease" in lower or "low" in lower:
            new_val = max(10, current - 15)
        else:
            nums = re.findall(r"\d+", lower)
            new_val = max(10, min(100, int(nums[0]))) if nums else current
        sbc.set_brightness(new_val, display=0)
        return f"Brightness set to {new_val} percent, Boss."
    except Exception as e:
        print(f"[Brightness Error]: {e}")
        return "I could not adjust the screen brightness, Boss."


def handle_os_command(text: str) -> str | None:
    lower = text.lower().strip()

    # 0. Optional Email Module
    if handle_email_command:
        email_reply = handle_email_command(text)
        if email_reply:
            return email_reply

    # 1. Screen Vision
    if any(p in lower for p in ("screen", "what are you seeing", "what do you see", "look at this", "read this")):
        if "screenshot" not in lower and "screen shot" not in lower and "lock screen" not in lower and "brightness" not in lower:
            try:
                temp_path = _get_desktop_dir() / "_victor_vision_temp.png"
                _take_screenshot(temp_path)
                reply = analyze_screen(
                    str(temp_path),
                    f"The user asked: '{text}'. Answer concisely in 1 to 2 short spoken sentences.",
                )
                try:
                    temp_path.unlink(missing_ok=True)
                except Exception:
                    pass
                return reply
            except Exception as e:
                print(f"[Screen Vision Error]: {e}")
                return "I could not capture the screen for analysis, Boss."

    # 1B. Camera Vision (looks through webcam and describes what it sees)
    if any(p in lower for p in ("check camera", "look through camera", "what is in front of me", "what's in front of me", "camera vision", "see me")):
        from actions.vision import analyze_camera
        return analyze_camera(f"The user asked: '{text}'. Answer concisely in 1 to 2 short spoken sentences.")

    # 1C. Camera Photo Capture ("take photo", "take a picture", "click photo", "capture photo")
    if any(p in lower for p in ("take photo", "take a photo", "take picture", "take a picture", "click photo", "capture photo")):
        cam_win = _find_window("camera")
        if cam_win and pyautogui:
            try:
                if cam_win.isMinimized:
                    cam_win.restore()
                cam_win.activate()
                time.sleep(0.3)
                pyautogui.press("space")
                return "Photo captured in the Camera app, Boss."
            except Exception:
                pass
        # Fallback: silent direct capture to Desktop
        from actions.vision import _capture_camera
        img = _capture_camera()
        if img is not None:
            out_path = _get_desktop_dir() / f"victor_photo_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
            img.save(out_path)
            return f"Photo saved to your Desktop as {out_path.name}, Boss."
        return "Could not take a photo right now, Boss."

    # 2. WhatsApp Voice Call
    if "call " in lower and "recall" not in lower:
        call_match = re.search(r"call\s+([a-zA-Z]+(?:\s+[a-zA-Z]+)?)", lower)
        if call_match:
            raw_contact = call_match.group(1).strip(" .?!")
            for filler in ("using", "on", "in", "via", "from", "whatsapp", "desktop", "victor", "please"):
                if raw_contact.endswith(f" {filler}"):
                    raw_contact = raw_contact[: -len(filler) - 1].strip()
            contact = CONTACT_ALIASES.get(raw_contact.lower(), raw_contact)
            if contact and contact.lower() not in ("me", "you", "back", "a"):
                if _call_whatsapp_desktop(contact):
                    return f"Calling {contact.title()} on WhatsApp Desktop, Boss."
                return "I could not initiate the WhatsApp call, Boss."

    # 3. Live System Stats (Battery, CPU, RAM)
    if any(k in lower for k in ("battery", "cpu usage", "ram usage", "memory usage", "system status", "system stats")):
        return _get_system_stats(lower)

    # 4. Brightness Controls
    if "brightness" in lower:
        return _adjust_brightness(lower)

    # 5. Window Controls
    if "minimize window" in lower or "minimize this" in lower:
        _press_hotkey(VK_LWIN, VK_DOWN)
        return "Window minimized, Boss."
    if "maximize window" in lower or "maximize this" in lower:
        _press_hotkey(VK_LWIN, VK_UP)
        return "Window maximized, Boss."
    if "switch window" in lower:
        _press_hotkey(VK_MENU, VK_TAB)
        return "Switched window, Boss."

    # 6. Send WhatsApp Message (Single & multiple contacts)
    wa_match = re.search(
        r"(?:send|type)\s+(?:a\s+|another\s+)?(?:message\s+)?(.+?)\s+(?:message\s+)?to\s+([a-zA-Z,\s]+?)(?:\s+(?:using|on|in|via)\s+.*|\s+victor|$)",
        lower,
    )
    if ("send " in lower or "type " in lower) and " to " in lower and wa_match:
        msg = wa_match.group(1).strip(" .?!")
        raw_contacts_str = wa_match.group(2).strip(" .?!")
        for junk in ("same ", "desktop whatsapp", "whatsapp", "using ", "disturb "):
            raw_contacts_str = raw_contacts_str.replace(junk, "")

        raw_list = re.split(r"\s+and\s+|,", raw_contacts_str)
        contacts = []
        for c in raw_list:
            c = c.strip(" .?!")
            if c:
                contacts.append(CONTACT_ALIASES.get(c.lower(), c))

        if msg and contacts:
            sent_to = []
            for contact in contacts:
                if _send_whatsapp_desktop(contact, msg):
                    sent_to.append(contact.title())
                    time.sleep(1.0)
            if sent_to:
                names_text = " and ".join(sent_to)
                return f"Sent '{msg}' to {names_text} on WhatsApp, Boss."
            return "Could not send the WhatsApp message, Boss."

    # Alternate fuzzy WhatsApp phrasing: "message vinoth hi" or "whatsapp vinoth hello"
    fuzzy_wa = re.search(r"^(?:message|whatsapp|text)\s+([a-zA-Z]+)\s+(.+)$", lower)
    if fuzzy_wa:
        raw_c = fuzzy_wa.group(1).strip(" .?!")
        msg = fuzzy_wa.group(2).strip(" .?!")
        contact = CONTACT_ALIASES.get(raw_c.lower(), raw_c)
        if _send_whatsapp_desktop(contact, msg):
            return f"Sent '{msg}' to {contact.title()} on WhatsApp, Boss."
        return "Could not send the WhatsApp message, Boss."

    # 7. YouTube Auto-Play
    if ("play " in lower) or "search youtube for " in lower:
        query = (
            lower.split("play ", 1)[-1]
            if "play " in lower
            else lower.split("search youtube for ", 1)[-1]
        )
        for junk in ("on youtube", "in youtube", "hey victor", "victor", "jarvis"):
            query = query.replace(junk, "")
        query = query.strip(" .?!")
        if not query or query in ("song", "a song", "some song", "music", "any song", "the song"):
            query = "latest tamil hits"

        if pywhatkit:
            try:
                pywhatkit.playonyt(query)
                return f"Playing {query} on YouTube now, Boss."
            except Exception as e:
                print(f"[pywhatkit fallback]: {e}")

        url = f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(query)}"
        webbrowser.open(url)
        return f"Opening YouTube for {query}, Boss."

    # 8. Google Search
    for prefix in ("search google for ", "google search ", "search for "):
        if prefix in lower:
            query = lower.split(prefix, 1)[1].strip(" .?!")
            if query:
                url = f"https://www.google.com/search?q={urllib.parse.quote_plus(query)}"
                webbrowser.open(url)
                return f"Searching Google for {query}, Boss."

    # 9. Universal Desktop Control FIRST (smart close, focus, scroll, pywinauto click!)
    desktop_reply = handle_desktop_control(text)
    if desktop_reply:
        return desktop_reply

    # 10. Open Apps (Already Open -> Focus! Else Desktop App FIRST, then Websites)
    if lower.startswith("open ") or " open " in lower:
        target = lower.split("open ", 1)[1].strip(" .?!")

        # Force Desktop App for LinkedIn (never jump to web browser!)
        if "linkedin" in target:
            if _focus_app("linkedin"):
                return "Switched to LinkedIn app, Boss."
            _open_via_start_menu("linkedin")
            return "Launching LinkedIn app, Boss."

        for app_name in sorted(APP_COMMANDS.keys(), key=len, reverse=True):
            if target == app_name or app_name in target:
                try:
                    cmd = APP_COMMANDS[app_name]
                    if cmd == "START_MENU":
                        _open_via_start_menu(app_name)
                    else:
                        subprocess.Popen(cmd, shell=True)
                    return f"Launching {app_name.title()}, Boss."
                except Exception as e:
                    print(f"[OS Open Error]: {e}")
                    return f"I could not launch {app_name.title()}, Boss."
        for site in sorted(WEBSITES.keys(), key=len, reverse=True):
            if target == site or site in target:
                webbrowser.open(WEBSITES[site])
                return f"Opening {site.title()}, Boss."

    # 11. Close Website Tabs or Desktop Apps (Fallback if desktop_control didn't catch it)
    if "close " in lower:
        target = lower.split("close ", 1)[1].strip(" .?!")
        if target in WEBSITES or any(site in target for site in WEBSITES) or target in ("tab", "this", "browser tab", "page"):
            _close_active_tab()
            _focus_victor_hud()
            return f"Closed {target.title()} and brought the HUD back, Boss."
        for app_name, proc in PROCESS_NAMES.items():
            if target == app_name or app_name in target:
                subprocess.run(["taskkill", "/f", "/im", proc], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                _focus_victor_hud()
                return f"Closed {app_name.title()}, Boss."

    # 12. Volume Controls
    if "volume up" in lower or "increase volume" in lower:
        _press_vk(VK_VOLUME_UP, times=5)
        return "Volume increased, Boss."
    if "volume down" in lower or "decrease volume" in lower:
        _press_vk(VK_VOLUME_DOWN, times=5)
        return "Volume decreased, Boss."
    if "unmute" in lower or "mute" in lower:
        _press_vk(VK_VOLUME_MUTE, times=1)
        return "Audio mute toggled, Boss."

    # 13. Screenshot
    if "screenshot" in lower or "screen shot" in lower:
        try:
            saved = _take_screenshot()
            return f"Screenshot saved to your Desktop as {saved.name}, Boss."
        except Exception as e:
            print(f"[Screenshot Error]: {e}")
            return "Failed to capture screenshot, Boss."

    # 14. Lock PC
    if "lock screen" in lower or "lock my pc" in lower or "lock computer" in lower:
        ctypes.windll.user32.LockWorkStation()
        return "Locking the workstation, Boss."

    # 15. Visual UI Agent fallback (clicks/types on ANY button/icon in ANY open app!)
    if any(w in lower for w in ("click ", "tap ", "press the ", "open the ", "select the ", "type in ")):
        return execute_visual_action(text)

    return None