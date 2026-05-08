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

RECORDS_PATH = Path(__file__).parent / "pomodoro_records.json"

SUBJECTS = ["数学", "英语", "专业课"]

SUBJECT_COLORS = {
    "数学": "#e17055",
    "英语": "#74b9ff",
    "专业课": "#a29bfe",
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
        self.remaining = self.config["work_duration"]
        self.total_seconds = self.remaining
        self.session_count = 0
        self.after_id = None
        self.current_subject = None
        self.subject_buttons = {}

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

        self.stats_btn = tk.Button(
            top, text="统计", font=("Segoe UI", 9),
            fg=COLORS["subtext"], bg=COLORS["button_bg"],
            activebackground=COLORS["button_active"],
            activeforeground=COLORS["white"],
            relief=tk.FLAT, bd=0, padx=10, pady=2,
            cursor="hand2", command=self._open_stats
        )
        self.stats_btn.pack(side=tk.RIGHT, padx=(0, 8))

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

        # --- Subject selector ---
        self.subject_frame = tk.Frame(self.root, bg=COLORS["bg"])
        self.subject_frame.pack(pady=(0, 8))

        tk.Label(
            self.subject_frame, text="科目", font=("Segoe UI", 9),
            fg=COLORS["subtext"], bg=COLORS["bg"]
        ).pack(side=tk.LEFT, padx=(0, 8))

        for subj in SUBJECTS:
            btn = tk.Button(
                self.subject_frame, text=subj, font=("Segoe UI", 9),
                fg=COLORS["subtext"], bg=COLORS["button_bg"],
                activebackground=COLORS["button_active"],
                activeforeground=COLORS["white"],
                relief=tk.FLAT, bd=0, padx=12, pady=4,
                cursor="hand2",
                command=lambda s=subj: self._on_subject_click(s)
            )
            btn.pack(side=tk.LEFT, padx=3)
            self.subject_buttons[subj] = btn
        self._highlight_subject()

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
            if self.current_subject is not None:
                self._record_work_session()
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
        self._highlight_subject()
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

    def _record_work_session(self):
        from datetime import datetime, date
        record = {
            "date": date.today().isoformat(),
            "subject": self.current_subject,
            "duration": self.total_seconds,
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
                btn.config(state=tk.NORMAL)
                if name == self.current_subject:
                    btn.config(fg=COLORS["white"], bg=SUBJECT_COLORS[name])
                else:
                    btn.config(fg=COLORS["subtext"], bg=COLORS["button_bg"])
            else:
                btn.config(state=tk.DISABLED, fg=COLORS["subtext"], bg=COLORS["surface"])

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
        self.window.geometry("560x520")
        self.window.configure(bg=COLORS["bg"])
        self.window.resizable(False, False)
        self.window.transient(parent)
        self._build_ui()

    def _build_ui(self):
        tk.Label(
            self.window, text="统计", font=("Segoe UI", 16, "bold"),
            fg=COLORS["text"], bg=COLORS["bg"]
        ).pack(pady=(20, 10))

        from datetime import date, timedelta
        today = date.today()
        monday = today - timedelta(days=today.weekday())

        today_data = self._aggregate(
            lambda r: r["date"] == today.isoformat()
        )
        self._draw_section("今日", today_data)

        week_data = self._aggregate(
            lambda r: monday.isoformat() <= r["date"] <= today.isoformat()
        )
        self._draw_section("本周", week_data)

        tk.Button(
            self.window, text="关闭", font=("Segoe UI", 10),
            fg=COLORS["text"], bg=COLORS["button_bg"],
            activebackground=COLORS["button_active"],
            activeforeground=COLORS["white"],
            relief=tk.FLAT, bd=0, padx=24, pady=8,
            cursor="hand2", command=self.window.destroy
        ).pack(pady=(10, 20))

    def _aggregate(self, date_filter_fn):
        result = {s: 0 for s in SUBJECTS}
        for r in self.records:
            if date_filter_fn(r) and r["subject"] in result:
                result[r["subject"]] += r["duration"]
        return result

    def _draw_section(self, title, data):
        header = tk.Frame(self.window, bg=COLORS["bg"])
        header.pack(fill=tk.X, padx=40, pady=(10, 0))
        tk.Label(
            header, text=title, font=("Segoe UI", 12, "bold"),
            fg=COLORS["text"], bg=COLORS["bg"]
        ).pack(side=tk.LEFT)

        canvas = tk.Canvas(
            self.window, width=500, height=190,
            bg=COLORS["bg"], highlightthickness=0
        )
        canvas.pack(pady=(5, 5))
        self._draw_bar_chart(canvas, data)

    def _draw_bar_chart(self, canvas, data):
        canvas.delete("all")
        w = 500
        h = 190

        max_val = max(data.values()) if data else 0
        if max_val == 0:
            canvas.create_text(
                w // 2, h // 2, text="暂无数据",
                font=("Segoe UI", 14), fill=COLORS["subtext"]
            )
            return

        if max_val < 60:
            max_val = 60

        chart_left = 70
        chart_right = w - 20
        chart_top = 30
        chart_bottom = h - 25
        bar_area_w = chart_right - chart_left
        bar_w = 80
        n = len(SUBJECTS)
        gap = (bar_area_w - n * bar_w) / (n + 1)

        for pct in (0, 0.25, 0.5, 0.75, 1.0):
            y = chart_bottom - pct * (chart_bottom - chart_top)
            canvas.create_line(chart_left - 5, y, chart_right, y,
                               fill=COLORS["ring_bg"], dash=(4, 4))
            val_secs = int(max_val * pct)
            label = self._format_duration(val_secs)
            canvas.create_text(chart_left - 10, y, text=label, anchor=tk.E,
                               font=("Segoe UI", 8), fill=COLORS["subtext"])

        canvas.create_line(chart_left, chart_bottom, chart_right, chart_bottom,
                           fill=COLORS["subtext"], width=1)

        for i, subj in enumerate(SUBJECTS):
            val = data.get(subj, 0)
            bar_h = (val / max_val) * (chart_bottom - chart_top) if max_val > 0 else 0
            x1 = chart_left + gap + i * (bar_w + gap)
            y1 = chart_bottom - bar_h
            x2 = x1 + bar_w
            y2 = chart_bottom

            color = SUBJECT_COLORS[subj]
            canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline="")

            canvas.create_text(
                x1 + bar_w / 2, y1 - 12,
                text=self._format_duration(val),
                font=("Segoe UI", 9, "bold"), fill=COLORS["text"]
            )

            canvas.create_text(
                x1 + bar_w / 2, chart_bottom + 15,
                text=subj, font=("Segoe UI", 10), fill=COLORS["subtext"]
            )

    @staticmethod
    def _format_duration(seconds):
        if seconds < 60:
            return f"{seconds}s"
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        if hours > 0:
            return f"{hours}h {minutes}m" if minutes > 0 else f"{hours}h"
        return f"{minutes}m"


def main():
    timer = PomodoroTimer()
    timer.run()


if __name__ == "__main__":
    main()
