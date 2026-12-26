"""SCEWS Tactical Green MFD Theme."""

import ctypes
import logging
import sys
from pathlib import Path
from tkinter import TclError, ttk

ICON = Path(__file__).with_name("SCEWS-mfd.ico")


def set_app_identity():
    if sys.platform == "win32":
        try:
            ctypes.OleDLL("shell32").SetCurrentProcessExplicitAppUserModelID(
                ctypes.c_wchar_p("NJaeger06.SCEWS.Desktop"))
        except OSError:
            logging.exception("Could not set SCEWS taskbar identity")


def set_window_icon(window):
    if sys.platform == "win32":
        try:
            window.iconbitmap(str(ICON))
            if window.master is None:
                window.iconbitmap(default=str(ICON))
        except TclError:
            logging.exception("Could not set window icon from %s", ICON)


BG = "#030A05"
PANEL = "#08180D"
BORDER = "#216B32"
GREEN = "#39FF6A"
TEXT = "#85EB9B"
MUTED = "#7DBD88"
DIM = "#527A59"
ACTIVE = "#103D1C"
PRESSED = "#17672B"
AMBER = "#FFB000"
RED = "#FF4545"

FONT = ("Consolas", 10)
BOLD = ("Consolas", 10, "bold")
TITLE = ("Consolas", 21, "bold")


def apply_theme(root):

    set_window_icon(root)
    root.configure(background=BG)

    style = ttk.Style(root)
    style.theme_use("clam")

    style.configure("TNotebook", background=BG)
    style.configure("TNotebook.Tab", background=PANEL, foreground=TEXT, padding=(12, 5))
    style.map("TNotebook.Tab", background=[("selected", ACTIVE)], foreground=[("selected", GREEN)])
    root.option_add("*Font", FONT)
    root.option_add("*Background", BG)
    root.option_add("*Foreground", TEXT)
    root.option_add("*insertBackground", GREEN)

    style.configure(
        ".",
        background=BG,
        foreground=TEXT,
        font=FONT,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
        focuscolor=GREEN
    )

    style.configure(
        "TFrame",
        background=BG
    )

    style.configure(
        "TLabel",
        background=BG,
        foreground=TEXT,
        font=FONT
    )

    style.configure(
        "Title.TLabel",
        background=BG,
        foreground=GREEN,
        font=TITLE
    )

    style.configure(
        "Subtitle.TLabel",
        background=BG,
        foreground=MUTED,
        font=("Consolas", 9)
    )

    style.configure(
        "Telemetry.TLabel",
        background=BG,
        foreground=AMBER,
        font=BOLD
    )

    style.configure(
        "Error.TLabel",
        background=BG,
        foreground=RED,
        font=FONT
    )

    style.configure(
        "TLabelframe",
        background=BG,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
        borderwidth=1,
        relief="solid"
    )

    style.configure(
        "TLabelframe.Label",
        background=BG,
        foreground=GREEN,
        font=BOLD
    )

    style.configure(
        "TButton",
        background=PANEL,
        foreground=GREEN,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
        focuscolor=GREEN,
        relief="flat",
        padding=(8, 5),
        font=BOLD
    )

    style.map(
        "TButton",
        background=[
            ("disabled", BG),
            ("pressed", PRESSED),
            ("active", ACTIVE)
        ],
        foreground=[
            ("disabled", DIM),
            ("pressed", "#CEFFD8"),
            ("active", GREEN)
        ],
        bordercolor=[
            ("active", GREEN),
            ("pressed", GREEN)
        ]
    )

    style.configure(
        "Ack.TButton",
        background="#201704",
        foreground=AMBER,
        bordercolor=AMBER,
        lightcolor="#805B00",
        darkcolor="#805B00",
        font=("Consolas", 11, "bold"),
        padding=(12, 5)
    )

    style.map(
        "Ack.TButton",
        background=[
            ("pressed", "#704900"),
            ("active", "#3D2B00")
        ],
        foreground=[
            ("pressed", "#FFFFFF"),
            ("active", "#FFD56B")
        ],
        bordercolor=[
            ("active", AMBER),
            ("pressed", AMBER)
        ]
    )

    style.configure(
        "TCheckbutton",
        background=BG,
        foreground=TEXT,
        font=FONT,
        indicatorbackground=PANEL,
        indicatorforeground=GREEN,
        indicatorcolor=PANEL,
        indicatormargin=4,
        bordercolor=BORDER,
        padding=(2, 2)
    )

    style.map(
        "TCheckbutton",
        background=[
            ("active", ACTIVE)
        ],
        foreground=[
            ("disabled", DIM),
            ("selected", GREEN),
            ("!selected", MUTED)
        ],
        indicatorbackground=[
            ("selected", GREEN),
            ("!selected", PANEL)
        ],
        indicatorcolor=[
            ("selected", GREEN),
            ("!selected", PANEL)
        ],
        indicatorforeground=[
            ("selected", BG),
            ("!selected", GREEN)
        ]
    )

    style.configure(
        "Horizontal.TScale",
        background=GREEN,
        troughcolor="#102C17",
        bordercolor=BORDER,
        lightcolor=GREEN,
        darkcolor=BORDER,
        sliderlength=16,
        gripcount=0
    )

    style.map(
        "Horizontal.TScale",
        background=[
            ("active", "#A1FFB7"),
            ("pressed", "#FFFFFF")
        ]
    )

    style.configure(
        "Vertical.TScrollbar",
        background=BORDER,
        troughcolor=BG,
        bordercolor=BORDER,
        arrowcolor=GREEN,
        lightcolor=BORDER,
        darkcolor=BORDER
    )

    style.configure(
        "TEntry",
        fieldbackground=PANEL,
        foreground=GREEN,
        insertcolor=GREEN,
        bordercolor=BORDER
    )

    style.configure(
        "TCombobox",
        fieldbackground=PANEL,
        background=PANEL,
        foreground=GREEN,
        arrowcolor=GREEN,
        bordercolor=BORDER
    )

    style.map("TCombobox", fieldbackground=[("readonly", PANEL)],
              foreground=[("readonly", GREEN)], selectbackground=[("readonly", ACTIVE)],
              selectforeground=[("readonly", GREEN)])
    root.option_add("*TCombobox*Listbox.background", PANEL)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", ACTIVE)
    root.option_add("*TCombobox*Listbox.selectForeground", GREEN)

    style.configure(
        "TSeparator",
        background=BORDER
    )

    return style


def telemetry_colour(message):

    message = message.lower()

    if any(word in message for word in (
        "error",
        "failed",
        "rejected",
        "failure",
        "stopped",
        "unavailable"
    )):
        return RED

    if "monitoring" in message:
        return GREEN

    if "standby" in message:
        return MUTED

    if any(word in message for word in (
        "waiting",
        "connecting",
        "starting",
        "interrupted",
        "closed",
        "retrying"
    )):
        return AMBER

    if "connected" in message:
        return GREEN

    return TEXT

