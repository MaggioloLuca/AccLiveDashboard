"""ACC live dashboard. Windows, no extra packages:  python acc_dashboard.py"""
import bisect
import csv
import math
import ctypes
import mmap
import os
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


PAGES = [TyresPage, FuelPage]   # add new pages here (class with .title and update_view(d), built as cls(body, app))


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
        root.geometry("1280x740")
        root.minsize(900, 520)
        root.configure(bg=BG)
        self.acc, self.hist = ACC(), History()
        self.last = self.prev_laps = None
        self.last_store = -1.0
        self.session_views, self.fuel_line, self.pit_seen, self.prev_sector = [], None, False, None
        self.rec = Recorder(os.path.join(os.path.dirname(os.path.abspath(__file__)), "recordings"))
        root.protocol("WM_DELETE_WINDOW", lambda: (self.rec.stop(), root.destroy()))
        side = tk.Frame(root, bg=PANEL, width=190)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Label(side, text="Dashboard", bg=PANEL, fg=FG,
                 font=("Segoe UI", 14, "bold")).pack(pady=(20, 22))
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
