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
    "work": "#e74c3c",
    "short_break": "#2ecc71",
    "long_break": "#3498db",
    "bg": "#1e1e2e",
    "surface": "#2a2a3e",
    "text": "#cdd6f4",
    "subtext": "#a6adc8",
    "button_bg": "#3a3a52",
    "button_active": "#4a4a62",
    "ring_bg": "#313148",
    "white": "#ffffff",
}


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


class PomodoroTimer:
    def __init__(self):
        self.config = load_config()
        self.root = tk.Tk()
        self.root.title("番茄钟")
        self.root.geometry("420x580")
        self.root.resizable(False, False)
        self.root.configure(bg=COLORS["bg"])

        try:
            self.root.iconbitmap(default="")
        except Exception:
            pass

        self.running = False
        self.paused = False
        self.mode = "work"
        self.remaining = self.config["work_duration"]
        self.total_seconds = self.remaining
        self.session_count = 0
        self.after_id = None

        self._build_ui()
        self._update_display()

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

        # --- Canvas timer ---
        self.canvas_size = 300
        self.canvas = tk.Canvas(
            self.root, width=self.canvas_size, height=self.canvas_size,
            bg=COLORS["bg"], highlightthickness=0
        )
        self.canvas.pack(pady=(30, 10))
        self.canvas.bind("<Button-1>", lambda e: self._toggle())

        # --- Mode tabs ---
        mode_frame = tk.Frame(self.root, bg=COLORS["bg"])
        mode_frame.pack(pady=(0, 10))

        self.mode_buttons = {}
        modes = [("work", "工作"), ("short_break", "短休息"), ("long_break", "长休息")]
        for key, label in modes:
            btn = tk.Button(
                mode_frame, text=label, font=("Segoe UI", 9),
                fg=COLORS["subtext"], bg=COLORS["button_bg"],
                activebackground=COLORS["button_active"],
                activeforeground=COLORS["white"],
                relief=tk.FLAT, bd=0, padx=14, pady=6,
                cursor="hand2",
                command=lambda k=key: self._switch_mode(k)
            )
            btn.pack(side=tk.LEFT, padx=4)
            self.mode_buttons[key] = btn

        self._highlight_mode()

        # --- Session counter ---
        self.session_label = tk.Label(
            self.root, text="", font=("Segoe UI", 9),
            fg=COLORS["subtext"], bg=COLORS["bg"]
        )
        self.session_label.pack(pady=(0, 15))

        # --- Control buttons ---
        ctrl = tk.Frame(self.root, bg=COLORS["bg"])
        ctrl.pack(pady=(0, 20))

        self.start_btn = tk.Button(
            ctrl, text="开始", font=("Segoe UI", 11, "bold"),
            fg=COLORS["white"], bg=COLORS["work"],
            activebackground="#c0392b", activeforeground=COLORS["white"],
            relief=tk.FLAT, bd=0, padx=28, pady=10,
            cursor="hand2", command=self._toggle
        )
        self.start_btn.pack(side=tk.LEFT, padx=6)

        self.reset_btn = tk.Button(
            ctrl, text="重置", font=("Segoe UI", 11),
            fg=COLORS["text"], bg=COLORS["button_bg"],
            activebackground=COLORS["button_active"],
            activeforeground=COLORS["white"],
            relief=tk.FLAT, bd=0, padx=28, pady=10,
            cursor="hand2", command=self._reset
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
        r = 130
        w = 10

        # Background ring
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

        # Dot at end of progress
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
            font=("Segoe UI", 52, "bold"), fill=COLORS["text"], tags="text"
        )
        if sub_text:
            self.canvas.create_text(
                cx, cy + 40, text=sub_text,
                font=("Segoe UI", 11), fill=COLORS["subtext"], tags="text"
            )

    def _update_display(self):
        mins, secs = divmod(self.remaining, 60)
        time_str = f"{mins:02d}:{secs:02d}"
        fraction = 1 - self.remaining / self.total_seconds if self.total_seconds > 0 else 0
        self._draw_ring(fraction)

        if self.paused:
            self._draw_time_text(time_str, "已暂停")
        elif not self.running:
            self._draw_time_text(time_str, "点击开始")
        else:
            mode_names = {"work": "专注中", "short_break": "短休息", "long_break": "长休息"}
            self._draw_time_text(time_str, mode_names[self.mode])

    def _tick(self):
        if self.paused or not self.running:
            return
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

        if self.mode == "work":
            self.session_count += 1
            self._update_session_label()
            if self.session_count % self.config["long_break_interval"] == 0:
                self._switch_mode("long_break")
            else:
                self._switch_mode("short_break")
        else:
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
        if not self.running:
            self.running = True
            self.paused = False
            self.remaining = self.config[self._duration_key()]
            self.total_seconds = self.remaining
            self.start_btn.config(text="暂停", bg="#f39c12", activebackground="#e67e22")
            self._update_display()
            self.after_id = self.root.after(200, self._tick)
        elif not self.paused:
            self.paused = True
            self.start_btn.config(text="继续", bg="#2ecc71", activebackground="#27ae60")
            self._update_display()
        else:
            self.paused = False
            self.start_btn.config(text="暂停", bg="#f39c12", activebackground="#e67e22")
            self._update_display()
            self.after_id = self.root.after(200, self._tick)

    def _reset(self):
        self.running = False
        self.paused = False
        if self.after_id:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        self.remaining = self.config[self._duration_key()]
        self.total_seconds = self.remaining
        self.start_btn.config(text="开始", bg=COLORS["work"], activebackground="#c0392b")
        self._update_display()

    def _switch_mode(self, mode):
        if self.running or self.paused:
            self._reset()
        self.mode = mode
        self.remaining = self.config[self._duration_key()]
        self.total_seconds = self.remaining
        self.start_btn.config(text="开始", bg=COLORS[self.mode], activebackground="#c0392b")
        self._highlight_mode()
        self._update_display()

    def _highlight_mode(self):
        for key, btn in self.mode_buttons.items():
            if key == self.mode:
                btn.config(fg=COLORS["white"], bg=COLORS[key])
            else:
                btn.config(fg=COLORS["subtext"], bg=COLORS["button_bg"])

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
        if not self.running and not self.paused and key == self._duration_key():
            self.remaining = self.config[key]
            self.total_seconds = self.remaining
            self._update_display()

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

    def _on_close(self):
        save_config(self.config)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    timer = PomodoroTimer()
    timer.run()


if __name__ == "__main__":
    main()
