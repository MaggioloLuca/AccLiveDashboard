"""ACC live dashboard. Windows, no extra packages:  python acc_dashboard.py"""
import atexit
import bisect
import csv
import json
import math
import ctypes
import mmap
import os
import shutil
import socket
import struct
import time
import tkinter as tk
from collections import deque
from datetime import datetime
from tkinter import filedialog, messagebox

try:   # optional: pip install tkinterdnd2  (drag and drop of session files)
    from tkinterdnd2 import DND_FILES, TkinterDnD
except ImportError:
    TkinterDnD = None

BG, PANEL, CARD, GRID = "#0f1115", "#161a20", "#1d222a", "#2a303a"
FG, DIM, ACCENT, LAP = "#e6e8eb", "#7c8590", "#3b9cff", "#ffd166"
WHEELS = ["FL", "FR", "RL", "RR"]
WHEEL_COLORS = ["#4aa3ff", "#ff9f43", "#3ddc97", "#ff5c6c"]
NAMES = WHEELS + WHEELS
COLORS = WHEEL_COLORS + WHEEL_COLORS
# title, series indexes, minimum visible span, label format
PANELS = [("Pressure (psi)", range(0, 4), 0.6, "{:.1f}"),
          ("Core temperature (°C)", range(4, 8), 8, "{:.0f}")]
SPECIAL = {"gt2": "GT2", "gt3": "GT3", "gt4": "GT4", "gtc": "GTC", "evo": "Evo", "amg": "AMG",
           "bmw": "BMW", "ktm": "KTM", "amr": "AMR", "lms": "LMS", "cota": "COTA", "tcx": "TCX"}


SESSIONS = {0: "Practice", 1: "Qualifying", 2: "Race", 3: "Hotlap", 4: "Time attack",
            5: "Drift", 6: "Drag", 7: "Hotstint", 8: "Superpole"}
GRIPS = ["Green", "Fast", "Optimum", "Greasy", "Damp", "Wet", "Flooded"]


def pretty(raw):   # "ford_mustang_gt3" -> "Ford Mustang GT3"
    return " ".join(SPECIAL.get(w.lower(), w.capitalize()) for w in raw.replace("-", "_").split("_") if w)
SAVED_SHOW_S = 5      # seconds the saved file name stays visible
WINDOW_S = 300        # seconds of history shown
STORE_EVERY = 0.2     # seconds between stored points
TICK_MS = 100         # read + redraw rate
APP_NAME, VERSION, DEVELOPER, BUILD_DATE = "ACC Live Dashboard", "0.1", "Luca Maggiolo", "2026-12-12"
ICON_B64 = (
    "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"
    "WpsgvvHx8rlAyIDrGmNZUuI4Djff/CdmzJhRUbAfZMVorT+SeAhWwQ81U13XJRwOk0gkcByHVatW0dHRgeM41NXVMXLkSOrq6jZp"
    "vgaiCaA+lSARi7Cuq5e+vn7u+MttHlOlxDUm8JTDPi338BHXQcle1ibEnwauFV59ByempDW9LsXC7n6UlMy74w5OO+00DjvscPr7"
    "+zdJrMCOD4fDG03nD5PrruuSTqe3ulyvJn4qlaKjo4ObbrqJefPm8dabb5LOeP5UOBymra2NGTNmcM455zBt2jSKxSKO42wkYh2t"
    "EcCOY7Zj3l13c/+99yCltwBkWizGK8WiKhrjGK8+0m/wKvSqzc2AYHocBBwjhXBdY6zvbT+C748dyfgnXmFlyYNBrr76ag49dOYm"
    "iWSMJpVK8fhjjzF//nwymUywMPJDt0gkwmemf4ZjjzuOUqn0kZi3pb5FKpXitttu46KLLmLVqlUbXVMul1m+fDnLly9nzpw5nHvu"
    "ufziF78gGo1SLpcHMSHAqV3X5bfX/Lpyvs2yuH7YMK7r6+Oavj5Lemv7ZwP7A09uzmsO7ny/FBgB9i7JmEkfMtWYWfuZ63bevhKV"
    "klKaBQ88aPr602b1mrVm7bp2s3Zdu1m1eo3JZHPmqqt+tcU5PJvav/zlrwy695q160xnV7fZc88plWv2O+oE8+Wf/cZ8+We/Mfsd"
    "dULl/NSpU41t2yabzZpcLlfZ0+m0McaYSy+9dBBGFBwnLWVqrSr8SSlj+dG1/fbbz6xfv94Ui0WTyWQq98xkMsZ1XfP0008bIYSR"
    "/vU/aWoyb4wZY54bNcrsGA4bwPZXId+zYRxGVv3XeO/xOlQgjAHrP0YPJ2UpMmWbk1sbGR2LeMat1tz+178SDocrS3qMMUQiEVav"
    "Xs2PfnSJN71CoS2RO95SIiEQvuP0+99fzzPPPEMymWQgZPDxxc4NN9zAD3/4Q0KWBUKgHYez25pZMGUir+67G69Pn8z8HbfnP2rr"
    "GOl7xdFwmEWLFnHKKadUFpRUzygpJbfcckulYsvYRJTTR7XQ4zgkpeSMmpqA4AaveswOVTHxiggKGHC8gJBrjNMaDlnHNddTdF1c"
    "oC4c4tTWRn6+fC0CmD//ftavv4RoNOotwvMZ8N57y8hms54F4bp8fngTMekV0hMbiSvoyxTRxqCARwsF+n1d8Prrr3HQQQd9bDGk"
    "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"
)   # sidebar icon (96x96 PNG)
LIVE = 2              # ACC status: 0 off, 1 replay, 2 live, 3 pause


def lap_time(ms):
    return f"{ms // 60000}:{ms % 60000 / 1000:06.3f}" if ms > 0 else ""


class ACC:
    """Reads ACC shared memory (always open, always live)."""
    def __init__(self):
        self.phys = mmap.mmap(-1, 4096, "Local\\acpmf_physics")
        self.gfx = mmap.mmap(-1, 4096, "Local\\acpmf_graphics")
        self.stat = mmap.mmap(-1, 4096, "Local\\acpmf_static")

    def text(self, offset):   # 33 UTF-16 characters
        return self.stat[offset:offset + 66].decode("utf-16-le", "ignore").split("\0")[0]

    def read(self):
        u = struct.unpack_from
        return dict(status=u("<i", self.gfx, 4)[0], laps=u("<i", self.gfx, 132)[0],
                    last_ms=u("<i", self.gfx, 144)[0], psi=u("<4f", self.phys, 88),
                    core=u("<4f", self.phys, 152), air_road=u("<2f", self.phys, 288),
                    car=self.text(68), track=self.text(134), session=u("<i", self.gfx, 8)[0],
                    grip=u("<i", self.gfx, 1556)[0], ballast=u("<f", self.phys, 280)[0],
                    fuel=u("<f", self.phys, 12)[0], in_pit=u("<i", self.gfx, 160)[0],
                    capacity=u("<f", self.stat, 416)[0],
                    sector=u("<i", self.gfx, 164)[0], sector_ms=u("<i", self.gfx, 168)[0])


class History:
    def __init__(self):
        n = int(WINDOW_S / STORE_EVERY) + 10
        self.t = deque(maxlen=n)
        self.s = [deque(maxlen=n) for _ in NAMES]
        self.laps = []    # [time, lap number, lap time ms]
        self.fuel_laps = []   # [lap, litres used or None (pit lap), litres left]
        self.sectors = []     # [time, sector just completed (1 or 2), sector time ms]
        self.clock = 0.0  # only advances while live


class Session:
    """A recorded CSV (or an empty placeholder)."""
    def __init__(self, path=None):
        self.name, self.meta, self.t, self.laps, self.clock = "", {}, [], [], 0
        self.s, self.lap, self.air, self.road = [[] for _ in range(8)], [], [], []
        self.fuel, self.fuel_laps, self.sectors = [], [], []
        if path:
            self.load(path)

    def load(self, path):
        cols, rows = None, []
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.reader(f):
                if not r:
                    continue
                if r[0].startswith("#"):
                    self.meta[r[0].lstrip("# ")] = r[1] if len(r) > 1 else ""
                elif cols is None:
                    cols = r
                else:
                    rows.append(r)
        ix = {c: i for i, c in enumerate(cols)}
        col = lambda name: [float(r[ix[name]] or 0) for r in rows] if name in ix else [0.0] * len(rows)
        self.name = os.path.basename(path)
        self.t = col("time_s")
        self.s = [col(f"psi_{w}") for w in WHEELS] + [col(f"core_c_{w}") for w in WHEELS]
        self.lap, self.air, self.road = [int(v) for v in col("lap")], col("air_c"), col("track_c")
        ms = [int(v) for v in col("last_lap_ms")]
        self.clock = self.t[-1] if self.t else 0
        self.laps = [[self.t[i], self.lap[i] - 1, ms[min(i + 10, len(ms) - 1)]]   # lap time lands ~2 s later
                     for i in range(1, len(rows)) if self.lap[i] > self.lap[i - 1]]
        sec, sms = [int(v) for v in col("sector")], [int(v) for v in col("last_sector_ms")]
        self.sectors = [[self.t[i], sec[i], sms[min(i + 10, len(rows) - 1)]]
                        for i in range(1, len(rows)) if sec[i] == sec[i - 1] + 1]
        self.fuel, pit = col("fuel_l"), col("in_pit")   # per-lap fuel, like the live tab
        on_line = self.meta.get("start_line", "yes" if self.meta.get("mode", "").endswith("laps") else "no") == "yes"
        base = self.fuel[0] if rows and on_line else None
        seen_pit = bool(rows) and pit[0] > 0
        for i in range(1, len(rows)):
            if self.lap[i] > self.lap[i - 1]:
                if base is not None:
                    used = base - self.fuel[i]
                    self.fuel_laps.append([self.lap[i] - 1, None if seen_pit or used <= 0 else used, self.fuel[i]])
                base, seen_pit = self.fuel[i], False
            seen_pit = seen_pit or pit[i] > 0


def mmss(t):
    return f"{int(t) // 60:02d}:{int(t) % 60:02d}"


def series_stats(series):   # [(min, max, avg)] per series
    return [(min(s), max(s), sum(s) / len(s)) for s in series] if series and series[0] else None


def enable_drop(widget, callback):
    widget.drop_target_register(DND_FILES)
    widget.dnd_bind("<<Drop>>", lambda e: callback(widget.tk.splitlist(e.data)[0]))
    for child in widget.winfo_children():
        enable_drop(child, callback)


def button(parent, text, bg, command, **kw):
    return tk.Button(parent, text=text, bg=bg, fg="white", activebackground=bg, activeforeground="white",
                     relief="flat", bd=0, cursor="hand2", command=command, font=("Segoe UI", 10, "bold"), **kw)


class Plot(tk.Canvas):
    def __init__(self, master, hist, live, on_move=None):
        super().__init__(master, bg=CARD, highlightthickness=0)
        self.h, self.live, self.on_move, self.mx, self.hover = hist, live, on_move, None, None
        self.bind("<Motion>", lambda e: self.moved(e.x))
        self.bind("<Leave>", lambda e: self.moved(None))
        if on_move:
            self.bind("<Configure>", lambda e: on_move())

    def moved(self, x):
        self.mx = x
        if self.on_move:
            self.on_move()

    def draw(self):
        h = self.h
        self.delete("all")
        self.hover = None
        W, H = self.winfo_width(), self.winfo_height()
        if len(h.t) < 2:
            self.create_text(W / 2, H / 2, fill=DIM, font=("Segoe UI", 12),
                             text="Waiting for live data from ACC..." if self.live
                             else "Open or drop a recorded session (.csv)")
            return
        L, R, T, B, GAP = 58, 16, 8, 24, 26
        ph = (H - T - B - GAP * (len(PANELS) - 1)) / len(PANELS)
        x1 = h.clock if self.live else max(h.t[-1], 1)
        x0 = x1 - WINDOW_S if self.live else 0
        span = x1 - x0
        X = lambda t: L + (t - x0) / span * (W - L - R)
        if self.live:
            marks = [(x1 - m * 60, "now" if m == 0 else f"-{m}m") for m in range(WINDOW_S // 60 + 1)]
        else:
            tick = 60 if span <= 1200 else 300 if span <= 7200 else 900
            marks = [(t, f"{t // 60}m") for t in range(0, int(x1) + 1, tick)]
        if self.mx is not None and L <= self.mx <= W - R:   # nearest sample under the cursor
            t = x0 + (self.mx - L) / (W - L - R) * span
            i = bisect.bisect_left(h.t, t)
            i = min(max(i, 1), len(h.t) - 1)
            i = i - 1 if t - h.t[i - 1] < h.t[i] - t else i
            self.hover = i if h.t[i] >= x0 else None
        step = max(1, len(h.t) // 600)
        ts = list(h.t)[::step]
        small = ("Segoe UI", 8)
        for p, (title, idx, minspan, fmt) in enumerate(PANELS):
            top = T + p * (ph + GAP)
            bot = top + ph
            cols = [list(h.s[i])[::step] for i in idx]
            vals = [v for c in cols for v in c]
            lo, hi = min(vals), max(vals)
            if hi - lo < minspan:
                mid = (hi + lo) / 2
                lo, hi = mid - minspan / 2, mid + minspan / 2
            pad = (hi - lo) * 0.08
            lo, hi = max(0, lo - pad), hi + pad
            Y = lambda v: bot - (v - lo) / (hi - lo) * (bot - top)
            for k in range(5):
                v = lo + (hi - lo) * k / 4
                self.create_line(L, Y(v), W - R, Y(v), fill=GRID)
                self.create_text(L - 6, Y(v), text=fmt.format(v), fill=DIM, anchor="e", font=small)
            for t, label in marks:
                self.create_line(X(t), top, X(t), bot, fill=GRID)
                if p == len(PANELS) - 1:
                    self.create_text(X(t), bot + 12, text=label, fill=DIM, font=small)
            for i, col in zip(idx, cols):
                pts = [c for t, v in zip(ts, col) for c in (X(t), Y(v))]
                self.create_line(pts, fill=COLORS[i], width=2)
            self.create_text(L + 8, top + 10, text=title, fill=DIM, anchor="w", font=("Segoe UI", 9, "bold"))
            x = W - R - 8
            for i in reversed(idx):
                self.create_text(x, top + 10, text=NAMES[i], fill=COLORS[i], anchor="e", font=("Segoe UI", 9, "bold"))
                x -= 52
        for st, n, ms in h.sectors:   # sector boundaries (S1 | S2 | S3)
            if st >= x0:
                self.create_line(X(st), T, X(st), H - B, fill="#8a94a3", dash=(2, 4))
                self.create_text(X(st) + 4, H - B - 4, anchor="sw", fill="#8a94a3", font=("Segoe UI", 9, "bold"),
                                 text=f"S{n}\n{lap_time(ms)}")
        for lt, lap, ms in h.laps:   # start/finish line crossings
            if lt >= x0:
                self.create_line(X(lt), T, X(lt), H - B, fill=LAP, dash=(4, 3), width=2)
                self.create_text(X(lt) + 4, H - B - 4, anchor="sw", fill=LAP, font=("Segoe UI", 9, "bold"),
                                 text=f"S/F  L{lap}\n{lap_time(ms)}")
        if self.hover is not None:   # cursor line + time
            hx, ht = X(h.t[self.hover]), h.t[self.hover]
            self.create_line(hx, T, hx, H - B, fill=FG, width=1)
            self.create_text(hx + 6, T + 22, anchor="nw", fill=FG, font=("Segoe UI", 9, "bold"),
                             text=f"{ht - x1:+.0f} s" if self.live else mmss(ht))


class InfoView(tk.Frame):
    """Left column: [panel slot] + generic info card. Subclasses add their own content below it."""
    FIELDS = ["Session", "Track grip", "Air temp", "Track temp", "BoP ballast", "Recording time"]

    def __init__(self, master):
        super().__init__(master, bg=BG)
        self.left = tk.Frame(self, bg=BG)
        self.left.pack(side="left", fill="y", padx=(0, 10))
        self.top = tk.Frame(self.left, bg=CARD)   # recording panel / file panel goes here
        self.top.pack(fill="x", padx=5, pady=5)
        info = tk.Frame(self.left, bg=CARD)
        info.pack(fill="x", padx=5, pady=5)
        info.columnconfigure((0, 1), weight=1)
        self.car = tk.Label(info, bg=CARD, fg=FG, anchor="w", font=("Segoe UI", 14, "bold"))
        self.car.grid(row=0, column=0, columnspan=2, sticky="w", padx=12, pady=(10, 0))
        self.track = tk.Label(info, bg=CARD, fg=DIM, anchor="w", font=("Segoe UI", 11))
        self.track.grid(row=1, column=0, columnspan=2, sticky="w", padx=12, pady=(0, 10))
        self.fields = {}
        for n, key in enumerate(self.FIELDS):
            box = tk.Frame(info, bg=CARD)
            box.grid(row=2 + n // 2, column=n % 2, sticky="w", padx=12, pady=(0, 8))
            tk.Label(box, text=key.upper(), bg=CARD, fg=DIM, font=("Segoe UI", 8, "bold")).pack(anchor="w")
            self.fields[key] = tk.Label(box, bg=CARD, fg=FG, font=("Segoe UI", 13, "bold"))
            self.fields[key].pack(anchor="w")

    def show_info(self, car, track, vals, fg):
        self.car.config(text=car, fg=fg)
        self.track.config(text=track)
        for key, label in self.fields.items():
            label.config(text=vals.get(key, "--"), fg=fg)

    def show_live_info(self, d, h, r):
        fg = FG if d["status"] == LIVE else DIM
        if not d["car"]:
            return self.show_info("Waiting for ACC", "", {}, DIM)
        air, road = d["air_road"]
        grip = GRIPS[d["grip"]] if 0 <= d["grip"] < len(GRIPS) else "--"
        self.show_info(pretty(d["car"]), pretty(d["track"]), {
            "Session": SESSIONS.get(d["session"], "--"), "Track grip": grip,
            "Air temp": f"{air:.0f} °C", "Track temp": f"{road:.0f} °C", "BoP ballast": f"{d['ballast']:.0f} kg",
            "Recording time": mmss(h.clock - r.t0) if r.file else "--"}, fg)

    def show_session_info(self, s, i=None):
        m, j = s.meta, i if i is not None else 0
        total = mmss(s.clock)
        self.show_info(pretty(m.get("car", "")) or "No session loaded", pretty(m.get("track", "")), {
            "Session": m.get("session") or "--",
            "Air temp": f"{s.air[j]:.0f} °C" if s.t else "--", "Track temp": f"{s.road[j]:.0f} °C" if s.t else "--",
            "BoP ballast": f"{float(m['ballast_kg']):.0f} kg" if m.get("ballast_kg") else "--",
            "Recording time": total if i is None or not s.t else f"{mmss(s.t[i])} / {total}  ·  lap {s.lap[i]}"},
            FG if s.t else DIM)


class RecPanel(tk.Frame):
    HINTS = {"manual": "Records until you press stop.",
             "laps": ("Starts now; counts every line crossing.", "Starts at the next line; full laps only."),
             "time": ("Starts now; only time on track counts.", "Starts at the next start/finish line.")}

    def __init__(self, master, app):
        super().__init__(master, bg=CARD)
        self.app, self.mode, self.values = app, "manual", {"laps": "3", "time": "10"}
        self.waits, self.wait_var = {"laps": True, "time": False}, tk.BooleanVar(self)
        head = tk.Frame(self, bg=CARD)
        head.pack(fill="x", padx=12, pady=(10, 6))
        tk.Label(head, text="RECORDING  (all tabs)", bg=CARD, fg=DIM, font=("Segoe UI", 8, "bold")).pack(side="left")
        link = tk.Label(head, text="open folder", bg=CARD, fg=DIM, cursor="hand2", font=("Segoe UI", 8))
        link.pack(side="right")
        link.bind("<Button-1>", lambda e: (os.makedirs(app.rec.folder, exist_ok=True), os.startfile(app.rec.folder)))
        seg = tk.Frame(self, bg=CARD)
        seg.pack(fill="x", padx=12)
        self.segs = {}
        for key, text in (("manual", "Manual"), ("laps", "Laps"), ("time", "Time")):
            lbl = tk.Label(seg, text=text, pady=5, cursor="hand2", font=("Segoe UI", 10, "bold"))
            lbl.pack(side="left", fill="x", expand=True, padx=(0, 3))
            lbl.bind("<Button-1>", lambda e, k=key: self.set_mode(k))
            self.segs[key] = lbl
        row = tk.Frame(self, bg=CARD)
        row.pack(fill="x", padx=12, pady=(8, 0))
        self.entry = tk.Entry(row, width=5, justify="center", relief="flat", font=("Segoe UI", 12, "bold"),
                              bg="#11151a", fg=FG, insertbackground=FG, disabledbackground=CARD,
                              disabledforeground=CARD)
        self.entry.pack(side="left", ipady=4)
        self.unit = tk.Label(row, bg=CARD, fg=DIM, font=("Segoe UI", 10))
        self.unit.pack(side="left", padx=6)
        self.btn = button(row, "", "#2ea36b", self.toggle, padx=14, pady=5)
        self.btn.pack(side="right")
        self.wait_chk = tk.Checkbutton(self, text="Start at the start/finish line", variable=self.wait_var,
                                       command=self.refresh_hint, bg=CARD, fg=FG, selectcolor="#11151a",
                                       activebackground=CARD, activeforeground=FG, bd=0, highlightthickness=0,
                                       cursor="hand2", font=("Segoe UI", 10))
        self.wait_chk.pack(anchor="w", padx=10, pady=(6, 0))
        self.hint = tk.Label(self, bg=CARD, fg=DIM, anchor="w", font=("Segoe UI", 9))
        self.hint.pack(fill="x", padx=12, pady=(6, 10))
        self.set_mode("manual")

    def set_mode(self, mode):
        if self.app.rec.active:
            return
        if self.mode != "manual":
            self.values[self.mode] = self.entry.get()
            self.waits[self.mode] = self.wait_var.get()
        self.mode = mode
        self.wait_var.set(self.waits.get(mode, False))
        for key, lbl in self.segs.items():
            lbl.config(bg=ACCENT if key == mode else "#2a303a", fg="white" if key == mode else DIM)
        self.entry.config(state="normal")
        self.entry.delete(0, "end")
        self.entry.insert(0, self.values.get(mode, ""))
        self.unit.config(text={"manual": "", "laps": "laps", "time": "min"}[mode])
        self.refresh_hint()

    def hint_text(self):
        hints = self.HINTS[self.mode]
        return hints if self.mode == "manual" else hints[self.wait_var.get()]

    def refresh_hint(self):
        self.hint.config(text=self.hint_text(), fg=DIM)

    def toggle(self):
        if self.app.rec.active:
            return self.app.rec.stop()
        try:
            value = float(self.entry.get().replace(",", ".")) if self.mode != "manual" else 0
            if self.mode == "laps" and not 1 <= value <= 200 or self.mode == "time" and not 0.5 <= value <= 600:
                raise ValueError
        except ValueError:
            return self.hint.config(text="Enter a valid " + ("lap count (1-200)" if self.mode == "laps"
                                                            else "time in minutes (0.5-600)"), fg="#ff5c6c")
        error = self.app.begin(self.mode, int(value) if self.mode == "laps" else value,
                               self.mode != "manual" and self.wait_var.get())
        self.hint.config(text=error or self.hint_text(), fg="#ff5c6c" if error else DIM)

    def sync(self):   # keep the start/stop button in step with the recorder
        r = self.app.rec
        color = "#d9485a" if r.active else "#2ea36b"
        self.btn.config(text="■  Stop recording" if r.file else "Cancel" if r.armed else "●  Start recording",
                        bg=color, activebackground=color)
        locked = "disabled" if r.active or self.mode == "manual" else "normal"
        self.entry.config(state=locked)
        self.wait_chk.config(state=locked)


class FilePanel(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=CARD)
        tk.Label(self, text="SESSION FILE  (shared by all tabs)", bg=CARD, fg=DIM,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=12, pady=(10, 4))
        row = tk.Frame(self, bg=CARD)
        row.pack(fill="x", padx=12)
        self.name = tk.Label(row, text="No file loaded", bg=CARD, fg=FG, anchor="w", font=("Segoe UI", 10))
        self.name.pack(side="left", fill="x", expand=True)
        button(row, "Open...", ACCENT, lambda: self.open(app), padx=14, pady=5).pack(side="right")
        tk.Label(self, bg=CARD, fg=DIM, anchor="w", font=("Segoe UI", 9), text=
                 "Or drop a recording (.csv) anywhere on this tab." if TkinterDnD
                 else "pip install tkinterdnd2 to enable drag and drop.").pack(fill="x", padx=12, pady=(6, 10))

    def open(self, app):
        path = filedialog.askopenfilename(initialdir=app.rec.folder, filetypes=[("Recordings", "*.csv")])
        if path:
            app.load_session(path)


class TyreView(InfoView):
    """Info card + 4 tyre boxes on the left, the plot on the right."""
    def __init__(self, master, hist, live, on_move=None):
        super().__init__(master)
        cards = tk.Frame(self.left, bg=BG)
        cards.pack()
        self.psi, self.tmp, self.pst, self.tst = [], [], [], []
        for i, name in enumerate(WHEELS):
            c = tk.Frame(cards, bg=CARD, width=180, height=186)
            c.grid(row=i // 2, column=i % 2, padx=5, pady=5)
            c.pack_propagate(False)
            tk.Label(c, text=name, bg=CARD, fg=WHEEL_COLORS[i],
                     font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=12, pady=(10, 0))
            self.psi.append(tk.Label(c, text="--", bg=CARD, fg=FG, font=("Segoe UI", 24, "bold")))
            self.psi[-1].pack(anchor="w", padx=12)
            self.pst.append(tk.Label(c, bg=CARD, fg=DIM, font=("Segoe UI", 9)))
            self.pst[-1].pack(anchor="w", padx=12)
            self.tmp.append(tk.Label(c, text="--", bg=CARD, fg=DIM, font=("Segoe UI", 16)))
            self.tmp[-1].pack(anchor="w", padx=12, pady=(8, 0))
            self.tst.append(tk.Label(c, bg=CARD, fg=DIM, font=("Segoe UI", 9)))
            self.tst[-1].pack(anchor="w", padx=12)
        self.note = tk.Label(self.left, bg=BG, fg=DIM, font=("Segoe UI", 9))
        self.note.pack(pady=(0, 4))
        self.plot = Plot(self, hist, live, on_move)
        self.plot.pack(side="left", fill="both", expand=True)

    def show_tyres(self, psi, core, stats=None):   # stats: [(min, max, avg)] x 8 (4 pressures, 4 temps)
        for i in range(4):
            ok = psi is not None and psi[i] > 1
            t = core[i] if ok else 0
            color = "#4aa3ff" if t < 70 else "#3ddc97" if t <= 100 else "#ff5c6c"
            self.psi[i].config(text=f"{psi[i]:.1f} psi" if ok else "--")
            self.tmp[i].config(text=f"{t:.0f} °C core" if ok else "--", fg=color if ok else DIM)
            p, c = (stats[i], stats[4 + i]) if stats else (None, None)
            self.pst[i].config(text=f"min {p[0]:.1f}   max {p[1]:.1f}   avg {p[2]:.1f}" if p else "")
            self.tst[i].config(text=f"min {c[0]:.0f}   max {c[1]:.0f}   avg {c[2]:.0f}" if c else "")


class LiveView(TyreView):
    def __init__(self, master, app):
        super().__init__(master, app.hist, True)
        self.app = app
        self.panel = RecPanel(self.top, app)
        self.panel.pack(fill="x")

    def update_view(self, d):
        h, r = self.app.hist, self.app.rec
        self.plot.draw()
        i = self.plot.hover   # cursor on the plot: show that moment in the tyre boxes
        psi, core = (d["psi"], d["core"]) if i is None else (
            [h.s[k][i] for k in range(4)], [h.s[k][i] for k in range(4, 8)])
        stats = r.summary() if r.file else series_stats(h.s)
        self.show_tyres(psi, core, stats)
        self.note.config(text="min / max / avg: current recording" if r.file else
                         f"min / max / avg: last {WINDOW_S // 60} min")
        self.show_live_info(d, h, r)
        self.panel.sync()


class SessionView(TyreView):
    def __init__(self, master, app):
        self.app, self.session = app, Session()
        super().__init__(master, self.session, False, self.refresh)
        self.panel = FilePanel(self.top, app)
        self.panel.pack(fill="x")
        app.session_views.append(self)
        if TkinterDnD:
            enable_drop(self, app.load_session)

    def set_session(self, session):
        self.session = self.plot.h = session
        self.panel.name.config(text=session.name)
        self.refresh()

    def refresh(self):
        s, i = self.session, self.plot.hover
        self.plot.draw()
        i = self.plot.hover
        self.show_tyres(None if i is None else [s.s[k][i] for k in range(4)],
                        None if i is None else [s.s[k][i] for k in range(4, 8)])
        self.show_session_info(s, i)


class FuelView(InfoView):
    """Info card + fuel readings + a planner on the left, the per-lap table on the right."""
    def __init__(self, master):
        super().__init__(master)
        cards = tk.Frame(self.left, bg=BG)
        cards.pack()
        self.vals, self.subs, self.args, self.lines = {}, {}, None, None
        for i, key in enumerate(["FUEL", "LAST LAP", "AVERAGE / LAP", "LAPS LEFT"]):
            c = tk.Frame(cards, bg=CARD, width=180, height=104)
            c.grid(row=i // 2, column=i % 2, padx=5, pady=5)
            c.pack_propagate(False)
            tk.Label(c, text=key, bg=CARD, fg=DIM, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=12, pady=(10, 0))
            self.vals[key] = tk.Label(c, text="--", bg=CARD, fg=FG, font=("Segoe UI", 22, "bold"))
            self.vals[key].pack(anchor="w", padx=12)
            self.subs[key] = tk.Label(c, bg=CARD, fg=DIM, font=("Segoe UI", 9))
            self.subs[key].pack(anchor="w", padx=12)
        plan = tk.Frame(self.left, bg=CARD)
        plan.pack(fill="x", padx=5, pady=5)
        tk.Label(plan, text="PLAN", bg=CARD, fg=DIM, font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=12, pady=(10, 4))
        row = tk.Frame(plan, bg=CARD)
        row.pack(fill="x", padx=12, pady=(0, 10))
        self.laps_in = tk.Entry(row, width=5, justify="center", relief="flat", font=("Segoe UI", 12, "bold"),
                                bg="#11151a", fg=FG, insertbackground=FG)
        self.laps_in.insert(0, "30")
        self.laps_in.pack(side="left", ipady=4)
        self.laps_in.bind("<KeyRelease>", lambda e: self.args and self.render(*self.args))
        tk.Label(row, text="laps  →", bg=CARD, fg=DIM, font=("Segoe UI", 10)).pack(side="left", padx=6)
        self.need = tk.Label(row, text="--", bg=CARD, fg=FG, font=("Segoe UI", 12, "bold"))
        self.need.pack(side="left")
        right = tk.Frame(self, bg=CARD)
        right.pack(side="left", fill="both", expand=True)
        tk.Label(right, text="  LAP     TIME         USED        LEFT", bg=CARD, fg=DIM, anchor="w",
                 font=("Consolas", 11, "bold")).pack(fill="x", padx=12, pady=(12, 4))
        self.table = tk.Listbox(right, bg=CARD, fg=FG, bd=0, highlightthickness=0, activestyle="none",
                                selectbackground=CARD, font=("Consolas", 12))
        self.table.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def render(self, fuel, cap, rows, ms_by_lap, fg):   # rows: [lap, used or None, left]
        self.args = (fuel, cap, rows, ms_by_lap, fg)
        used = [r[1] for r in rows if r[1]]
        avg = sum(used) / len(used) if used else None
        last = used[-1] if used else None
        have = fuel is not None and fuel > 0
        card = lambda k, text, sub="": (self.vals[k].config(text=text, fg=fg), self.subs[k].config(text=sub))
        card("FUEL", f"{fuel:.1f} L" if have else "--", f"{fuel / cap * 100:.0f}% of tank" if have and 20 < cap < 200 else "")
        card("LAST LAP", f"{last:.2f} L" if last else "--")
        card("AVERAGE / LAP", f"{avg:.2f} L" if avg else "--", f"over {len(used)} laps" if used else "")
        card("LAPS LEFT", f"{fuel / avg:.1f}" if avg and have else "--")
        try:
            n = float(self.laps_in.get().replace(",", "."))
            need = f"{n * avg:.1f} L" if avg else "--"
            if avg and 20 < cap < 200 and have:
                need += f"   ·   {max(0, math.ceil((n * avg - fuel) / cap))} stop(s)"
        except ValueError:
            need = "--"
        self.need.config(text=need)
        lines = [f"  {lap:>3}   {lap_time(ms_by_lap.get(lap, 0)) or '--':>9}   "
                 + (f"{u:>6.2f} L   {left:>6.1f} L" if u else f"{'pit / n.a.':>10}   {left:>6.1f} L")
                 for lap, u, left in rows]
        if lines != self.lines:
            self.lines = lines
            self.table.delete(0, "end")
            self.table.insert("end", *lines)
            self.table.yview_moveto(1)


class FuelLive(FuelView):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.panel = RecPanel(self.top, app)
        self.panel.pack(fill="x")

    def update_view(self, d):
        h, r = self.app.hist, self.app.rec
        self.show_live_info(d, h, r)
        self.render(d["fuel"], d["capacity"], h.fuel_laps, {lap: ms for _, lap, ms in h.laps},
                    FG if d["status"] == LIVE else DIM)
        self.panel.sync()


class FuelSession(FuelView):
    def __init__(self, master, app):
        super().__init__(master)
        self.panel = FilePanel(self.top, app)
        self.panel.pack(fill="x")
        app.session_views.append(self)
        if TkinterDnD:
            enable_drop(self, app.load_session)

    def set_session(self, s):
        self.panel.name.config(text=s.name)
        self.show_session_info(s)
        cap = float(s.meta.get("tank_l") or 0)
        self.render(s.fuel[-1] if s.fuel else None, cap, s.fuel_laps, {lap: ms for _, lap, ms in s.laps},
                    FG if s.t else DIM)


class TabbedPage(tk.Frame):
    """Live + Sessions tabs."""
    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x", pady=(0, 8))
        self.views = {"Live": self.LIVE(self, app), "Sessions": self.SESSIONS(self, app)}
        self.tabs = {}
        for name in self.views:
            tab = tk.Label(bar, text=name, padx=16, pady=6, cursor="hand2", font=("Segoe UI", 11, "bold"))
            tab.pack(side="left", padx=(0, 4))
            tab.bind("<Button-1>", lambda e, n=name: self.select(n))
            self.tabs[name] = tab
        self.select("Live")

    def select(self, name):
        self.current = name
        for n, view in self.views.items():
            view.pack(fill="both", expand=True) if n == name else view.pack_forget()
            self.tabs[n].config(fg=ACCENT if n == name else DIM, bg="#1f2530" if n == name else BG)

    def update_view(self, d):
        if self.current == "Live":   # Sessions tabs only redraw on load / hover
            self.views["Live"].update_view(d)


class TyresPage(TabbedPage):
    title, LIVE, SESSIONS = "Tyres", LiveView, SessionView


class FuelPage(TabbedPage):
    title, LIVE, SESSIONS = "Fuel", FuelLive, FuelSession


class Reader:
    """Little-endian reader for the ACC broadcasting UDP protocol."""
    def __init__(self, data):
        self.b, self.p = data, 0

    def u(self, fmt):
        v = struct.unpack_from("<" + fmt, self.b, self.p)
        self.p += struct.calcsize("<" + fmt)
        return v if len(v) > 1 else v[0]

    def s(self):
        n = self.u("H")
        text = self.b[self.p:self.p + n].decode("utf-8", "replace")
        self.p += n
        return text


NO_TIME = 2 ** 31 - 1


def read_lap(r):
    ms, _car, _drv, n = r.u("iHHB")
    splits = [r.u("i") for _ in range(n)]
    inv, ok, out, inl = r.u("BBBB")
    splits = ([None if v == NO_TIME else v for v in splits] + [None] * 3)[:3]
    return dict(ms=None if ms == NO_TIME else ms, splits=splits, invalid=bool(inv), ok=bool(ok),
                out=bool(out), inl=bool(inl))


CARS = {0: "Porsche 991 GT3 R", 1: "Mercedes-AMG GT3", 2: "Ferrari 488 GT3", 3: "Audi R8 LMS",
        4: "Lamborghini Huracan GT3", 5: "McLaren 650S GT3", 6: "Nissan GT-R GT3 2018", 7: "BMW M6 GT3",
        8: "Bentley Continental GT3", 9: "Porsche 991 II GT3 Cup", 10: "Nissan GT-R GT3 2015",
        11: "Bentley Continental GT3 15", 12: "Aston Martin V12 GT3", 13: "Lamborghini Gallardo R-EX",
        14: "Jaguar G3", 15: "Lexus RC F GT3", 16: "Lamborghini Huracan GT3 Evo", 17: "Honda NSX GT3",
        18: "Lamborghini Super Trofeo", 19: "Audi R8 LMS Evo", 20: "Aston Martin V8 GT3", 21: "Honda NSX GT3 Evo",
        22: "McLaren 720S GT3", 23: "Porsche 911 II GT3 R", 24: "Ferrari 488 GT3 Evo", 25: "Mercedes-AMG GT3 2020",
        26: "Ferrari 488 Challenge Evo", 27: "BMW M2 CS Racing", 28: "Porsche 992 GT3 Cup",
        29: "Lamborghini ST Evo2", 30: "BMW M4 GT3", 31: "Audi R8 LMS Evo II", 32: "Ferrari 296 GT3",
        33: "Lamborghini Huracan GT3 Evo2", 34: "Porsche 992 GT3 R", 35: "McLaren 720S GT3 Evo",
        36: "Ford Mustang GT3", 50: "Alpine A110 GT4", 51: "Aston Martin Vantage GT4", 52: "Audi R8 LMS GT4",
        53: "BMW M4 GT4", 55: "Chevrolet Camaro GT4", 56: "Ginetta G55 GT4", 57: "KTM X-Bow GT4",
        58: "Maserati MC GT4", 59: "McLaren 570S GT4", 60: "Mercedes-AMG GT4", 61: "Porsche 718 Cayman GT4",
        80: "Audi R8 LMS GT2", 82: "KTM X-Bow GT2", 83: "Maserati MC20 GT2", 84: "Mercedes-AMG GT2",
        85: "Porsche 911 GT2 RS CS Evo", 86: "Porsche 935"}


def car_category(model):
    return "GT4" if 50 <= model <= 61 else "GT2" if 80 <= model <= 86 else \
        "Cup" if model in (9, 18, 26, 27, 28, 29) else "GT3"


class Broadcast:
    """ACC broadcasting UDP client: entry list + the laps (with sectors) of every car."""
    def __init__(self):
        self.path, self.listening, self.refused = self.config_path(), None, ""
        self.load_config()
        port = self.port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setblocking(False)
        self.sock.bind(("", 0))
        self.conn, self.last_rx, self.last_try = None, 0.0, 0.0
        self.status = (f"waiting for ACC (port {port})" if port else
                       "broadcasting is not set up (broadcasting.json)")
        self.entries, self.cars, self.laps = {}, {}, []
        atexit.register(self.close)   # unregister even if the window is closed in an unusual way
        self.session_key = self.session_type = self.player = None
        self.air = self.road = self.version = 0
        self.grip = "--"

    def load_config(self):   # read again before every connection attempt, so edits apply without a restart
        cfg = {}
        try:
            raw = open(self.path, "rb").read()
            cfg = json.loads(raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"))
            self.found = True
        except Exception:
            self.found = False
        self.port = int(cfg.get("updListenerPort", cfg.get("udpListenerPort", 0)) or 0)   # ACC spells it "upd"
        self.addr = ("127.0.0.1", self.port or 9000)
        self.pw, self.cpw = cfg.get("connectionPassword", "asd"), cfg.get("commandPassword", "")

    def diagnose(self):   # one plain sentence about what is wrong right now
        if self.conn is not None:
            return "Connected, waiting for the session data..."
        if not self.found:
            return "broadcasting.json not found: open 'Broadcasting' and use step 1."
        if self.port <= 0:
            return "broadcasting.json has no port set: open 'Broadcasting' and use step 1."
        if self.refused:
            return f"ACC refused the connection ({self.refused}): check the password in broadcasting.json."
        if self.listening is False:
            return (f"Nothing answers on port {self.port}: ACC is closed, in the menus, or started before "
                    "the file was written. Join a session; if it persists restart ACC.")
        return (f"ACC is not answering on port {self.port}. Make sure you are in a session; if you left and "
                "rejoined or restarted this app, a restart of ACC clears stale connections.")

    @staticmethod
    def config_path():
        docs = os.path.join(os.path.expanduser("~"), "Documents")
        try:   # the real Documents folder (handles OneDrive / renamed folders)
            buf = ctypes.create_unicode_buffer(260)
            ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf)
            docs = buf.value or docs
        except Exception:
            pass
        return os.path.join(docs, "Assetto Corsa Competizione", "Config", "broadcasting.json")

    def setup(self):   # write ACC's broadcasting config (UTF-16 with BOM, like ACC's own files)
        text = '{\r\n"updListenerPort": 9000,\r\n"connectionPassword": "asd",\r\n"commandPassword": ""\r\n}'
        if not messagebox.askyesno("Broadcasting setup", "Write ACC's broadcasting settings (port 9000, password "
                                   f"'asd') to:\n\n{self.path}\n\nAn existing file is saved as .bak first."):
            return
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            if os.path.exists(self.path):
                shutil.copyfile(self.path, self.path + ".bak")
            with open(self.path, "wb") as f:
                f.write(b"\xff\xfe" + text.encode("utf-16-le"))
        except OSError as e:
            return messagebox.showerror("Broadcasting setup", f"Could not write the file:\n{e}")
        self.addr, self.pw, self.cpw, self.status = ("127.0.0.1", 9000), "asd", "", "restart ACC to apply"
        self.found, self.port, self.listening, self.refused = True, 9000, None, ""
        messagebox.showinfo("Broadcasting setup", "Done. Now restart ACC (it only reads this file at startup).")

    def send(self, payload):
        try:
            self.sock.sendto(payload, self.addr)
        except OSError:
            pass

    def register(self):
        s = lambda t: struct.pack("<H", len(t.encode())) + t.encode()
        self.send(struct.pack("<BB", 1, 4) + s(APP_NAME) + s(self.pw) + struct.pack("<i", 250) + s(self.cpw))

    def poll(self):
        now = time.monotonic()
        while True:
            try:
                data, _ = self.sock.recvfrom(65535)
            except ConnectionResetError:   # Windows: nothing is listening on that UDP port
                self.listening = False
                break
            except OSError:   # nothing waiting
                break
            self.last_rx, self.listening = now, True
            try:
                self.handle(Reader(data), now)
            except Exception:
                pass
        if now - self.last_rx > 5 and now - self.last_try > 4:   # (re)connect, gently
            if self.conn is not None:   # hand the old registration back, so ACC does not pile them up
                self.send(struct.pack("<Bi", 9, self.conn))
            self.conn, self.last_try = None, now
            self.load_config()
            if self.status == "connected":
                self.status = "connection lost, retrying"
            self.register()

    def close(self):
        if self.conn is not None:
            self.send(struct.pack("<Bi", 9, self.conn))

    def handle(self, r, now):
        kind = r.u("B")
        if kind == 1:   # registration result
            conn, ok, _ro = r.u("iBB")
            if ok:
                self.conn, self.status, self.refused = conn, "connected", ""
                self.send(struct.pack("<Bi", 10, conn))
            else:
                self.conn, self.refused = None, r.s() or "wrong password"
        elif kind == 2:
            self.realtime(r)
        elif kind == 3:
            self.car_update(r, now)
        elif kind == 6:   # entry list car
            cid, model, team, num = r.u("H"), r.u("B"), r.s(), r.u("i")
            r.u("BBH")
            drivers = []
            for _ in range(r.u("B")):
                first, last, short = r.s(), r.s(), r.s()
                r.u("BH")
                drivers.append((first, last, short))
            self.entries[cid] = dict(model=model, team=team, num=num, drivers=drivers)
            self.version += 1

    def realtime(self, r):
        event, session, stype, _phase = r.u("HHBB")
        self.player = r.u("ffI")[2]   # focused car = yours in a normal session
        r.s(), r.s(), r.s()
        if r.u("B"):
            r.u("ff")
        r.u("f")
        self.air, self.road = r.u("bb")
        key = (event, session)
        r.u("BBB")   # clouds / rain / wetness (unused)
        if key != self.session_key:   # new session: start a fresh lap list
            self.session_key, self.cars, self.laps = key, {}, []
            self.version += 1
            if self.conn is not None:
                self.send(struct.pack("<Bi", 10, self.conn))
        if stype != self.session_type:
            self.session_type = stype
            self.version += 1

    def car_update(self, r, now):
        cid, did = r.u("H"), r.u("H")
        r.u("Bb")
        r.u("fff")
        r.u("B")
        r.u("HHHH")
        r.u("f")
        laps = r.u("H")
        r.u("i")
        best = read_lap(r)
        last = read_lap(r)
        c = self.cars.get(cid)
        if c is None:   # first sight of this car in the session: catch up from ACC's own records
            c = self.cars[cid] = dict(laps=laps, pending=None, last_ms=last["ms"], driver=did)
            self.seed(cid, did, laps, best, last)
        c["driver"] = did
        if laps > c["laps"]:
            c["pending"] = (laps, now)
        c["laps"] = laps
        if c["pending"]:
            n, t0 = c["pending"]
            if last["ms"] is not None and (last["ms"] != c["last_ms"] or now - t0 > 1.5):   # lap time has arrived
                c["pending"], c["last_ms"] = None, last["ms"]
                self.laps.append(dict(car=cid, driver=did, n=n, ms=last["ms"], splits=last["splits"],
                                      invalid=last["invalid"], ok=last["ok"], out=last["out"], inl=last["inl"],
                                      air=self.air, road=self.road, grip=self.grip))
                self.version += 1
            elif now - t0 > 4:
                c["pending"] = None

    def seed(self, cid, did, laps, best, last):
        """Laps driven before we connected: ACC only shares each car's best and last lap (with sectors)."""
        def add(lap, n):
            self.laps.append(dict(car=cid, driver=did, n=n, ms=lap["ms"], splits=lap["splits"],
                                  invalid=lap["invalid"], ok=lap["ok"], out=lap["out"], inl=lap["inl"],
                                  air="", road="", grip=""))   # conditions of that lap are unknown
        same = bool(best["ms"]) and last["ms"] == best["ms"]
        if best["ms"]:
            add(best, laps if same else "")   # the best lap's number is not shared
        if last["ms"] and not same:
            add(last, laps)
        self.version += 1

    def name(self, cid, did=None):
        e = self.entries.get(cid)
        if not e or not e["drivers"]:
            return f"Car {cid}"
        did = self.cars.get(cid, {}).get("driver", 0) if did is None else did
        d = e["drivers"][min(did, len(e["drivers"]) - 1)]
        return d[1] or d[0] or f"Car {cid}"


def sec(ms):
    return "--" if ms is None else f"{ms / 1000:.3f}"


class BroadcastGuide(tk.Toplevel):
    """Step-by-step setup window with a live checklist of what works and what doesn't."""
    STEPS = [("Write the settings file", "Creates ACC's broadcasting.json (port 9000, password asd).", "Write file"),
             ("Restart ACC", "ACC only reads the file when it starts.", None),
             ("Start or join a session", "Practice or qualifying, on track or in the pits (not in the menus).", None),
             ("Check the status below", "Every line turns green once ACC answers.", None)]
    CHECKS = ("Settings file", "Broadcasting enabled", "ACC listening", "Connected")

    def __init__(self, master, bc):
        super().__init__(master)
        self.bc = bc
        self.title("Broadcasting setup")
        self.configure(bg=CARD)
        self.resizable(False, False)
        self.transient(master.winfo_toplevel())
        tk.Label(self, text="Broadcasting setup", bg=CARD, fg=FG, font=("Segoe UI", 16, "bold")).pack(anchor="w", padx=24, pady=(20, 2))
        tk.Label(self, text="Needed to see the other drivers' laps. Follow the steps in order.", bg=CARD,
                 fg=DIM, font=("Segoe UI", 10)).pack(anchor="w", padx=24, pady=(0, 12))
        for n, (title, desc, action) in enumerate(self.STEPS, 1):
            row = tk.Frame(self, bg=CARD)
            row.pack(fill="x", padx=24, pady=4)
            tk.Label(row, text=str(n), width=2, bg=ACCENT, fg="white", font=("Segoe UI", 10, "bold")).pack(side="left", anchor="n", padx=(0, 12))
            col = tk.Frame(row, bg=CARD)
            col.pack(side="left", fill="x", expand=True)
            tk.Label(col, text=title, bg=CARD, fg=FG, anchor="w", font=("Segoe UI", 11, "bold")).pack(fill="x")
            tk.Label(col, text=desc, bg=CARD, fg=DIM, anchor="w", justify="left", wraplength=330,
                     font=("Segoe UI", 9)).pack(fill="x")
            if action:
                button(row, action, ACCENT, self.write, padx=10, pady=3).pack(side="right", anchor="n", padx=(10, 0))
        tk.Label(self, text="STATUS", bg=CARD, fg=DIM, font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=24, pady=(16, 4))
        box = tk.Frame(self, bg="#11151a")
        box.pack(fill="x", padx=24)
        self.rows = []
        for title in self.CHECKS:
            row = tk.Frame(box, bg="#11151a")
            row.pack(fill="x", padx=12, pady=5)
            dot = tk.Label(row, text="●", bg="#11151a", fg=DIM, font=("Segoe UI", 12))
            dot.pack(side="left", anchor="n", padx=(0, 10))
            col = tk.Frame(row, bg="#11151a")
            col.pack(side="left", fill="x", expand=True)
            tk.Label(col, text=title, bg="#11151a", fg=FG, anchor="w", font=("Segoe UI", 10, "bold")).pack(fill="x")
            detail = tk.Label(col, bg="#11151a", fg=DIM, anchor="w", justify="left", wraplength=390, font=("Segoe UI", 9))
            detail.pack(fill="x")
            self.rows.append((dot, detail))
        foot = tk.Frame(self, bg=CARD)
        foot.pack(fill="x", padx=24, pady=(14, 20))
        button(foot, "Close", "#2a303a", self.destroy, padx=16, pady=4).pack(side="right")
        button(foot, "Open config folder", "#2a303a", self.open_folder, padx=12, pady=4).pack(side="right", padx=8)
        self.update_idletasks()
        top = master.winfo_toplevel()
        self.geometry(f"+{top.winfo_x() + (top.winfo_width() - self.winfo_width()) // 2}"
                      f"+{top.winfo_y() + (top.winfo_height() - self.winfo_height()) // 3}")
        self.refresh()

    def write(self):
        self.bc.setup()
        self.refresh()

    def open_folder(self):
        folder = os.path.dirname(self.bc.path)
        os.makedirs(folder, exist_ok=True)
        os.startfile(folder)

    def refresh(self):
        if not self.winfo_exists():
            return
        bc, port = self.bc, self.bc.addr[1]
        checks = [
            (bc.found, f"Found: {bc.path}" if bc.found else f"Not found: {bc.path}. Use step 1."),
            (bc.port > 0, f"Port {bc.port} is set." if bc.port > 0 else "No port set in the file. Use step 1."),
            (bc.listening, {True: f"ACC answers on port {port}.", None: "Checking..."}.get(bc.listening,
             f"Nothing answers on port {port}. ACC is closed, or it started before the file was written: restart ACC.")),
            (bc.conn is not None, "Connected: lap data is coming in." if bc.conn is not None else
             f"ACC refused the connection ({bc.refused}). The password in the file must be 'asd': use step 1."
             if bc.refused else "Not connected yet.")]
        for (dot, detail), (state, text) in zip(self.rows, checks):
            dot.config(fg="#3ddc97" if state else "#ff5c6c" if state is False else DIM)
            detail.config(text=text)
        self.after(500, self.refresh)


class DashboardPage(tk.Frame):
    title = "Dashboard"
    KINDS = {0: "practice", 11: "practice", 12: "practice", 4: "quali", 9: "quali", 13: "quali", 10: "race"}
    LABELS = {"practice": "PRACTICE", "quali": "QUALIFYING", "race": "RACE"}
    ALL = "All drivers"
    VIEWS = ("All laps", "Valid only", "Standings")
    COLS = [("LAP", 4), ("#", 5), ("DRIVER", 16), ("CAR", 22), ("LAP TIME", 10), ("S1", 9), ("S2", 9), ("S3", 9),
            ("GAP", 9), ("S1", 9), ("S2", 9), ("S3", 9), ("AIR", 4), ("TRK", 4), ("GRIP", 8)]
    DIVS = {3, 7, 11}   # a vertical rule follows these columns: [who] | [times] | [gaps] | [conditions]
    GROUPS = [(0, 3, ""), (4, 7, "TIMES"), (8, 11, "GAP TO FASTEST"), (12, 14, "CONDITIONS")]
    FONT = ("Consolas", 11)

    @classmethod
    def header_segs(cls):   # [(text, tag)] for the group row and the column-name row
        groups, names = [], []
        for a, b, label in cls.GROUPS:
            span = sum(cls.COLS[i][1] + 1 for i in range(a, b + 1))
            groups.append((f"{label:<{span}}", "grp"))
            if b in cls.DIVS:
                groups.append(("│ ", "div"))
        for i, (name, w) in enumerate(cls.COLS):
            names.append((f"{name:<{w}} ", "col"))
            if i in cls.DIVS:
                names.append(("│ ", "div"))
        return groups, names

    @staticmethod
    def pad(text, width):   # every cell is cut or padded to its column width, so rows can never drift
        return f"{str(text)[:width]:<{width}} "

    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.bc, self.kind, self.sig, self.sel, self.ids, self.guide = app.bc, None, None, None, [], None
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", pady=(0, 8))
        self.heading = tk.Label(top, text="Waiting for a session...", bg=BG, fg=FG, font=("Segoe UI", 14, "bold"))
        self.heading.pack(side="left")
        self.pane_btn = button(top, "Drivers ▸", "#2a303a", self.toggle_pane, padx=10, pady=4)
        self.pane_btn.pack(side="left", padx=16)
        self.guide_btn = button(top, "Broadcasting", ACCENT, self.open_guide, padx=12, pady=4)
        self.guide_btn.pack(side="right")
        self.guide_shown = True
        self.dot = tk.Label(top, text="●", bg=BG, fg="#ff5c6c", font=("Segoe UI", 12))   # connection state
        self.dot.pack(side="right", padx=(0, 6))
        self.view = tk.StringVar(value=self.VIEWS[0])
        self.view_menu = tk.OptionMenu(top, self.view, *self.VIEWS, command=lambda v: self.refresh())
        self.view_menu.config(bg="#2a303a", fg=FG, activebackground=ACCENT, activeforeground="white", bd=0,
                              highlightthickness=0, font=("Segoe UI", 10, "bold"), width=11, anchor="w")
        self.view_menu["menu"].config(bg=CARD, fg=FG, bd=0)
        self.view_menu.pack(side="right", padx=(0, 10))
        self.driver = tk.StringVar(value=self.ALL)
        self.menu = tk.OptionMenu(top, self.driver, self.ALL)
        self.menu.config(bg="#2a303a", fg=FG, activebackground=ACCENT, activeforeground="white", bd=0,
                         highlightthickness=0, font=("Segoe UI", 10, "bold"), width=28, anchor="w")
        self.menu["menu"].config(bg=CARD, fg=FG, bd=0)
        self.menu.pack(side="right")
        self.pane = left = tk.Frame(self, bg=CARD, width=330)
        left.pack(side="left", fill="y", padx=(0, 10))
        left.pack_propagate(False)
        tk.Label(left, text="DRIVERS", bg=CARD, fg=DIM, font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=12, pady=(10, 4))
        self.drivers = tk.Listbox(left, bg=CARD, fg=FG, bd=0, highlightthickness=0, activestyle="none",
                                  selectbackground="#2a3b55", selectforeground=FG, exportselection=False,
                                  font=("Consolas", 10))
        self.drivers.pack(fill="both", expand=True, padx=8, pady=(0, 10))
        self.drivers.bind("<<ListboxSelect>>", self.pick)
        self.card = card = tk.Frame(self, bg=CARD)
        card.pack(side="left", fill="both", expand=True)
        self.pane_open = False
        self.pane.pack_forget()   # collapsed: the table gets the full width
        self.head = tk.Text(card, bg=CARD, fg=DIM, bd=0, highlightthickness=0, height=2, wrap="none",
                            font=(self.FONT[0], self.FONT[1], "bold"), cursor="arrow", spacing1=1, spacing3=2)
        self.head.pack(fill="x", padx=12, pady=(10, 4))
        self.head.tag_configure("grp", foreground=ACCENT)
        self.head.tag_configure("col", foreground="#aeb6c2")
        self.head.tag_configure("div", foreground="#3a4250")
        groups, names = self.header_segs()
        for line in (groups, names):
            for text, tag in line:
                self.head.insert("end", text, tag)
            self.head.insert("end", "\n" if line is groups else "")
        self.head.config(state="disabled")
        self.text = tk.Text(card, bg=CARD, fg=FG, bd=0, highlightthickness=0, font=self.FONT,
                            state="disabled", wrap="none", cursor="arrow",
                            spacing1=3, spacing3=3, xscrollcommand=self.scrolled)
        self.text.pack(fill="both", expand=True, padx=12, pady=(0, 2))
        self.hbar = tk.Scrollbar(card, orient="horizontal", command=self.xview)   # only matters on narrow windows
        self.hbar_shown = False   # starts hidden (not packed)
        bold = (self.FONT[0], self.FONT[1], "bold")
        self.text.tag_configure("inv", foreground="#ff5c6c")
        self.text.tag_configure("best", foreground="#c77dff", font=bold)
        self.text.tag_configure("fast", foreground=LAP, font=bold)
        self.text.tag_configure("zebra", background="#232a34")   # alternate rows
        self.text.tag_configure("div", foreground="#3a4250")
        self.text.tag_configure("gpos", foreground="#ff5c6c")
        self.text.tag_configure("gneg", foreground="#3ddc97")
        self.text.tag_configure("dim", foreground=DIM)

    def xview(self, *args):   # header and rows scroll sideways together
        self.text.xview(*args)
        self.head.xview(*args)

    def scrolled(self, first, last):
        self.hbar.set(first, last)
        self.head.xview_moveto(first)
        needed = float(first) > 0 or float(last) < 1   # scrollbar only when the table is wider than the window
        if needed != self.hbar_shown:
            self.hbar_shown = needed
            self.hbar.pack(fill="x", padx=12, pady=(0, 8)) if needed else self.hbar.pack_forget()

    def toggle_pane(self):
        self.pane_open = not self.pane_open
        if self.pane_open:
            self.pane.pack(side="left", fill="y", padx=(0, 10), before=self.card)
        else:
            self.pane.pack_forget()
        self.pane_btn.config(text="◂ Drivers" if self.pane_open else "Drivers ▸")

    def open_guide(self):
        if self.guide is not None and self.guide.winfo_exists():
            return self.guide.lift()
        self.guide = BroadcastGuide(self, self.bc)

    def label(self, cid):
        e = self.bc.entries[cid]
        return f"#{e['num']}  {self.bc.name(cid)}  -  {CARS.get(e['model'], 'Car #' + str(e['model']))}"

    def choose(self, cid):   # from the dropdown or the driver list
        self.sel = cid
        self.refresh()

    def pick(self, _=None):
        i = self.drivers.curselection()
        if i:
            self.choose(self.ids[i[0]])

    def refresh(self):
        self.sig = None
        self.update_view(None)

    def update_view(self, d):
        bc = self.bc
        ok = bc.conn is not None
        self.dot.config(fg="#3ddc97" if ok else "#ff5c6c")
        if ok == self.guide_shown:   # button only while setup is needed
            self.guide_shown = not ok
            self.guide_btn.pack(side="right", before=self.dot) if not ok else self.guide_btn.pack_forget()
        kind = self.KINDS.get(bc.session_type)
        if kind != self.kind:   # session identified: set the defaults for it
            self.kind = kind
            self.view.set("Standings" if kind == "quali" else "All laps")   # qualifying opens on the standings
            self.heading.config(text=self.LABELS.get(kind, "Waiting for a session..."))
        sig = (bc.version, kind, self.view.get(), self.sel)
        if sig != self.sig:
            self.sig = sig
            self.render()

    @staticmethod
    def build_rows(laps, ids, view, sel):
        """Rows for the table: lap dicts, or plain strings for the dim separator lines."""
        if sel is not None:
            ids, laps = [c for c in ids if c == sel], [l for l in laps if l["car"] == sel]
        if view == "All laps":
            return list(reversed(laps))
        if view == "Valid only":
            return [l for l in reversed(laps) if not l["invalid"]]
        best_valid, best_bad = {}, {}   # standings: one best lap per driver
        for l in laps:
            if not l["ms"]:
                continue
            pool = best_bad if l["invalid"] else best_valid
            if l["car"] not in pool or l["ms"] < pool[l["car"]]["ms"]:
                pool[l["car"]] = l
        valid = sorted(best_valid.values(), key=lambda l: l["ms"])
        bad = sorted((l for c, l in best_bad.items() if c not in best_valid), key=lambda l: l["ms"])
        none = [dict(car=c, driver=None, n="", ms=None, splits=[None] * 3, invalid=False, ok=False, out=False,
                     inl=False, air="", road="", grip="", empty=True)
                for c in ids if c not in best_valid and c not in best_bad]
        rows = list(valid)
        for title, group in (("best invalid laps", bad), ("no lap yet", none)):
            if group:
                rows += ["  - " + title] + group
        return rows

    def render(self):
        bc = self.bc
        self.ids = sorted(bc.entries, key=lambda c: bc.entries[c]["num"])
        if self.sel not in self.ids:
            self.sel = None
        menu = self.menu["menu"]
        menu.delete(0, "end")
        for name, cid in [(self.ALL, None)] + [(self.label(c), c) for c in self.ids]:
            menu.add_command(label=name, command=lambda c=cid: self.choose(c))
        self.driver.set(self.ALL if self.sel is None else self.label(self.sel))
        self.drivers.delete(0, "end")
        for c in self.ids:
            e = bc.entries[c]
            self.drivers.insert("end", f"{'▶' if c == bc.player else ' '} #{e['num']:<3} {bc.name(c)[:12]:<12} "
                                       f"{CARS.get(e['model'], 'Car #' + str(e['model']))[:20]}")
        if self.sel is not None:
            self.drivers.selection_set(self.ids.index(self.sel))
        pool = [l for l in bc.laps if not l["invalid"] and l["ok"] and l["ms"]]   # session-wide, valid laps only
        best = min((l["ms"] for l in pool), default=None)
        sbest = [min((l["splits"][k] for l in pool if l["splits"][k]), default=None) for k in range(3)]
        junk = [l for l in bc.laps if l["invalid"] and l["ms"]]   # invalid laps: yellow only if faster than the valid best
        ibest = min((l["ms"] for l in junk), default=None)
        ibest = ibest if ibest is not None and (best is None or ibest < best) else None
        isb = []
        for k in range(3):
            v = min((l["splits"][k] for l in junk if l["splits"][k]), default=None)
            isb.append(v if v is not None and (sbest[k] is None or v < sbest[k]) else None)
        marks = (best, sbest, ibest, isb)
        rows = self.build_rows(bc.laps, self.ids, self.view.get(), self.sel)
        if self.kind == "race":
            rows, note = [], "Race view is coming in the next update."
        elif self.kind is None:
            rows, note = [], bc.diagnose()
        else:
            note = "No laps yet."
        self.text.config(state="normal")
        self.text.delete("1.0", "end")
        if not rows:
            self.text.insert("end", note, "dim")
        stripe = 0
        for l in rows:
            if isinstance(l, str):   # separator line in the standings
                self.text.insert("end", l + "\n", "dim")
                stripe = 0
                continue
            extra = ("zebra",) if stripe % 2 else ()
            stripe += 1
            for text, tag in self.line(l, marks):
                self.text.insert("end", text, (tag, *extra) if tag else extra)
            self.text.insert("end", "\n", extra)
        self.text.config(state="disabled")

    def line(self, l, marks):
        best, sbest, ibest, isb = marks
        bad = "inv" if l["invalid"] else "dim" if l.get("empty") else None

        def tag(value, top, itop):   # purple: best valid; yellow: invalid but faster than every valid one
            if value is None:
                return bad
            if bad:
                return "fast" if value == itop else bad
            return "best" if l["ok"] and value == top else None

        def gap(value, ref):   # gap to the fastest valid time; recalculated on every redraw
            return "--" if value is None or ref is None else f"{(value - ref) / 1000:+.3f}"
        e = self.bc.entries.get(l["car"], {})
        cells = [(l["n"], bad), (e.get("num", l["car"]), bad), (self.bc.name(l["car"], l["driver"]), bad),
                 (CARS.get(e.get("model"), f"Car #{e.get('model', '?')}"), bad),
                 (lap_time(l["ms"] or 0) or "--", tag(l["ms"], best, ibest))]
        cells += [(sec(v), tag(v, sbest[k], isb[k])) for k, v in enumerate(l["splits"])]
        def gtag(value, ref):   # red: slower than the fastest valid time, green: faster
            if value is None or ref is None or value == ref:
                return bad
            return "gpos" if value > ref else "gneg"
        cells += [(gap(l["ms"], best), gtag(l["ms"], best))]
        cells += [(gap(v, sbest[k]), gtag(v, sbest[k])) for k, v in enumerate(l["splits"])]
        cells += [(l["air"], bad), (l["road"], bad), (l["grip"], bad)]
        segs = []
        for i, ((text, tg), (_, w)) in enumerate(zip(cells, self.COLS)):
            segs.append((self.pad(text, w), tg))
            if i in self.DIVS:
                segs.append(("│ ", "div"))
        if l["out"] or l["inl"]:
            segs.append(("out" if l["out"] else "in", "dim"))
        return segs


PAGES = [DashboardPage, TyresPage, FuelPage]   # add new pages here (class with .title and update_view(d), built as cls(body, app))


class Recorder:
    """Saves one CSV per recording. Modes: manual, laps (full laps), time (minutes of live driving)."""
    COLUMNS = (["time_s", "lap", "last_lap_ms"] + [f"psi_{w}" for w in WHEELS]
               + [f"core_c_{w}" for w in WHEELS] + ["air_c", "track_c", "fuel_l", "in_pit", "sector", "last_sector_ms"])

    def __init__(self, folder):
        self.folder, self.file, self.mode, self.armed = folder, None, None, False
        self.limit = self.laps_done = 0
        self.t0 = self.stop_at = None
        self.last_file, self.meta, self.stopped_at = "", None, -1e9

    @property
    def active(self):
        return self.armed or self.file is not None

    def start(self, mode, limit, d, clock, wait=False):
        self.mode, self.limit, self.laps_done, self.stop_at, self.wait = mode, limit, 0, None, wait
        if wait:
            self.armed = True   # begin at the next start/finish crossing
        else:
            self.open(d, clock)

    def open(self, d, clock):
        os.makedirs(self.folder, exist_ok=True)
        session = SESSIONS.get(d["session"], "session").lower().replace(" ", "")
        self.last_file = f"{d['car'] or 'acc'}_{d['track'] or 'track'}_{session}_{datetime.now():%Y%m%d_%H%M%S}.csv"
        self.file = open(os.path.join(self.folder, self.last_file), "w", newline="")
        self.writer = csv.writer(self.file)
        mode = {"manual": "manual", "laps": f"{self.limit:g} laps", "time": f"{self.limit:g} min"}[self.mode]
        for key, value in [("car", d["car"]), ("track", d["track"]),   # constant values: written once
                           ("session", SESSIONS.get(d["session"], "")),
                           ("ballast_kg", f"{d['ballast']:.0f}"), ("tank_l", f"{d['capacity']:.0f}" if 20 < d["capacity"] < 200 else ""), ("mode", mode), ("start_line", "yes" if self.wait else "no"),
                           ("started", f"{datetime.now():%Y-%m-%d %H:%M:%S}")]:
            self.writer.writerow([f"# {key}", value])
        self.writer.writerow(self.COLUMNS)
        self.meta = (d["car"], d["track"], d["session"])
        self.stats, self.n = [[1e9, -1e9, 0.0] for _ in range(8)], 0
        self.t0 = clock

    def summary(self):   # [(min, max, avg)] x 8 for the current recording
        return [(a, b, c / self.n) for a, b, c in self.stats] if self.n else None

    def stop(self):
        self.armed = False
        if self.file:
            self.file.close()
            self.file = None
            self.stopped_at = time.monotonic()

    def update(self, d, clock, crossed, store):
        if self.armed:
            if crossed:
                self.armed = False
                self.open(d, clock)
            return
        if self.file is None:
            return
        if (d["car"], d["track"], d["session"]) != self.meta:   # header would no longer be true
            self.stop()
            return
        if store:
            air, road = d["air_road"]
            self.writer.writerow([f"{clock - self.t0:.2f}", d["laps"] + 1,
                                  d["last_ms"] if d["laps"] > 0 else "",
                                  *(f"{v:.2f}" for v in (*d["psi"], *d["core"], air, road, d["fuel"])), d["in_pit"],
                                  d["sector"], d["sector_ms"]])
            self.n += 1
            for st, v in zip(self.stats, (*d["psi"], *d["core"])):
                st[0], st[1], st[2] = min(st[0], v), max(st[1], v), st[2] + v
            self.file.flush()
        if crossed:
            self.laps_done += 1
            if self.mode == "laps" and self.laps_done >= self.limit:
                self.stop_at = clock + 1.0   # keep going a second so the final lap time arrives
        if self.stop_at is not None and clock >= self.stop_at:
            self.stop()
        elif self.mode == "time" and clock - self.t0 >= self.limit * 60:
            self.stop()


class App:
    def __init__(self, root):
        self.root = root
        root.title(APP_NAME)
        root.geometry("1500x780")
        root.minsize(900, 520)
        root.configure(bg=BG)
        self.acc, self.hist = ACC(), History()
        self.last = self.prev_laps = None
        self.last_store = -1.0
        self.session_views, self.fuel_line, self.pit_seen, self.prev_sector = [], None, False, None
        self.bc = Broadcast()
        self.rec = Recorder(os.path.join(os.path.dirname(os.path.abspath(__file__)), "recordings"))
        root.protocol("WM_DELETE_WINDOW", lambda: (self.rec.stop(), self.bc.close(), root.destroy()))
        side = tk.Frame(root, bg=PANEL, width=190)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        self.logo = tk.PhotoImage(data=ICON_B64)
        root.iconphoto(True, self.logo)
        tk.Label(side, image=self.logo, bg=PANEL).pack(pady=(18, 16))
        main = tk.Frame(root, bg=BG)
        main.pack(side="left", fill="both", expand=True, padx=14, pady=12)
        head = tk.Frame(main, bg=BG)
        head.pack(fill="x")
        self.title = tk.Label(head, bg=BG, fg=FG, font=("Segoe UI", 16, "bold"))
        self.title.pack(side="left")
        self.rec_label = tk.Label(head, bg=BG, fg=DIM, font=("Segoe UI", 11, "bold"))
        self.rec_label.pack(side="right")
        body = tk.Frame(main, bg=BG)
        body.pack(fill="both", expand=True, pady=(10, 0))
        self.pages, self.items = {}, {}
        for cls in PAGES:
            page = cls(body, self)
            page.place(relx=0, rely=0, relwidth=1, relheight=1)
            item = tk.Label(side, text=cls.title, bg=PANEL, fg=DIM, anchor="w", padx=22, pady=10,
                            font=("Segoe UI", 11), cursor="hand2")
            item.pack(fill="x")
            item.bind("<Button-1>", lambda e, n=cls.title: self.show(n))
            self.pages[cls.title], self.items[cls.title] = page, item
        tk.Label(side, text="more coming soon", bg=PANEL, fg="#444b55", anchor="w",
                 padx=22, pady=10, font=("Segoe UI", 10, "italic")).pack(fill="x")
        about = tk.Label(side, text="About", bg=PANEL, fg=DIM, anchor="w", padx=22, pady=12,
                         font=("Segoe UI", 10), cursor="hand2")
        about.pack(side="bottom", fill="x")
        about.bind("<Button-1>", lambda e: self.about())
        self.show(PAGES[0].title)
        self.tick()

    def about(self):
        win = tk.Toplevel(self.root)
        win.title(f"About {APP_NAME}")
        win.configure(bg=CARD)
        win.resizable(False, False)
        win.transient(self.root)
        tk.Label(win, text=APP_NAME, bg=CARD, fg=FG, font=("Segoe UI", 16, "bold")).pack(padx=40, pady=(24, 12))
        for key, value in (("Version", VERSION), ("Developer", DEVELOPER), ("Build date", BUILD_DATE)):
            row = tk.Frame(win, bg=CARD)
            row.pack(fill="x", padx=40, pady=2)
            tk.Label(row, text=key.upper(), width=11, anchor="w", bg=CARD, fg=DIM,
                     font=("Segoe UI", 8, "bold")).pack(side="left")
            tk.Label(row, text=value, bg=CARD, fg=FG, font=("Segoe UI", 11)).pack(side="left")
        button(win, "Close", ACCENT, win.destroy, padx=18, pady=5).pack(pady=(18, 22))
        win.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() - win.winfo_width()) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - win.winfo_height()) // 2
        win.geometry(f"+{x}+{y}")

    def show(self, name):
        self.current = name
        self.pages[name].lift()
        self.title.config(text=name)
        for n, item in self.items.items():
            item.config(fg=ACCENT if n == name else DIM, bg="#1f2530" if n == name else PANEL)

    def tick(self):
        self.root.after(TICK_MS, self.tick)
        d, h = self.acc.read(), self.hist
        live = d["status"] == LIVE
        self.bc.grip = GRIPS[d["grip"]] if 0 <= d["grip"] < len(GRIPS) else "--"
        self.bc.poll()
        if live:
            now = time.monotonic()
            if self.last is not None:
                h.clock += now - self.last
            self.last = now
            if self.prev_laps is not None and d["laps"] > self.prev_laps:
                h.laps.append([h.clock, d["laps"], d["last_ms"]])
            elif h.laps and h.clock - h.laps[-1][0] < 3 and d["last_ms"] > 0:
                h.laps[-1][2] = d["last_ms"]   # lap time arrives a moment after the crossing
            crossed = self.prev_laps is not None and d["laps"] > self.prev_laps
            self.prev_laps = d["laps"]
            if crossed:   # fuel burnt over the lap just completed
                if self.fuel_line is not None:
                    used = self.fuel_line - d["fuel"]
                    h.fuel_laps.append([d["laps"], None if self.pit_seen or used <= 0 else used, d["fuel"]])
                self.fuel_line, self.pit_seen = d["fuel"], False
            self.pit_seen = self.pit_seen or d["in_pit"] > 0
            sec = d["sector"]   # 0 = S1, 1 = S2, 2 = S3; the wrap back to 0 is the start/finish line
            if self.prev_sector is not None and sec == self.prev_sector + 1:
                h.sectors.append([h.clock, sec, d["sector_ms"]])
            elif h.sectors and h.clock - h.sectors[-1][0] < 3 and d["sector_ms"] > 0:
                h.sectors[-1][2] = d["sector_ms"]   # sector time arrives a moment after the crossing
            self.prev_sector = sec
            stored = h.clock - self.last_store >= STORE_EVERY
            if stored:
                self.last_store = h.clock
                h.t.append(h.clock)
                for s, v in zip(h.s, (*d["psi"], *d["core"])):
                    s.append(v)
            self.rec.update(d, h.clock, crossed, stored)
        else:
            self.last = None
        self.update_recording_ui(h.clock, live)
        self.pages[self.current].update_view(d)

    def load_session(self, path):   # one file, shown by every Sessions tab
        try:
            session = Session(path)
        except Exception as e:
            return messagebox.showerror("Session", f"Could not read {os.path.basename(path)}:\n{e}")
        for view in self.session_views:
            view.set_session(session)

    def begin(self, mode, limit=0, wait=False):
        d = self.acc.read()
        if not d["car"]:
            return "ACC is not running yet."
        self.rec.start(mode, limit, d, self.hist.clock, wait)

    def update_recording_ui(self, clock, live):
        r = self.rec
        if r.armed:
            self.rec_label.config(text="○ armed: waiting for the start/finish line (" + (f"{r.limit} laps" if r.mode == "laps" else f"{r.limit:g} min") + ")", fg=LAP)
        elif r.file:
            t = int(clock - r.t0)
            extra = {"manual": "", "time": f" / {int(r.limit * 60) // 60:02d}:{int(r.limit * 60) % 60:02d}",
                     "laps": f"   lap {r.laps_done + 1} of {r.limit}"}[r.mode]
            self.rec_label.config(text=f"● REC {t // 60:02d}:{t % 60:02d}{extra}", fg="#ff5c6c")
        elif time.monotonic() - r.stopped_at < SAVED_SHOW_S:
            self.rec_label.config(text=f"Saved: {r.last_file}", fg=ACCENT)
        elif live:
            self.rec_label.config(text="● LIVE", fg="#3ddc97")
        else:
            self.rec_label.config(text="○ waiting for ACC", fg=DIM)


if __name__ == "__main__":
    window = TkinterDnD.Tk() if TkinterDnD else tk.Tk()
    try:   # dark title bar on Windows 10/11
        window.update()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4)
    except Exception:
        pass
    App(window)
    window.mainloop()
