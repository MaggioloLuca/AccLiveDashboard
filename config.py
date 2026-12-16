"""All settings of ACC Live Dashboard in one place.

Sections, in order:
  1. User settings      - read from settings.ini (next to the .exe, or next to this file when run as a script)
  2. App info and paths
  3. Timing and limits  - fixed values the code relies on
  4. Colors and fonts
  5. ACC data tables    - names ACC only gives as numbers
  6. User messages      - every sentence the app shows, so wording can be changed without reading the code
"""
import configparser
import os
import sys

# --------------------------------------------------------------------------------------------------------------------
# 2. App info and paths (first, because the settings file location depends on them)
# --------------------------------------------------------------------------------------------------------------------
APP_NAME, VERSION, DEVELOPER, BUILD_DATE = "ACC Live Dashboard", "0.1", "Luca Maggiolo", "2026-12-12"
# Next to the script (or next to the .exe once built): settings.ini, recordings/ and an optional assets/ override.
BASE_DIR = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
BUNDLED_ASSETS_DIR = os.path.join(getattr(sys, "_MEIPASS", BASE_DIR), "assets")   # copy packed inside the .exe
RECORDINGS_DIR = os.path.join(BASE_DIR, "recordings")
SETTINGS_FILE_NAME = "settings.ini"
# Used when the program folder is read-only (for example under Program Files).
SETTINGS_FALLBACK_DIR = os.path.join(os.environ.get("APPDATA") or BASE_DIR, APP_NAME)

# --------------------------------------------------------------------------------------------------------------------
# 1. User settings (settings.ini)
# --------------------------------------------------------------------------------------------------------------------
# section, key, default, minimum, maximum, type
USER_SETTINGS = {
    "TYRES_PLOT_HISTORY_S": ("Tyres", "live_plot_history_seconds", 300, 60, 1800, int),
    "REC_SAMPLE_INTERVAL_S": ("Recording", "sample_interval_seconds", 0.2, 0.1, 10.0, float),
    "REC_SAVED_NOTICE_S": ("Recording", "saved_notice_seconds", 5, 0, 60, float),
}

SETTINGS_TEMPLATE = f"""\
; {APP_NAME} settings.
; Edit a value, save, and restart the app. Delete this file to get the defaults back.
; A missing or invalid value falls back to its default.

[Tyres]
; Tyres > Live: how many seconds of history the plot shows (60-1800).
; The min / max / avg values cover the same period when nothing is being recorded.
live_plot_history_seconds = 300

[Recording]
; Seconds between two stored samples (0.1-10).
; Sets how often a row is written to a recording and the detail of the live plot.
sample_interval_seconds = 0.2

; Seconds the "Saved: <file name>" notice stays in the top right after a recording ends (0-60).
saved_notice_seconds = 5
"""

SETTINGS_WARNINGS = []   # problems found while reading settings.ini, shown once at startup


def _settings_path():
    """settings.ini next to the program; created there with the defaults if missing, else in %APPDATA%."""
    for folder in (BASE_DIR, SETTINGS_FALLBACK_DIR):
        path = os.path.join(folder, SETTINGS_FILE_NAME)
        if os.path.exists(path):
            return path
    for folder in (BASE_DIR, SETTINGS_FALLBACK_DIR):
        path = os.path.join(folder, SETTINGS_FILE_NAME)
        try:
            os.makedirs(folder, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(SETTINGS_TEMPLATE)
            return path
        except OSError:
            continue
    return None


def _load_user_settings():
    values = {name: spec[2] for name, spec in USER_SETTINGS.items()}
    path = _settings_path()
    if path is None:
        return values, None
    parser = configparser.ConfigParser(inline_comment_prefixes=(";", "#"))
    try:
        parser.read(path, encoding="utf-8-sig")
    except configparser.Error as e:
        SETTINGS_WARNINGS.append(f"The file could not be read, defaults are used:\n{e}")
        return values, path
    for name, (section, key, default, low, high, kind) in USER_SETTINGS.items():
        raw = parser.get(section, key, fallback=None)
        if raw is None:
            continue
        try:
            value = kind(float(raw.replace(",", ".")))
            if not low <= value <= high:
                raise ValueError
            values[name] = value
        except ValueError:
            SETTINGS_WARNINGS.append(f"[{section}] {key} = {raw.strip()}: must be {low}-{high}, using {default}.")
    return values, path


_user, SETTINGS_PATH = _load_user_settings()
TYRES_PLOT_HISTORY_S = _user["TYRES_PLOT_HISTORY_S"]    # Tyres > Live: seconds of history on the plot
REC_SAMPLE_INTERVAL_S = _user["REC_SAMPLE_INTERVAL_S"]  # seconds between stored samples (plot + recordings)
REC_SAVED_NOTICE_S = _user["REC_SAVED_NOTICE_S"]        # seconds the "Saved: file" notice stays visible

# --------------------------------------------------------------------------------------------------------------------
# 3. Timing and limits
# --------------------------------------------------------------------------------------------------------------------
APP_REFRESH_MS = 100                  # how often ACC is read and the current page redrawn
REC_LAPS_RANGE = (1, 200)             # Recording panel, "Laps" mode: accepted lap counts
REC_MINUTES_RANGE = (0.5, 600)        # Recording panel, "Time" mode: accepted minutes
REC_DEFAULT_LAPS, REC_DEFAULT_MINUTES = "3", "10"
FUEL_PLAN_DEFAULT_LAPS = "30"         # Fuel > Live: lap count pre-filled in the planner
TYRE_CORE_COLD_C, TYRE_CORE_HOT_C = 70, 100   # Tyres: core temperature shown blue below, red above
BC_DEFAULT_PORT, BC_DEFAULT_PASSWORD = 9000, "asd"   # Dashboard > Broadcasting: values written to broadcasting.json
GUIDE_REFRESH_MS = 500                # Broadcasting setup window: checklist refresh rate

# --------------------------------------------------------------------------------------------------------------------
# 4. Colors and fonts
# --------------------------------------------------------------------------------------------------------------------
UI_FONT, MONO_FONT = "Segoe UI", "Consolas"

COLOR_BG = "#0f1115"              # window background
COLOR_SIDEBAR = "#161a20"         # left navigation bar
COLOR_CARD = "#1d222a"            # boxes and panels
COLOR_PLOT_GRID = "#2a303a"       # plot grid lines
COLOR_TEXT = "#e6e8eb"
COLOR_TEXT_DIM = "#7c8590"        # labels, hints, inactive values
COLOR_ACCENT = "#3b9cff"          # selected page / tab, main buttons
COLOR_WHITE = "white"             # text on colored buttons
COLOR_BUTTON = "#2a303a"          # secondary buttons and dropdowns
COLOR_INPUT_BG = "#11151a"        # entry fields and the setup checklist
COLOR_SELECTED_NAV = "#1f2530"    # selected sidebar item / tab background
COLOR_SIDEBAR_SOON = "#444b55"    # "more coming soon"
COLOR_GOOD = "#3ddc97"            # green: live, connected, purple-sector laps, faster gaps
COLOR_BAD = "#ff5c6c"             # red: errors, invalid laps, slower gaps, recording
COLOR_LAP_MARK = "#ffd166"        # yellow: start/finish lines, armed recording, fastest invalid times
COLOR_SECTOR_MARK = "#8a94a3"     # plot: sector boundary lines
COLOR_REC_START = "#2ea36b"       # "Start recording" button
COLOR_REC_STOP = "#d9485a"        # "Stop recording" / "Cancel" button
COLOR_FASTEST = "#c77dff"         # Dashboard: purple, fastest valid lap / sector
COLOR_TABLE_HEADER = "#aeb6c2"    # Dashboard: column names
COLOR_TABLE_DIVIDER = "#3a4250"   # Dashboard: vertical rules between column groups
COLOR_TABLE_ZEBRA = "#232a34"     # Dashboard: alternate row background
COLOR_LIST_SELECTED = "#2a3b55"   # Dashboard: selected driver in the drivers pane
COLOR_TYRE_COLD, COLOR_TYRE_OK, COLOR_TYRE_HOT = "#4aa3ff", COLOR_GOOD, COLOR_BAD

WHEELS = ["FL", "FR", "RL", "RR"]
WHEEL_COLORS = ["#4aa3ff", "#ff9f43", "#3ddc97", "#ff5c6c"]
PLOT_SERIES_NAMES = WHEELS + WHEELS          # 4 pressures, then 4 core temperatures
PLOT_SERIES_COLORS = WHEEL_COLORS + WHEEL_COLORS
# Tyres plot panels: title, series indexes, minimum visible span, axis label format
TYRES_PLOT_PANELS = [("Pressure (psi)", range(0, 4), 0.6, "{:.1f}"),
                     ("Core temperature (°C)", range(4, 8), 8, "{:.0f}")]

# --------------------------------------------------------------------------------------------------------------------
# 5. ACC data tables
# --------------------------------------------------------------------------------------------------------------------
ACC_STATUS_LIVE = 2   # shared memory status: 0 off, 1 replay, 2 live, 3 pause
ACC_SESSION_TYPES = {0: "Practice", 1: "Qualifying", 2: "Race", 3: "Hotlap", 4: "Time attack",
                     5: "Drift", 6: "Drag", 7: "Hotstint", 8: "Superpole"}
ACC_TRACK_GRIP = ["Green", "Fast", "Optimum", "Greasy", "Damp", "Wet", "Flooded"]
# words kept as written when car / track ids are turned into names ("ford_mustang_gt3" -> "Ford Mustang GT3")
CAR_NAME_ACRONYMS = {"gt2": "GT2", "gt3": "GT3", "gt4": "GT4", "gtc": "GTC", "evo": "Evo", "amg": "AMG",
                     "bmw": "BMW", "ktm": "KTM", "amr": "AMR", "lms": "LMS", "cota": "COTA", "tcx": "TCX"}
# broadcasting car model ids
ACC_CAR_MODELS = {
    0: "Porsche 991 GT3 R", 1: "Mercedes-AMG GT3", 2: "Ferrari 488 GT3", 3: "Audi R8 LMS",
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

# --------------------------------------------------------------------------------------------------------------------
# 6. User messages
# --------------------------------------------------------------------------------------------------------------------
MSG_SETTINGS_TITLE = "Settings"
MSG_SETTINGS_PROBLEMS = "Some values in {path} were ignored:\n\n{problems}"

# Tyres plot
MSG_PLOT_WAITING_LIVE = "Waiting for live data from ACC..."
MSG_PLOT_NO_SESSION = "Open or drop a recorded session (.csv)"
MSG_TYRES_STATS_RECORDING = "min / max / avg: current recording"
MSG_TYRES_STATS_HISTORY = "min / max / avg: last {period}"

# Info card
MSG_INFO_WAITING = "Waiting for ACC"
MSG_INFO_NO_SESSION = "No session loaded"

# Recording panel (Live tabs) and the header label
REC_HINTS = {"manual": "Records until you press stop.",
             "laps": ("Starts now; counts every line crossing.", "Starts at the next line; full laps only."),
             "time": ("Starts now; only time on track counts.", "Starts at the next start/finish line.")}
MSG_REC_BAD_LAPS = "Enter a valid lap count ({0}-{1})".format(*REC_LAPS_RANGE)
MSG_REC_BAD_MINUTES = "Enter a valid time in minutes ({0}-{1})".format(*REC_MINUTES_RANGE)
MSG_REC_ACC_NOT_RUNNING = "ACC is not running yet."
MSG_REC_START, MSG_REC_STOP, MSG_REC_CANCEL = "●  Start recording", "■  Stop recording", "Cancel"
MSG_REC_START_AT_LINE = "Start at the start/finish line"
MSG_REC_ARMED = "○ armed: waiting for the start/finish line ({target})"
MSG_REC_RUNNING = "● REC {elapsed}{extra}"
MSG_REC_SAVED = "Saved: {file}"
MSG_STATUS_LIVE = "● LIVE"
MSG_STATUS_WAITING = "○ waiting for ACC"

# Session file panel (Sessions tabs)
MSG_FILE_NONE = "No file loaded"
MSG_FILE_DROP_HINT = "Or drop a recording (.csv) anywhere on this tab."
MSG_FILE_NO_DROP = "pip install tkinterdnd2 to enable drag and drop."
MSG_FILE_READ_ERROR = "Could not read {file}:\n{error}"

# Dashboard
MSG_DASH_WAITING = "Waiting for a session..."
MSG_DASH_RACE_SOON = "Race view is coming in the next update."
MSG_DASH_NO_LAPS = "No laps yet."
DASH_LEGEND_ROWS = [  # sample text, tag, explanation
    ("1:42.123", "best", "Purple - fastest valid lap of the session; also the fastest valid time in a sector."),
    ("1:42.456", "green", "Green lap time - not the fastest lap, but it contains one or more sectors that are the "
                          "fastest valid ones (shown in purple)."),
    ("1:41.900", "fast", "Yellow - fastest lap time or sector among invalidated laps."),
    ("1:43.001", "inv", "Red - invalidated lap (track limits, cut...)."),
    ("+0.350", "gpos", "Gap in red - slower than the fastest time."),
    ("-0.120", "gneg", "Gap in green - faster than the fastest valid time (an invalid lap)."),
    ("--", "dim", "No time, or no reference available yet.")]
MSG_DASH_LEGEND_NOTE = "Gaps are measured against the purple times (fastest invalid times when no valid lap exists yet)."

# Broadcasting: status line on the Dashboard
MSG_BC_WAITING = "waiting for ACC (port {port})"
MSG_BC_NOT_SET_UP = "broadcasting is not set up (broadcasting.json)"
MSG_BC_CONNECTED_WAITING = "Connected, waiting for the session data..."
MSG_BC_FILE_MISSING = "broadcasting.json not found: open 'Broadcasting' and use step 1."
MSG_BC_NO_PORT = "broadcasting.json has no port set: open 'Broadcasting' and use step 1."
MSG_BC_REFUSED = "ACC refused the connection ({reason}): check the password in broadcasting.json."
MSG_BC_NOTHING_LISTENING = ("Nothing answers on port {port}: ACC is closed, in the menus, or started before "
                            "the file was written. Join a session; if it persists restart ACC.")
MSG_BC_NOT_ANSWERING = ("ACC is not answering on port {port}. Make sure you are in a session; if you left and "
                        "rejoined or restarted this app, a restart of ACC clears stale connections.")

# Broadcasting setup window
MSG_GUIDE_TITLE = "Broadcasting setup"
MSG_GUIDE_INTRO = "Needed to see the other drivers' laps. Follow the steps in order."
GUIDE_STEPS = [  # title, description, button text (or None)
    ("Write the settings file",
     f"Creates ACC's broadcasting.json (port {BC_DEFAULT_PORT}, password {BC_DEFAULT_PASSWORD}).", "Write file"),
    ("Restart ACC", "ACC only reads the file when it starts.", None),
    ("Start or join a session", "Practice or qualifying, on track or in the pits (not in the menus).", None),
    ("Check the status below", "Every line turns green once ACC answers.", None)]
GUIDE_CHECKS = ("Settings file", "Broadcasting enabled", "ACC listening", "Connected")
MSG_GUIDE_FILE_FOUND = "Found: {path}"
MSG_GUIDE_FILE_MISSING = "Not found: {path}. Use step 1."
MSG_GUIDE_PORT_SET = "Port {port} is set."
MSG_GUIDE_PORT_MISSING = "No port set in the file. Use step 1."
MSG_GUIDE_LISTENING = "ACC answers on port {port}."
MSG_GUIDE_CHECKING = "Checking..."
MSG_GUIDE_NOT_LISTENING = ("Nothing answers on port {port}. ACC is closed, or it started before the file was "
                           "written: restart ACC.")
MSG_GUIDE_CONNECTED = "Connected: lap data is coming in."
MSG_GUIDE_REFUSED = ("ACC refused the connection ({reason}). The password in the file must be "
                     f"'{BC_DEFAULT_PASSWORD}': use step 1.")
MSG_GUIDE_NOT_CONNECTED = "Not connected yet."
MSG_GUIDE_CONFIRM_WRITE = (f"Write ACC's broadcasting settings (port {BC_DEFAULT_PORT}, password "
                           f"'{BC_DEFAULT_PASSWORD}') to:\n\n{{path}}\n\nAn existing file is saved as .bak first.")
MSG_GUIDE_WRITE_ERROR = "Could not write the file:\n{error}"
MSG_GUIDE_WRITE_DONE = "Done. Now restart ACC (it only reads this file at startup)."
MSG_BC_RESTART_TO_APPLY = "restart ACC to apply"
