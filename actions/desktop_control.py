import time

try:
    import pyautogui
    pyautogui.FAILSAFE = False
    pyautogui.PAUSE = 0.05
except ImportError:
    pyautogui = None

try:
    import pyperclip
except ImportError:
    pyperclip = None

try:
    import pygetwindow as gw
except ImportError:
    gw = None

try:
    from pywinauto import Desktop
except ImportError:
    Desktop = None


def _paste_text(text: str):
    if pyperclip and pyautogui:
        pyperclip.copy(text)
        pyautogui.hotkey("ctrl", "v")
    elif pyautogui:
        pyautogui.write(text, interval=0.02)


def _open_via_start_menu(app_name: str):
    """Opens any installed desktop app via Windows Start Menu search (0 MB RAM)."""
    pyautogui.press("win")
    time.sleep(0.45)
    _paste_text(app_name)
    time.sleep(0.45)
    pyautogui.press("enter")


def _find_window(title_query: str):
    """Finds any open window matching title_query (case-insensitive) via pygetwindow."""
    if not gw:
        return None
    q = title_query.lower().strip()
    if not q:
        return None

    for win in gw.getAllWindows():
        title = (win.title or "").strip()
        if not title:
            continue
        if "v.i.c.t.o.r" in title.lower() and "victor" not in q:
            continue
        if q in title.lower():
            return win
    return None


def _focus_app(app_title: str) -> bool:
    """Brings ANY open window to the front instantly using pygetwindow."""
    win = _find_window(app_title)
    if not win:
        return False
    try:
        if win.isMinimized:
            win.restore()
            time.sleep(0.15)
        win.activate()
        return True
    except Exception:
        return False


def _close_app(app_title: str) -> str:
    """
    Smart close:
    - If target is a tab inside Chrome/Edge (e.g., 'Feed | LinkedIn - Google Chrome'),
      activates the window and sends Ctrl+W to close ONLY that tab.
    - If target is a standalone desktop/UWP app, closes the window cleanly.
    """
    win = _find_window(app_title)
    if not win:
        return ""

    title_lower = (win.title or "").lower()
    browser_markers = ("google chrome", "microsoft edge", "brave", "firefox")
    asking_browser = any(b in app_title.lower() for b in ("chrome", "edge", "brave", "firefox", "browser"))

    try:
        # Case 1: Target is a web tab inside a browser
        if any(b in title_lower for b in browser_markers) and not asking_browser:
            if win.isMinimized:
                win.restore()
                time.sleep(0.15)
            win.activate()
            time.sleep(0.15)
            pyautogui.hotkey("ctrl", "w")
            return f"Closed the {app_title.title()} tab, Boss."

        # Case 2: Target is a standalone app or the browser itself
        win.close()
        return f"Closed {app_title.title()}, Boss."
    except Exception:
        try:
            win.activate()
            time.sleep(0.1)
            pyautogui.hotkey("alt", "f4")
            return f"Closed {app_title.title()}, Boss."
        except Exception:
            return ""


def _minimize_app(app_title: str) -> bool:
    win = _find_window(app_title)
    if not win:
        return False
    try:
        win.minimize()
        return True
    except Exception:
        return False


def _maximize_app(app_title: str) -> bool:
    win = _find_window(app_title)
    if not win:
        return False
    try:
        win.maximize()
        return True
    except Exception:
        return False


def _pywinauto_click(element_name: str) -> str | None:
    """
    Level 3 UI Automation via Microsoft Accessibility API (pywinauto).
    Finds and clicks any button, tab, link, or menu item by name inside the active window.
    """
    if not Desktop or not gw:
        return None
    active = gw.getActiveWindow()
    if not active or not active.title:
        return None

    target = element_name.lower().strip()
    if not target:
        return None

    try:
        # Attach to the active window using UIA backend
        app_win = Desktop(backend="uia").window(title=active.title)
        control_types = ("Button", "TabItem", "MenuItem", "Hyperlink", "ListItem", "Edit")
        for ctype in control_types:
            try:
                matches = app_win.descendants(control_type=ctype)
                for ctrl in matches:
                    name = (ctrl.window_text() or "").strip().lower()
                    if not name:
                        continue
                    if target == name or target in name:
                        ctrl.click_input()
                        return f"Clicked '{ctrl.window_text().strip()}', Boss."
            except Exception:
                continue
    except Exception as e:
        print(f"[PyWinAuto Click Error]: {e}")
    return None


def handle_desktop_control(text: str) -> str | None:
    """Universal, error-free, zero-bloat desktop & window control for ALL Windows apps."""
    if not pyautogui:
        return "PyAutoGUI is missing, Boss."

    lower = text.lower().strip()

    # 1. Smart Windows Start Menu (Open vs Close vs Search App)
    if "start menu" in lower or "windows menu" in lower or "open start" in lower:
        if any(w in lower for w in ("close", "hide", "exit", "shut")):
            pyautogui.press("esc")
            return "Closed Start Menu, Boss."
        for app in ("linkedin", "whatsapp", "instagram", "chrome", "notepad", "vs code", "vscode", "calculator", "spotify", "settings"):
            if app in lower:
                _open_via_start_menu(app)
                return f"Opening {app.title()} from Start Menu, Boss."
        pyautogui.press("win")
        return "Opened Start Menu, Boss."

    # 2. Universal Smart Window/Tab Close ("close linkedin", "close whatsapp", "close chrome")
    if lower.startswith("close ") and "tab" not in lower and "window" not in lower:
        target = lower.split("close ", 1)[1].strip(" .?!")
        if target:
            close_msg = _close_app(target)
            if close_msg:
                return close_msg

    # 3. Universal Window Minimize / Maximize
    if lower.startswith("minimize ") and "all" not in lower:
        target = lower.split("minimize ", 1)[1].strip(" .?!")
        if target in ("this", "window", "current"):
            win = gw.getActiveWindow() if gw else None
            if win:
                win.minimize()
                return "Window minimized, Boss."
        elif _minimize_app(target):
            return f"Minimized {target.title()}, Boss."

    if lower.startswith("maximize "):
        target = lower.split("maximize ", 1)[1].strip(" .?!")
        if target in ("this", "window", "current"):
            win = gw.getActiveWindow() if gw else None
            if win:
                win.maximize()
                return "Window maximized, Boss."
        elif _maximize_app(target):
            return f"Maximized {target.title()}, Boss."

    # 4. Instant App / Window Focus ("switch to linkedin", "go to whatsapp", "focus chrome")
    for prefix in ("switch to ", "go to ", "focus "):
        if lower.startswith(prefix):
            app = lower.split(prefix, 1)[1].strip(" .?!")
            if _focus_app(app):
                return f"Switched to {app.title()}, Boss."
            return f"{app.title()} is not open right now, Boss."

    # 5. List open windows
    if any(p in lower for p in ("what apps are open", "list open windows", "open windows", "running apps")):
        if gw:
            titles = [w.title.strip() for w in gw.getAllWindows() if w.title and w.title.strip() and "v.i.c.t.o.r" not in w.title.lower()]
            unique = list(dict.fromkeys(titles))[:6]
            if unique:
                return "Open windows are: " + ", ".join(unique) + ", Boss."
        return "No active desktop windows found, Boss."

    # 6. Level 3: PyWinAuto Named UI Click ("click notifications", "click search", "tap send")
    for prefix in ("click the ", "click ", "tap the ", "tap ", "press the "):
        if lower.startswith(prefix):
            elem = lower.split(prefix, 1)[1].strip(" .?!")
            if elem and elem not in ("here", "left", "right", "enter", "escape", "space"):
                uia_reply = _pywinauto_click(elem)
                if uia_reply:
                    return uia_reply
                break  # Fall through to Vision UI Agent in os_control.py if UIA doesn't see it!

    # 7. Universal Typing
    if lower.startswith("type ") and " to " not in lower:
        content = text.split(" ", 1)[1].strip()
        if content:
            _paste_text(content)
            return "Typed it for you, Boss."

    # 8. Universal Keyboard & Browser Shortcuts
    shortcuts = {
        "select all": ("ctrl", "a"),
        "copy": ("ctrl", "c"),
        "paste": ("ctrl", "v"),
        "cut": ("ctrl", "x"),
        "save": ("ctrl", "s"),
        "undo": ("ctrl", "z"),
        "redo": ("ctrl", "y"),
        "find": ("ctrl", "f"),
        "refresh": ("ctrl", "r"),
        "reload": ("ctrl", "r"),
        "new tab": ("ctrl", "t"),
        "close tab": ("ctrl", "w"),
        "next tab": ("ctrl", "tab"),
        "previous tab": ("ctrl", "shift", "tab"),
        "show desktop": ("win", "d"),
        "minimize all": ("win", "m"),
        "go back": ("alt", "left"),
        "go forward": ("alt", "right"),
        "close window": ("alt", "f4"),
        "task view": ("win", "tab"),
    }
    for phrase, keys in shortcuts.items():
        if phrase in lower:
            pyautogui.hotkey(*keys)
            return "Done, Boss."

    # 9. Single Key Presses
    if "press enter" in lower or lower == "enter":
        pyautogui.press("enter")
        return "Pressed Enter, Boss."
    if "press escape" in lower or lower == "escape":
        pyautogui.press("escape")
        return "Pressed Escape, Boss."
    if "press space" in lower or "play pause" in lower:
        pyautogui.press("space")
        return "Pressed Space, Boss."
    if "backspace" in lower or "delete that" in lower:
        pyautogui.press("backspace")
        return "Deleted, Boss."

    # 10. Mouse & Scrolling
    if "scroll down" in lower:
        pyautogui.scroll(-600)
        return "Scrolling down, Boss."
    if "scroll up" in lower:
        pyautogui.scroll(600)
        return "Scrolling up, Boss."
    if "double click" in lower:
        pyautogui.doubleClick()
        return "Double clicked, Boss."
    if "right click" in lower:
        pyautogui.rightClick()
        return "Right clicked, Boss."
    if lower in ("click", "click here", "left click"):
        pyautogui.click()
        return "Clicked, Boss."

    # 11. Universal Start Menu Fallback
    if lower.startswith("launch "):
        app = lower.split("launch ", 1)[1].strip(" .?!")
        if app:
            _open_via_start_menu(app)
            return f"Launching {app.title()} from Start Menu, Boss."

    return None