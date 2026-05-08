#!/usr/bin/env python3
"""Pomodoro Timer - 桌面番茄钟"""

import tkinter as tk
from tkinter import ttk
import math
import time
import json
import os
import sys
import threading
from pathlib import Path

try:
    import winsound
    HAS_WINSOUND = True
except ImportError:
    HAS_WINSOUND = False

CONFIG_PATH = Path(__file__).parent / "pomodoro_config.json"

DEFAULT_CONFIG = {
    "work_duration": 25 * 60,
    "short_break": 5 * 60,
    "long_break": 15 * 60,
    "long_break_interval": 4,
    "always_on_top": True,
}

COLORS = {
    "work": "#e8815a",
    "short_break": "#8aa87d",
    "long_break": "#7b9cc7",
    "bg": "#fdf6ed",
    "surface": "#f3e8d8",
    "text": "#4d3828",
    "subtext": "#8c7560",
    "button_bg": "#efe4d4",
    "button_active": "#e0d0bb",
    "ring_bg": "#e8d9c5",
    "white": "#ffffff",
}

RECORDS_PATH = Path(__file__).parent / "pomodoro_records.json"

SUBJECTS = ["数学", "英语", "专业课"]

SUBJECT_COLORS = {
    "数学": "#e8815a",
    "英语": "#d4a853",
    "专业课": "#c47b8a",
}


def _darken(hex_color, factor):
    r = int(hex_color[1:3], 16)
    g = int(hex_color[3:5], 16)
    b = int(hex_color[5:7], 16)
    return f"#{int(r * factor):02x}{int(g * factor):02x}{int(b * factor):02x}"


def _lighten(hex_color, factor):
    r = int(hex_color[1:3], 16)
    g = int(hex_color[3:5], 16)
    b = int(hex_color[5:7], 16)
    r = min(255, int(r + (255 - r) * factor))
    g = min(255, int(g + (255 - g) * factor))
    b = min(255, int(b + (255 - b) * factor))
    return f"#{r:02x}{g:02x}{b:02x}"


def load_config():
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            for k, v in DEFAULT_CONFIG.items():
                if k not in cfg:
                    cfg[k] = v
            return cfg
        except (json.JSONDecodeError, IOError):
            pass
    return dict(DEFAULT_CONFIG)


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except IOError:
        pass


def play_sound():
    if HAS_WINSOUND:
        for _ in range(3):
            winsound.Beep(880, 200)
            time.sleep(0.1)
        winsound.Beep(1100, 500)
    else:
        print("\a")


class RoundedButton(tk.Canvas):
    def __init__(self, parent, text, color, text_color=COLORS["white"],
                 font=None, command=None, width=80, height=38, radius=10,
                 bg=COLORS["bg"]):
        super().__init__(parent, width=width, height=height,
                         bg=bg, highlightthickness=0, cursor="hand2")
        self._text = text
        self._color = color
        self._text_color = text_color
        self._font = font or ("Segoe UI", 10)
        self._command = command
        self._radius = radius
        self._bw = width
        self._bh = height
        self._state = tk.NORMAL
        self._hover = False
        self._pressed = False
        self._canvas_bg = bg

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self._redraw()

    def _on_enter(self, e):
        if self._state == tk.NORMAL:
            self._hover = True
            self._redraw()

    def _on_leave(self, e):
        self._hover = False
        self._pressed = False
        self._redraw()

    def _on_press(self, e):
        if self._state == tk.NORMAL:
            self._pressed = True
            self._redraw()

    def _on_release(self, e):
        if self._state == tk.NORMAL and self._pressed:
            self._pressed = False
            self._redraw()
            if self._command:
                self._command()

    def _redraw(self):
        self.delete("all")
        w, h = self._bw, self._bh
        r = self._radius

        if self._state == tk.DISABLED:
            base = COLORS["surface"]
            text = COLORS["subtext"]
            shadow = _darken(base, 0.92)
        elif self._pressed:
            base = _darken(self._color, 0.8)
            text = self._text_color
            shadow = _darken(base, 0.85)
        elif self._hover:
            base = _lighten(self._color, 0.06)
            text = self._text_color
            shadow = _darken(base, 0.78)
        else:
            base = self._color
            text = self._text_color
            shadow = _darken(base, 0.72)

        # Shadow
        self._draw_rrect(1, 2, w, h + 1, r, fill=shadow)
        # Body
        self._draw_rrect(0, 0, w, h - 1, r, fill=base)
        # Subtle highlight at top
        hl_color = _lighten(base, 0.18)
        self._draw_rrect(1, 1, w - 1, h // 2, r, fill=hl_color)
        self._draw_rrect(0, 0, w, h - 1, r, fill="", outline=hl_color, width=0)
        # Text
        self.create_text(w // 2, (h - 1) // 2, text=self._text,
                         font=self._font, fill=text, tags="text")

    def _draw_rrect(self, x1, y1, x2, y2, r, **kw):
        fill = kw.pop("fill", "")
        outline = kw.pop("outline", "")
        width = kw.pop("width", 0)
        tags = kw.pop("tags", "")

        if fill:
            self.create_oval(x1, y1, x1 + 2 * r, y1 + 2 * r, fill=fill, outline="", tags=tags)
            self.create_oval(x2 - 2 * r, y1, x2, y1 + 2 * r, fill=fill, outline="", tags=tags)
            self.create_oval(x1, y2 - 2 * r, x1 + 2 * r, y2, fill=fill, outline="", tags=tags)
            self.create_oval(x2 - 2 * r, y2 - 2 * r, x2, y2, fill=fill, outline="", tags=tags)
            self.create_rectangle(x1 + r, y1, x2 - r, y2, fill=fill, outline="", tags=tags)
            self.create_rectangle(x1, y1 + r, x2, y2 - r, fill=fill, outline="", tags=tags)
        if outline:
            self.create_oval(x1, y1, x1 + 2 * r, y1 + 2 * r, outline=outline, width=width, tags=tags)
            self.create_oval(x2 - 2 * r, y1, x2, y1 + 2 * r, outline=outline, width=width, tags=tags)
            self.create_oval(x1, y2 - 2 * r, x1 + 2 * r, y2, outline=outline, width=width, tags=tags)
            self.create_oval(x2 - 2 * r, y2 - 2 * r, x2, y2, outline=outline, width=width, tags=tags)
            self.create_line(x1 + r, y1, x2 - r, y1, fill=outline, width=width, tags=tags)
            self.create_line(x1 + r, y2, x2 - r, y2, fill=outline, width=width, tags=tags)
            self.create_line(x1, y1 + r, x1, y2 - r, fill=outline, width=width, tags=tags)
            self.create_line(x2, y1 + r, x2, y2 - r, fill=outline, width=width, tags=tags)

    def set_text(self, text):
        self._text = text
        self._redraw()

    def set_color(self, color, text_color=None):
        self._color = color
        if text_color:
            self._text_color = text_color
        self._redraw()

    def set_state(self, state):
        self._state = state
        self._redraw()

    def set_command(self, cmd):
        self._command = cmd

    def pack(self, **kw):
        super().pack(**kw)

    def grid(self, **kw):
        super().grid(**kw)


class PomodoroTimer:
    def __init__(self):
        self.config = load_config()
        self.root = tk.Tk()
        self.root.title("番茄钟")
        self.root.geometry("420x630")
        self.root.resizable(False, False)
        self.root.configure(bg=COLORS["bg"])

        try:
            self.root.iconbitmap(default="")
        except Exception:
            pass

        self.running = False
        self.paused = False
        self.mode = "work"
        self.elapsed = 0
        self.remaining = self.config["short_break"]
        self.total_seconds = self.remaining
        self.session_count = 0
        self.after_id = None
        self.current_subject = None

        self._build_ui()
        self._update_display()
        self._draw_today_pie()

        if self.config["always_on_top"]:
            self.root.attributes("-topmost", True)

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.bind("<space>", lambda e: self._toggle())
        self.root.bind("<Escape>", lambda e: self._reset())

    def _build_ui(self):
        # --- Top bar ---
        top = tk.Frame(self.root, bg=COLORS["bg"])
        top.pack(fill=tk.X, padx=20, pady=(20, 0))

        tk.Label(
            top, text="POMODORO", font=("Segoe UI", 11, "bold"),
            fg=COLORS["subtext"], bg=COLORS["bg"]
        ).pack(side=tk.LEFT)

        self.top_var = tk.BooleanVar(value=self.config["always_on_top"])
        cb = tk.Checkbutton(
            top, text="置顶", variable=self.top_var,
            command=self._toggle_top, font=("Segoe UI", 9),
            fg=COLORS["subtext"], bg=COLORS["bg"],
            selectcolor=COLORS["surface"], activebackground=COLORS["bg"],
            activeforeground=COLORS["text"]
        )
        cb.pack(side=tk.RIGHT)

        stats_btn = tk.Button(
            top, text="统计", font=("Segoe UI", 9),
            fg=COLORS["subtext"], bg=COLORS["button_bg"],
            activebackground=COLORS["button_active"],
            activeforeground=COLORS["text"],
            relief=tk.FLAT, bd=0, padx=10, pady=2,
            cursor="hand2", command=self._open_stats
        )
        stats_btn.pack(side=tk.RIGHT, padx=(0, 8))

        # --- Timer + Pie row ---
        timer_row = tk.Frame(self.root, bg=COLORS["bg"])
        timer_row.pack(pady=(20, 5))

        self.canvas_size = 240
        self.canvas = tk.Canvas(
            timer_row, width=self.canvas_size, height=self.canvas_size,
            bg=COLORS["bg"], highlightthickness=0
        )
        self.canvas.pack(side=tk.LEFT, padx=(0, 8))
        self.canvas.bind("<Button-1>", lambda e: self._toggle())

        self.pie_canvas = tk.Canvas(
            timer_row, width=160, height=180,
            bg=COLORS["bg"], highlightthickness=0
        )
        self.pie_canvas.pack(side=tk.LEFT)

        # --- Mode tabs ---
        mode_frame = tk.Frame(self.root, bg=COLORS["bg"])
        mode_frame.pack(pady=(0, 10))

        self.mode_buttons = {}
        modes = [("work", "工作"), ("short_break", "短休息"), ("long_break", "长休息")]
        for key, label in modes:
            btn_w = 72 if key != "long_break" else 80
            rb = RoundedButton(
                mode_frame, label, COLORS["button_bg"], COLORS["subtext"],
                font=("Segoe UI", 9), width=btn_w, height=32, radius=8,
                command=lambda k=key: self._switch_mode(k)
            )
            rb.pack(side=tk.LEFT, padx=4)
            self.mode_buttons[key] = rb

        self._highlight_mode()

        # --- Subject selector ---
        self.subject_frame = tk.Frame(self.root, bg=COLORS["bg"])
        self.subject_frame.pack(pady=(0, 8))

        tk.Label(
            self.subject_frame, text="科目", font=("Segoe UI", 9),
            fg=COLORS["subtext"], bg=COLORS["bg"]
        ).pack(side=tk.LEFT, padx=(0, 8))

        self.subject_buttons = {}
        for subj in SUBJECTS:
            rb = RoundedButton(
                self.subject_frame, subj, COLORS["button_bg"], COLORS["subtext"],
                font=("Segoe UI", 9), width=72, height=30, radius=8,
                command=lambda s=subj: self._on_subject_click(s)
            )
            rb.pack(side=tk.LEFT, padx=3)
            self.subject_buttons[subj] = rb
        self._highlight_subject()

        # --- Session counter ---
        self.session_label = tk.Label(
            self.root, text="", font=("Segoe UI", 9),
            fg=COLORS["subtext"], bg=COLORS["bg"]
        )
        self.session_label.pack(pady=(0, 12))

        # --- Control buttons ---
        ctrl = tk.Frame(self.root, bg=COLORS["bg"])
        ctrl.pack(pady=(0, 20))

        self.start_btn = RoundedButton(
            ctrl, "开始", COLORS["work"], COLORS["white"],
            font=("Segoe UI", 11, "bold"), width=110, height=42, radius=12,
            command=self._toggle
        )
        self.start_btn.pack(side=tk.LEFT, padx=6)

        self.reset_btn = RoundedButton(
            ctrl, "重置", COLORS["button_bg"], COLORS["text"],
            font=("Segoe UI", 11), width=110, height=42, radius=12,
            command=self._reset
        )
        self.reset_btn.pack(side=tk.LEFT, padx=6)

        # --- Duration settings ---
        settings_frame = tk.Frame(self.root, bg=COLORS["surface"])
        settings_frame.pack(fill=tk.X, padx=30, pady=(0, 15), ipady=8)

        tk.Label(
            settings_frame, text="时长设置（分钟）", font=("Segoe UI", 9),
            fg=COLORS["subtext"], bg=COLORS["surface"]
        ).pack(pady=(6, 6))

        row = tk.Frame(settings_frame, bg=COLORS["surface"])
        row.pack()

        durations = [
            ("工作", "work_duration", 25),
            ("短休", "short_break", 5),
            ("长休", "long_break", 15),
        ]
        self.spin_vars = {}
        for label, key, default in durations:
            col = tk.Frame(row, bg=COLORS["surface"])
            col.pack(side=tk.LEFT, padx=14)
            tk.Label(
                col, text=label, font=("Segoe UI", 8),
                fg=COLORS["subtext"], bg=COLORS["surface"]
            ).pack()
            var = tk.IntVar(value=self.config[key] // 60)
            self.spin_vars[key] = var
            sp = tk.Spinbox(
                col, from_=1, to=120, textvariable=var, width=4,
                font=("Segoe UI", 11), justify=tk.CENTER,
                fg=COLORS["text"], bg=COLORS["button_bg"],
                buttonbackground=COLORS["button_bg"],
                relief=tk.FLAT, bd=0,
                command=lambda k=key: self._on_duration_change(k)
            )
            sp.pack(pady=(2, 0))
            sp.bind("<FocusOut>", lambda e, k=key: self._on_duration_change(k))
            sp.bind("<Return>", lambda e, k=key: self._on_duration_change(k))

    def _draw_ring(self, fraction):
        self.canvas.delete("timer")
        cx = cy = self.canvas_size // 2
        r = 100
        w = 9

        self.canvas.create_arc(
            cx - r, cy - r, cx + r, cy + r,
            start=90, extent=-359.9, style=tk.ARC,
            width=w, outline=COLORS["ring_bg"], tags="timer"
        )

        if fraction > 0:
            extent = -fraction * 359.9
            color = COLORS[self.mode]
            self.canvas.create_arc(
                cx - r, cy - r, cx + r, cy + r,
                start=90, extent=extent, style=tk.ARC,
                width=w, outline=color, tags="timer"
            )

        if fraction > 0.005:
            angle_rad = math.radians(90 - fraction * 360)
            dot_r = r
            dx = cx + dot_r * math.cos(angle_rad)
            dy = cy - dot_r * math.sin(angle_rad)
            self.canvas.create_oval(
                dx - 6, dy - 6, dx + 6, dy + 6,
                fill=COLORS[self.mode], outline="", tags="timer"
            )

    def _draw_time_text(self, text, sub_text=None):
        self.canvas.delete("text")
        cx = self.canvas_size // 2
        self.canvas.create_text(
            cx, cy := self.canvas_size // 2 - 4, text=text,
            font=("Segoe UI", 40, "bold"), fill=COLORS["text"], tags="text"
        )
        if sub_text:
            self.canvas.create_text(
                cx, cy + 34, text=sub_text,
                font=("Segoe UI", 10), fill=COLORS["subtext"], tags="text"
            )

    def _update_display(self):
        if self.mode == "work":
            mins, secs = divmod(self.elapsed, 60)
            time_str = f"{mins:02d}:{secs:02d}"
            fraction = (self.elapsed % 60) / 60
            self._draw_ring(fraction)

            if not self.running:
                self._draw_time_text(time_str, "点击开始")
            else:
                self._draw_time_text(time_str, "专注中")
        else:
            mins, secs = divmod(self.remaining, 60)
            time_str = f"{mins:02d}:{secs:02d}"
            fraction = 1 - self.remaining / self.total_seconds if self.total_seconds > 0 else 0
            self._draw_ring(fraction)

            if self.paused:
                self._draw_time_text(time_str, "已暂停")
            elif not self.running:
                self._draw_time_text(time_str, "点击开始")
            else:
                mode_names = {"short_break": "短休息", "long_break": "长休息"}
                self._draw_time_text(time_str, mode_names[self.mode])

    def _tick(self):
        if not self.running:
            return
        if self.paused:
            return
        if self.mode == "work":
            self.elapsed += 1
            self._update_display()
            self.after_id = self.root.after(1000, self._tick)
        else:
            if self.remaining > 0:
                self.remaining -= 1
                self._update_display()
                self.after_id = self.root.after(1000, self._tick)
            else:
                self._finish()

    def _finish(self):
        self.running = False
        self.paused = False
        self._update_display()
        self._switch_mode("work")
        threading.Thread(target=play_sound, daemon=True).start()
        self._flash_window()

    def _flash_window(self):
        try:
            self.root.attributes("-topmost", True)
            for _ in range(4):
                self.root.update()
                self.root.attributes("-topmost", False)
                self.root.update()
                time.sleep(0.15)
                self.root.attributes("-topmost", True)
                self.root.update()
                time.sleep(0.15)
            self.root.attributes("-topmost", self.top_var.get())
        except Exception:
            pass

    def _toggle(self):
        if self.mode == "work":
            if not self.running:
                self.running = True
                self.elapsed = 0
                self.start_btn.set_text("结束")
                self.start_btn.set_color("#c47b8a", COLORS["white"])
                self._update_display()
                self.after_id = self.root.after(200, self._tick)
            else:
                self.running = False
                if self.after_id:
                    self.root.after_cancel(self.after_id)
                    self.after_id = None
                self.session_count += 1
                self._update_session_label()
                if self.current_subject is not None and self.elapsed > 0:
                    self._record_elapsed()
                    self._draw_today_pie()
                self.elapsed = 0
                self.start_btn.set_text("开始")
                self.start_btn.set_color(COLORS["work"], COLORS["white"])
                self._update_display()
                threading.Thread(target=play_sound, daemon=True).start()
        else:
            if not self.running:
                self.running = True
                self.paused = False
                self.remaining = self.config[self._duration_key()]
                self.total_seconds = self.remaining
                self.start_btn.set_text("暂停")
                self.start_btn.set_color("#d4a853", COLORS["white"])
                self._update_display()
                self.after_id = self.root.after(200, self._tick)
            elif not self.paused:
                self.paused = True
                self.start_btn.set_text("继续")
                self.start_btn.set_color("#8aa87d", COLORS["white"])
                self._update_display()
            else:
                self.paused = False
                self.start_btn.set_text("暂停")
                self.start_btn.set_color("#d4a853", COLORS["white"])
                self._update_display()
                self.after_id = self.root.after(200, self._tick)

    def _reset(self):
        self.running = False
        self.paused = False
        if self.after_id:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        if self.mode == "work":
            self.elapsed = 0
        else:
            self.remaining = self.config[self._duration_key()]
            self.total_seconds = self.remaining
        self.start_btn.set_text("开始")
        self.start_btn.set_color(COLORS[self.mode], COLORS["white"])
        self._update_display()

    def _switch_mode(self, mode):
        if self.running or self.paused:
            self._reset()
        self.mode = mode
        if mode == "work":
            self.elapsed = 0
        else:
            self.remaining = self.config[self._duration_key()]
            self.total_seconds = self.remaining
        self.start_btn.set_text("开始")
        self.start_btn.set_color(COLORS[self.mode], COLORS["white"])
        self._highlight_mode()
        self._highlight_subject()
        self._update_display()

    def _highlight_mode(self):
        for key, btn in self.mode_buttons.items():
            if key == self.mode:
                btn.set_color(COLORS[key], COLORS["white"])
            else:
                btn.set_color(COLORS["button_bg"], COLORS["subtext"])

    def _duration_key(self):
        return {
            "work": "work_duration",
            "short_break": "short_break",
            "long_break": "long_break",
        }[self.mode]

    def _on_duration_change(self, key):
        mins = self.spin_vars[key].get()
        self.config[key] = max(1, min(120, mins)) * 60
        save_config(self.config)
        if not self.running and not self.paused and key == self._duration_key() and self.mode != "work":
            self.remaining = self.config[key]
            self.total_seconds = self.remaining
            self._update_display()

    def _get_today_subject_data(self):
        from datetime import date
        today = date.today().isoformat()
        records = self._load_records()
        result = {s: 0 for s in SUBJECTS}
        for r in records:
            if r["date"] == today and r["subject"] in result:
                result[r["subject"]] += r["duration"]
        return result

    def _draw_today_pie(self):
        data = self._get_today_subject_data()
        canvas = self.pie_canvas
        canvas.delete("all")

        total = sum(data.values())
        if total == 0:
            canvas.create_text(
                80, 90, text="今日暂无数据",
                font=("Segoe UI", 10), fill=COLORS["subtext"]
            )
            return

        cx, cy, r = 80, 50, 40
        start_angle = 90

        for subj in SUBJECTS:
            val = data[subj]
            if val == 0:
                continue
            extent = -(val / total) * 360
            color = SUBJECT_COLORS[subj]
            canvas.create_arc(
                cx - r, cy - r, cx + r, cy + r,
                start=start_angle, extent=extent,
                fill=color, outline=COLORS["bg"], width=2
            )
            start_angle += extent

        inner_r = 18
        canvas.create_oval(
            cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r,
            fill=COLORS["bg"], outline=""
        )
        canvas.create_text(
            cx, cy, text="今日",
            font=("Segoe UI", 8), fill=COLORS["subtext"]
        )

        # Vertical legend
        lx = 20
        ly = 105
        for subj in SUBJECTS:
            val = data[subj]
            if val == 0:
                label = f"{subj}  0m"
            elif val < 60:
                label = f"{subj}  {val}s"
            elif val < 3600:
                label = f"{subj}  {val // 60}m"
            else:
                h = val // 3600
                m = (val % 3600) // 60
                label = f"{subj}  {h}h{m}m" if m > 0 else f"{subj}  {h}h"
            color = SUBJECT_COLORS[subj]
            canvas.create_oval(lx - 4, ly - 3, lx + 4, ly + 3, fill=color, outline="")
            canvas.create_text(
                lx + 12, ly + 2, text=label, anchor=tk.W,
                font=("Segoe UI", 9), fill=COLORS["text"]
            )
            ly += 22

    def _toggle_top(self):
        self.config["always_on_top"] = self.top_var.get()
        self.root.attributes("-topmost", self.top_var.get())
        save_config(self.config)

    def _update_session_label(self):
        total = self.session_count
        if total == 0:
            self.session_label.config(text="")
        else:
            self.session_label.config(text=f"已完成 {total} 个番茄")

    def _load_records(self):
        if RECORDS_PATH.exists():
            try:
                with open(RECORDS_PATH, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                pass
        return []

    def _save_records(self, records):
        try:
            with open(RECORDS_PATH, "w", encoding="utf-8") as f:
                json.dump(records, f, ensure_ascii=False, indent=2)
        except IOError:
            pass

    def _record_elapsed(self):
        from datetime import datetime, date
        record = {
            "date": date.today().isoformat(),
            "subject": self.current_subject,
            "duration": self.elapsed,
            "timestamp": datetime.now().isoformat(timespec="seconds"),
        }
        records = self._load_records()
        records.append(record)
        self._save_records(records)

    def _on_subject_click(self, subject):
        if self.mode != "work":
            return
        self.current_subject = subject
        self._highlight_subject()

    def _highlight_subject(self):
        for name, btn in self.subject_buttons.items():
            if self.mode == "work":
                btn.set_state(tk.NORMAL)
                if name == self.current_subject:
                    btn.set_color(SUBJECT_COLORS[name], COLORS["white"])
                else:
                    btn.set_color(COLORS["button_bg"], COLORS["subtext"])
            else:
                btn.set_state(tk.DISABLED)
                btn.set_color(COLORS["surface"], COLORS["subtext"])

    def _open_stats(self):
        records = self._load_records()
        StatsWindow(self.root, records)

    def _on_close(self):
        save_config(self.config)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


class StatsWindow:
    def __init__(self, parent, records):
        self.parent = parent
        self.records = records
        self.window = tk.Toplevel(parent)
        self.window.title("统计")
        self.window.geometry("560x700")
        self.window.configure(bg=COLORS["bg"])
        self.window.resizable(False, False)
        self.window.transient(parent)
        self._section_canvases = {}
        self._section_collapsed = {}
        self._section_icons = {}
        self._build_ui()

    def _build_ui(self):
        tk.Label(
            self.window, text="统计", font=("Segoe UI", 16, "bold"),
            fg=COLORS["text"], bg=COLORS["bg"]
        ).pack(pady=(20, 10))

        from datetime import date, timedelta
        today = date.today()
        monday = today - timedelta(days=today.weekday())
        month_start = today.replace(day=1)

        day_data = self._aggregate(
            lambda r: r["date"] == today.isoformat()
        )
        self._draw_section("今日", day_data)

        week_data = self._aggregate(
            lambda r: monday.isoformat() <= r["date"] <= today.isoformat()
        )
        self._draw_section("本周", week_data)

        month_data = self._aggregate(
            lambda r: month_start.isoformat() <= r["date"] <= today.isoformat()
        )
        self._draw_section("本月", month_data)

        RoundedButton(
            self.window, "关闭", COLORS["button_bg"], COLORS["text"],
            font=("Segoe UI", 10), width=100, height=36, radius=10,
            command=self.window.destroy
        ).pack(pady=(10, 20))

    def _aggregate(self, date_filter_fn):
        result = {s: 0 for s in SUBJECTS}
        for r in self.records:
            if date_filter_fn(r) and r["subject"] in result:
                result[r["subject"]] += r["duration"]
        return result

    def _draw_section(self, title, data):
        header = tk.Frame(self.window, bg=COLORS["bg"], cursor="hand2")
        header.pack(fill=tk.X, padx=40, pady=(8, 0))

        icon = tk.Label(
            header, text="▶", font=("Segoe UI", 10, "bold"),
            fg=COLORS["subtext"], bg=COLORS["bg"], cursor="hand2"
        )
        icon.pack(side=tk.LEFT, padx=(0, 6))

        tk.Label(
            header, text=title, font=("Segoe UI", 12, "bold"),
            fg=COLORS["text"], bg=COLORS["bg"], cursor="hand2"
        ).pack(side=tk.LEFT)

        def toggle(e=None):
            self._toggle_section(title)

        header.bind("<Button-1>", toggle)
        icon.bind("<Button-1>", toggle)

        canvas = tk.Canvas(
            self.window, width=500, height=170,
            bg=COLORS["bg"], highlightthickness=0
        )
        self._draw_section_pie(canvas, data, title)

        self._section_canvases[title] = canvas
        self._section_collapsed[title] = True
        self._section_icons[title] = icon

    def _draw_section_pie(self, canvas, data, title):
        canvas.delete("all")
        w, h = 500, 170
        total = sum(data.values())

        if total == 0:
            canvas.create_text(
                w // 2, h // 2, text="暂无数据",
                font=("Segoe UI", 14), fill=COLORS["subtext"]
            )
            return

        cx, cy, r = 120, 85, 60
        start_angle = 90

        for subj in SUBJECTS:
            val = data[subj]
            if val == 0:
                continue
            extent = -(val / total) * 360
            color = SUBJECT_COLORS[subj]
            canvas.create_arc(
                cx - r, cy - r, cx + r, cy + r,
                start=start_angle, extent=extent,
                fill=color, outline=COLORS["bg"], width=2
            )
            start_angle += extent

        inner_r = 28
        canvas.create_oval(
            cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r,
            fill=COLORS["bg"], outline=""
        )
        total_label = self._fmt(total)
        canvas.create_text(cx, cy - 4, text=total_label,
                           font=("Segoe UI", 12, "bold"), fill=COLORS["text"])
        canvas.create_text(cx, cy + 14, text="总计",
                           font=("Segoe UI", 8), fill=COLORS["subtext"])

        # Legend on the right
        lx = 230
        ly = 55
        for subj in SUBJECTS:
            val = data[subj]
            pct = f"{(val / total) * 100:.0f}%" if total > 0 else "0%"
            dur = self._fmt(val)
            label = f"{subj}    {dur}    {pct}"
            color = SUBJECT_COLORS[subj]
            canvas.create_oval(lx - 6, ly - 5, lx + 6, ly + 5, fill=color, outline="")
            canvas.create_text(
                lx + 18, ly + 2, text=label, anchor=tk.W,
                font=("Segoe UI", 12), fill=COLORS["text"]
            )
            ly += 34

    @staticmethod
    def _fmt(seconds):
        if seconds < 60:
            return f"{seconds}s"
        h = seconds // 3600
        m = (seconds % 3600) // 60
        if h > 0:
            return f"{h}h {m}m" if m > 0 else f"{h}h"
        return f"{m}m"

    def _toggle_section(self, title):
        canvas = self._section_canvases[title]
        icon = self._section_icons[title]
        is_collapsed = self._section_collapsed[title]

        if is_collapsed:
            canvas.pack(after=icon.master, pady=(5, 5))
            icon.config(text="▼")
        else:
            canvas.pack_forget()
            icon.config(text="▶")

        self._section_collapsed[title] = not is_collapsed



def main():
    timer = PomodoroTimer()
    timer.run()


if __name__ == "__main__":
    main()
