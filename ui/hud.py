import os
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import ctypes
import math
import random
import time
import threading
from datetime import datetime
import pygame


# === COLOR PALETTE: OBSIDIAN & EMERALD GREEN ===
BG_OBSIDIAN   = (4, 10, 9)
PANEL_BG      = (8, 20, 17)
PANEL_BORDER  = (20, 110, 82)
EMERALD       = (16, 224, 148)
EMERALD_DIM   = (14, 110, 78)
EMERALD_GLOW  = (60, 255, 190)
TEXT_LIGHT    = (220, 250, 238)
TEXT_MUTED    = (105, 155, 138)
AMBER         = (245, 166, 35)
AMBER_BG      = (32, 22, 6)

SW_HIDE = 0
SW_RESTORE = 9
SW_SHOW = 5


class VictorHUD:
    def __init__(self, width=1280, height=720, on_confirm=None, on_action=None):
        pygame.init()
        pygame.display.set_caption("V.I.C.T.O.R // SUPER-INTELLIGENCE CORE")
        self.width = width
        self.height = height
        self.screen = pygame.display.set_mode((width, height), pygame.RESIZABLE)
        self.clock = pygame.time.Clock()
        self.running = True
        self.visible = True

        # Native Windows handle for instant 0.1s hide/show
        self.hwnd = pygame.display.get_wm_info().get("window")

        # Fonts
        self.f_title = pygame.font.SysFont("consolas", 34, bold=True)
        self.f_head  = pygame.font.SysFont("consolas", 14, bold=True)
        self.f_body  = pygame.font.SysFont("consolas", 13)
        self.f_small = pygame.font.SysFont("consolas", 11)
        self.f_stat  = pygame.font.SysFont("consolas", 22, bold=True)

        # Thread-safe state
        self.lock = threading.Lock()
        self.status = "STANDBY"  # STANDBY, IDLE, LISTENING, THINKING, SPEAKING
        self.subsystems = {
            "MIC": True,
            "SCREEN": True,
            "CAMERA": False,
            "TTS": True,
        }
        self.feed = [
            ("V.I.C.T.O.R", "Core systems pre-loaded. Standing by, Boss."),
        ]
        self.pending_confirm = None
        self.on_confirm = on_confirm
        self.on_action = on_action

        # Animation state
        self.t = 0.0
        self.load_history = [random.uniform(32, 48) for _ in range(28)]
        self.last_telemetry = time.time()
        self.sphere_points = self._build_sphere_points(72)

        # Interactive hitboxes
        self.toggle_rects = {}
        self.action_rects = {}
        self.confirm_yes_rect = None
        self.confirm_no_rect = None

    def hide_window(self):
        """Instantly hides HUD into background standby (0ms)."""
        self.visible = False
        if self.hwnd:
            try:
                ctypes.windll.user32.ShowWindow(self.hwnd, SW_HIDE)
            except Exception:
                pass

    def show_window(self):
        """Instantly restores HUD to foreground (0.1s JARVIS pop-up!)."""
        self.visible = True
        if self.hwnd:
            try:
                ctypes.windll.user32.ShowWindow(self.hwnd, SW_SHOW)
                ctypes.windll.user32.ShowWindow(self.hwnd, SW_RESTORE)
                ctypes.windll.user32.SetForegroundWindow(self.hwnd)
            except Exception:
                pass

    def _build_sphere_points(self, n):
        pts = []
        phi = math.pi * (3.0 - math.sqrt(5.0))
        for i in range(n):
            y = 1 - (i / float(n - 1)) * 2
            radius = math.sqrt(max(0.0, 1 - y * y))
            theta = phi * i
            x = math.cos(theta) * radius
            z = math.sin(theta) * radius
            pts.append((x, y, z))
        return pts

    # === PUBLIC THREAD-SAFE HELPERS ===
    def set_status(self, status: str):
        with self.lock:
            self.status = status.upper()

    def add_message(self, speaker: str, text: str):
        with self.lock:
            self.feed.append((speaker, text))
            if len(self.feed) > 14:
                self.feed = self.feed[-14:]

    def is_enabled(self, name: str) -> bool:
        with self.lock:
            return self.subsystems.get(name, False)

    def set_confirmation(self, title: str | None, detail: str = "Awaiting authentication // Confirm dispatch"):
        with self.lock:
            if title is None:
                self.pending_confirm = None
            else:
                self.pending_confirm = {"title": title, "detail": detail, "start": time.time()}

    # === DRAWING HELPERS ===
    def _draw_panel(self, rect, title, border_color=PANEL_BORDER, bg_color=PANEL_BG):
        pygame.draw.rect(self.screen, bg_color, rect, border_radius=4)
        pygame.draw.rect(self.screen, border_color, rect, width=1, border_radius=4)
        c = 10
        x, y, w, h = rect
        col = EMERALD if border_color == PANEL_BORDER else border_color
        for dx, dy in [(0, 0), (w, 0), (0, h), (w, h)]:
            sx = 1 if dx == 0 else -1
            sy = 1 if dy == 0 else -1
            pygame.draw.line(self.screen, col, (x + dx, y + dy), (x + dx + sx * c, y + dy), 2)
            pygame.draw.line(self.screen, col, (x + dx, y + dy), (x + dx, y + dy + sy * c), 2)
        if title:
            lbl = self.f_head.render(title, True, col)
            self.screen.blit(lbl, (x + 12, y + 8))
            pygame.draw.line(self.screen, border_color, (x + 10, y + 28), (x + w - 10, y + 28), 1)

    def _draw_header(self, w):
        now = datetime.now().strftime("%b %d, %Y // %H:%M:%S").upper()
        pygame.draw.line(self.screen, PANEL_BORDER, (20, 68), (w - 20, 68), 1)

        s1 = self.f_small.render("SYSTEM STATUS: ", True, TEXT_MUTED)
        s2 = self.f_small.render("ACTIVE // ENCRYPTED NODE", True, EMERALD)
        self.screen.blit(s1, (26, 16))
        self.screen.blit(s2, (26 + s1.get_width(), 16))
        self.screen.blit(self.f_small.render("NODE ID: V-4.2-SIGMA", True, TEXT_LIGHT), (26, 32))
        self.screen.blit(self.f_small.render(now, True, TEXT_MUTED), (26, 48))

        title = self.f_title.render("V.I.C.T.O.R", True, TEXT_LIGHT)
        sub = self.f_small.render("SUPER-INTELLIGENCE CORE // PERSONAL ASSISTANT", True, EMERALD)
        self.screen.blit(title, (w // 2 - title.get_width() // 2, 10))
        self.screen.blit(sub, (w // 2 - sub.get_width() // 2, 46))

        r_lines = ["NEURAL THREADS: 1,024", "LATENCY: 14ms", "CORE ENGAGEMENT: OPTIMAL"]
        for i, line in enumerate(r_lines):
            surf = self.f_small.render(line, True, EMERALD if i == 2 else TEXT_LIGHT)
            self.screen.blit(surf, (w - surf.get_width() - 26, 16 + i * 16))

    def _draw_telemetry(self, rect):
        self._draw_panel(rect, "SYSTEM TELEMETRY")
        x, y, w, h = rect

        if time.time() - self.last_telemetry > 0.35:
            self.load_history.pop(0)
            base = 62 if self.status == "THINKING" else (50 if self.status == "SPEAKING" else 42)
            self.load_history.append(max(15, min(95, base + random.uniform(-8, 8))))
            self.last_telemetry = time.time()

        gx, gy, gw, gh = x + 14, y + 40, w - 28, 72
        pygame.draw.rect(self.screen, (5, 14, 12), (gx, gy, gw, gh))
        pygame.draw.rect(self.screen, EMERALD_DIM, (gx, gy, gw, gh), 1)
        pts = []
        for i, val in enumerate(self.load_history):
            px = gx + (i / (len(self.load_history) - 1)) * gw
            py = gy + gh - (val / 100.0) * gh
            pts.append((px, py))
        if len(pts) > 1:
            pygame.draw.lines(self.screen, EMERALD, False, pts, 2)

        cur_load = self.load_history[-1]
        self.screen.blit(self.f_small.render(f"NEURAL CORE LOAD: {cur_load:.1f}%", True, TEXT_LIGHT), (gx, gy + gh + 8))

        wy = gy + gh + 28
        wh = 44
        pygame.draw.rect(self.screen, (5, 14, 12), (gx, wy, gw, wh))
        pygame.draw.rect(self.screen, EMERALD_DIM, (gx, wy, gw, wh), 1)
        wave_pts = []
        amp = 14 if self.status in ("LISTENING", "SPEAKING") else 6
        for i in range(0, gw, 4):
            wy_pt = wy + wh // 2 + math.sin(self.t * 4.5 + i * 0.08) * amp * math.sin(i * 0.025 + self.t)
            wave_pts.append((gx + i, wy_pt))
        if len(wave_pts) > 1:
            pygame.draw.lines(self.screen, EMERALD_GLOW, False, wave_pts, 2)

        by = wy + wh + 14
        bars = 22
        bw = max(4, (gw - bars * 2) // bars)
        for i in range(bars):
            bh = int(6 + abs(math.sin(self.t * 3 + i * 0.45)) * 28)
            bx = gx + i * (bw + 2)
            pygame.draw.rect(self.screen, EMERALD, (bx, by + 34 - bh, bw, bh))

        self.screen.blit(self.f_small.render("SYNAPTIC BANDWIDTH: 8.4 GB/S", True, TEXT_MUTED), (gx, by + 42))

    def _draw_subsystems(self, rect):
        self._draw_panel(rect, "SUBSYSTEMS")
        x, y, w, h = rect
        self.toggle_rects.clear()

        names = ["MIC", "SCREEN", "CAMERA", "TTS"]
        row_y = y + 40
        for name in names:
            on = self.subsystems[name]
            pill = pygame.Rect(x + 14, row_y, 44, 22)
            self.toggle_rects[name] = pygame.Rect(x + 10, row_y - 4, w - 20, 30)

            pygame.draw.rect(self.screen, EMERALD if on else (35, 48, 45), pill, border_radius=11)
            knob_x = pill.right - 11 if on else pill.left + 11
            pygame.draw.circle(self.screen, TEXT_LIGHT, (knob_x, pill.centery), 8)

            self.screen.blit(self.f_head.render(name, True, TEXT_LIGHT), (x + 68, row_y + 3))
            state_lbl = self.f_small.render("[ ON ]" if on else "[ OFF ]", True, EMERALD if on else TEXT_MUTED)
            self.screen.blit(state_lbl, (x + w - state_lbl.get_width() - 16, row_y + 5))
            row_y += 42

    def _draw_core(self, cx, cy, radius):
        pygame.draw.circle(self.screen, EMERALD_DIM, (cx, cy), radius + 36, 1)
        pygame.draw.circle(self.screen, EMERALD, (cx, cy), radius + 24, 1)
        for deg in range(0, 360, 10):
            rad = math.radians(deg + self.t * 10)
            r1 = radius + 24
            r2 = radius + (34 if deg % 30 == 0 else 29)
            x1, y1 = cx + math.cos(rad) * r1, cy + math.sin(rad) * r1
            x2, y2 = cx + math.cos(rad) * r2, cy + math.sin(rad) * r2
            pygame.draw.line(self.screen, EMERALD_DIM, (x1, y1), (x2, y2), 1)

        rot_y = self.t * (1.4 if self.status == "THINKING" else 0.7)
        rot_x = self.t * 0.35
        pulse = 1.0 + (0.06 if self.status in ("SPEAKING", "LISTENING") else 0.02) * math.sin(self.t * 5)
        r = radius * pulse

        projected = []
        for px, py, pz in self.sphere_points:
            x1 = px * math.cos(rot_y) - pz * math.sin(rot_y)
            z1 = px * math.sin(rot_y) + pz * math.cos(rot_y)
            y2 = py * math.cos(rot_x) - z1 * math.sin(rot_x)
            z2 = py * math.sin(rot_x) + z1 * math.cos(rot_x)
            scale = 1.0 / (2.6 - z2)
            sx = int(cx + x1 * r * 2.2 * scale)
            sy = int(cy + y2 * r * 2.2 * scale)
            projected.append((sx, sy, z2))

        for i in range(0, len(projected), 2):
            x1, y1, z1 = projected[i]
            for j in range(i + 1, min(i + 6, len(projected))):
                x2, y2, z2 = projected[j]
                if math.hypot(x2 - x1, y2 - y1) < radius * 0.65:
                    pygame.draw.line(self.screen, EMERALD_DIM, (x1, y1), (x2, y2), 1)

        for sx, sy, z in projected:
            col = EMERALD_GLOW if z > 0.25 else EMERALD
            sz = 3 if z > 0.3 else 2
            pygame.draw.circle(self.screen, col, (sx, sy), sz)

        for gr, alpha in [(28, 1), (18, 2), (10, 0)]:
            pygame.draw.circle(self.screen, EMERALD_GLOW if alpha == 0 else EMERALD, (cx, cy), gr, alpha)

        stat_col = AMBER if self.status == "THINKING" else EMERALD_GLOW
        stat_lbl = self.f_stat.render(self.status, True, stat_col)
        self.screen.blit(stat_lbl, (cx - stat_lbl.get_width() // 2, cy + radius + 54))
        sub = self.f_small.render("COGNITIVE MATRIX // NEURAL RESONANCE ACTIVE", True, TEXT_MUTED)
        self.screen.blit(sub, (cx - sub.get_width() // 2, cy + radius + 84))

    def _wrap_text(self, text, font, max_w):
        words = text.split(" ")
        lines, cur = [], ""
        for word in words:
            test = (cur + " " + word).strip()
            if font.size(test)[0] <= max_w:
                cur = test
            else:
                if cur:
                    lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
        return lines

    def _draw_feed(self, rect):
        self._draw_panel(rect, "LIVE COMMAND FEED")
        x, y, w, h = rect
        cy = y + 38
        max_w = w - 26

        with self.lock:
            items = list(self.feed)

        rendered = []
        for speaker, text in items:
            col = TEXT_LIGHT if speaker.upper() == "USER" else EMERALD
            lines = self._wrap_text(f"{speaker}: {text}", self.f_body, max_w)
            rendered.append((col, lines))

        flat = []
        for col, lines in rendered:
            for line in lines:
                flat.append((col, line))
            flat.append((col, ""))

        max_lines = (h - 48) // 16
        for col, line in flat[-max_lines:]:
            if line:
                self.screen.blit(self.f_body.render(line, True, col), (x + 12, cy))
            cy += 16

    def _draw_actions(self, rect):
        self._draw_panel(rect, "QUICK-ACTION DIRECTIVES")
        x, y, w, h = rect
        self.action_rects.clear()
        labels = ["RUN DIAGNOSTICS", "INITIATE SCAN", "SCHEDULE TASK", "CORE REBOOT"]
        bw = (w - 34) // 2
        bh = 34
        for idx, lbl in enumerate(labels):
            col_i = idx % 2
            row_i = idx // 2
            bx = x + 12 + col_i * (bw + 10)
            by = y + 40 + row_i * (bh + 10)
            r = pygame.Rect(bx, by, bw, bh)
            self.action_rects[lbl] = r
            pygame.draw.rect(self.screen, (8, 30, 24), r, border_radius=3)
            pygame.draw.rect(self.screen, EMERALD_DIM, r, 1, border_radius=3)
            ts = self.f_small.render(f"[ {lbl} ]", True, TEXT_LIGHT)
            self.screen.blit(ts, (r.centerx - ts.get_width() // 2, r.centery - ts.get_height() // 2))

    def _draw_confirmation(self, rect):
        self.confirm_yes_rect = None
        self.confirm_no_rect = None
        with self.lock:
            conf = self.pending_confirm

        if not conf:
            self._draw_panel(rect, "SECURITY AUTHENTICATION", border_color=EMERALD_DIM)
            lbl = self.f_small.render("NO PENDING HIGH-RISK DIRECTIVES", True, TEXT_MUTED)
            self.screen.blit(lbl, (rect.centerx - lbl.get_width() // 2, rect.centery - 6))
            return

        self._draw_panel(rect, "SECONDARY VOICE CONFIRMATION", border_color=AMBER, bg_color=AMBER_BG)
        title = self.f_head.render(conf["title"], True, TEXT_LIGHT)
        detail = self.f_small.render(conf["detail"], True, AMBER)
        self.screen.blit(title, (rect.centerx - title.get_width() // 2, rect.y + 42))
        self.screen.blit(detail, (rect.centerx - detail.get_width() // 2, rect.y + 64))

        bw = (rect.w - 38) // 2
        self.confirm_yes_rect = pygame.Rect(rect.x + 14, rect.bottom - 48, bw, 32)
        self.confirm_no_rect = pygame.Rect(rect.x + 24 + bw, rect.bottom - 48, bw, 32)

        pygame.draw.rect(self.screen, (52, 34, 8), self.confirm_yes_rect, border_radius=3)
        pygame.draw.rect(self.screen, AMBER, self.confirm_yes_rect, 1, border_radius=3)
        y_lbl = self.f_small.render("[ YES / CONFIRM ]", True, TEXT_LIGHT)
        self.screen.blit(y_lbl, (self.confirm_yes_rect.centerx - y_lbl.get_width() // 2, self.confirm_yes_rect.centery - 6))

        pygame.draw.rect(self.screen, (20, 24, 24), self.confirm_no_rect, border_radius=3)
        pygame.draw.rect(self.screen, TEXT_MUTED, self.confirm_no_rect, 1, border_radius=3)
        n_lbl = self.f_small.render("[ CANCEL ]", True, TEXT_LIGHT)
        self.screen.blit(n_lbl, (self.confirm_no_rect.centerx - n_lbl.get_width() // 2, self.confirm_no_rect.centery - 6))

    def _draw_footer(self, w, h):
        pygame.draw.line(self.screen, PANEL_BORDER, (20, h - 32), (w - 20, h - 32), 1)
        f_mid = self.f_small.render("SECURITY PROTOCOL: LEVEL 5 // SECURE", True, EMERALD)
        self.screen.blit(f_mid, (w // 2 - f_mid.get_width() // 2, h - 22))
        f_right = self.f_small.render("EMERALD NET V4.2", True, EMERALD)
        self.screen.blit(f_right, (w - f_right.get_width() - 26, h - 22))

    # === MAIN LOOP ===
    def step(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                # Hide instead of killing so next wake word is 0.1s instant!
                self.hide_window()
                self.set_status("STANDBY")
            elif event.type == pygame.VIDEORESIZE:
                self.width, self.height = event.w, event.h
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = event.pos
                for name, r in self.toggle_rects.items():
                    if r.collidepoint(pos):
                        with self.lock:
                            self.subsystems[name] = not self.subsystems[name]
                        self.add_message("V.I.C.T.O.R", f"{name} set to {'ON' if self.subsystems[name] else 'OFF'}.")
                for label, r in self.action_rects.items():
                    if r.collidepoint(pos):
                        self.add_message("USER", f"Directive: {label}")
                        if self.on_action:
                            self.on_action(label)
                if self.confirm_yes_rect and self.confirm_yes_rect.collidepoint(pos):
                    self.set_confirmation(None)
                    if self.on_confirm:
                        self.on_confirm(True)
                elif self.confirm_no_rect and self.confirm_no_rect.collidepoint(pos):
                    self.set_confirmation(None)
                    if self.on_confirm:
                        self.on_confirm(False)

        if not self.visible:
            # Ultra-low CPU usage while hidden in standby
            time.sleep(0.05)
            return

        self.t += 0.03
        w, h = self.screen.get_size()
        self.screen.fill(BG_OBSIDIAN)

        self._draw_header(w)

        pad = 20
        left_w = 285
        right_w = 315
        top_y = 84
        bottom_h = h - top_y - 46

        tel_rect = pygame.Rect(pad, top_y, left_w, int(bottom_h * 0.56))
        sub_rect = pygame.Rect(pad, tel_rect.bottom + 14, left_w, bottom_h - tel_rect.h - 14)
        self._draw_telemetry(tel_rect)
        self._draw_subsystems(sub_rect)

        rx = w - right_w - pad
        feed_rect = pygame.Rect(rx, top_y, right_w, int(bottom_h * 0.44))
        act_rect = pygame.Rect(rx, feed_rect.bottom + 12, right_w, 134)
        conf_rect = pygame.Rect(rx, act_rect.bottom + 12, right_w, bottom_h - feed_rect.h - act_rect.h - 24)
        self._draw_feed(feed_rect)
        self._draw_actions(act_rect)
        self._draw_confirmation(conf_rect)

        cx = (tel_rect.right + feed_rect.left) // 2
        cy = top_y + bottom_h // 2 - 22
        radius = min(145, (feed_rect.left - tel_rect.right) // 2 - 58)
        self._draw_core(cx, cy, max(90, radius))

        self._draw_footer(w, h)
        pygame.display.flip()
        self.clock.tick(60)

    def run(self):
        while self.running:
            self.step()
        pygame.quit()


if __name__ == "__main__":
    hud = VictorHUD()
    hud.set_confirmation("SEND EMAIL", "AWAITING AUTHENTICATION // CONFIRM DISPATCH")
    hud.run()