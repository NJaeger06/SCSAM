"""SCEWS v0.13.1 - Startup, consent and telemetry setup."""

import ctypes
import tkinter as tk

from ctypes import wintypes
from tkinter import messagebox, ttk
from app_paths import user_data_dir


VERSION = "0.13.1"
AGREEMENT_VERSION = "1.2"

APP_DIR = user_data_dir()

ACCEPTANCE_FILE = APP_DIR / "agreement_version.txt"

_mutex = None

AGREEMENT = """STARCITIZEN EARLY WARNING SYSTEM (SCEWS)

USER AGREEMENT AND DISCLAIMER

SCEWS is an independent, community-developed third-party
application and is not affiliated with, endorsed by, or
supported by Cloud Imperium Games or Roberts Space Industries.


THIRD-PARTY CREDITS AND ACKNOWLEDGEMENTS

SCEWS acknowledges Sokren, developer of SC Telemetry Deck,
for their contributions to the Star Citizen telemetry
community.

Earlier versions used schema resources from Sokren's
SC Telemetry Deck (MPL-2.0).
https://github.com/Sokren/sc-telemetry-deck

This version uses the official Star Citizen SDK sc-5.0.4
telemetry definitions from Cloud Imperium Games. See the
included SDK licence and notices.


TELEMETRY AND PRIVACY

SCEWS reads the local game stream for cockpit warnings.
Enable Game Telemetry in Star Citizen. In SCEWS you can
enter its passphrase manually or choose Auto Connect.
Auto Connect reads GameTelemetryPassphrase from the
running game's local profile when connecting. It stays
enabled across launches until you disconnect or connect
manually. Never enter your RSI password. Leave game
actions off.

Only the game on this PC receives the passphrase. It is
held in memory for reconnects until you disconnect, it is
rejected, or you quit. SCEWS does not save it or record
telemetry frames. No gameplay commands are sent.
SCEWS leaves Windows and game settings unchanged.

Preferences, custom sounds and rotating diagnostic logs
stay on this PC. See README.txt for locations and removal.
Support and privacy contact: NJaeger06 via
https://github.com/NJaeger06/SCEWS/issues
Never post your passphrase or private information.


DISCLAIMER

SCEWS is experimental software provided as-is.

Game updates may affect functionality, compatibility
and warning accuracy.

SCEWS is a supplementary audio assistance application.
Warnings may be delayed, inaccurate or unavailable.

Use of this software is at your own risk.


CUSTOM AUDIO

Users are responsible for ensuring they have permission
to use any custom audio files they import.


ACCEPTANCE

By selecting Agree and Continue, you acknowledge that
you have read and understood this agreement.
"""


def acquire_instance():

    global _mutex

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)

    kernel.CreateMutexW.argtypes = [
        wintypes.LPVOID,
        wintypes.BOOL,
        wintypes.LPCWSTR
    ]

    kernel.CreateMutexW.restype = wintypes.HANDLE

    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL

    ctypes.set_last_error(0)

    handle = kernel.CreateMutexW(
        None,
        False,
        # Share the legacy mutex so old and new builds cannot run together.
        r"Local\SCSAM_SingleInstance"
    )

    error = ctypes.get_last_error()

    if not handle:
        raise ctypes.WinError(error)

    if error == 183:
        kernel.CloseHandle(handle)
        return False

    _mutex = handle
    return True


def agreement_remembered():

    try:
        return (
            ACCEPTANCE_FILE.read_text(
                encoding="utf-8"
            ).strip() == AGREEMENT_VERSION
        )

    except (OSError, UnicodeError):
        return False


def save_agreement():

    APP_DIR.mkdir(parents=True, exist_ok=True)

    temporary = ACCEPTANCE_FILE.with_suffix(".tmp")

    temporary.write_text(
        AGREEMENT_VERSION,
        encoding="utf-8"
    )

    temporary.replace(ACCEPTANCE_FILE)


def show_agreement():

    accepted = False

    root = tk.Tk()
    from mfd_theme import apply_theme
    apply_theme(root)
    root.title("SCEWS - User Agreement")
    root.configure(bg="#030A05")

    width = min(720, root.winfo_screenwidth() - 60)
    height = min(720, root.winfo_screenheight() - 100)

    x = (root.winfo_screenwidth() - width) // 2
    y = (root.winfo_screenheight() - height) // 2

    root.geometry(f"{width}x{height}+{x}+{y}")
    root.minsize(min(500, width), min(400, height))

    remember = tk.BooleanVar(value=False)

    header = tk.Frame(root, bg="#030A05")
    header.pack(fill="x", padx=24, pady=(20, 12))

    tk.Label(
        header,
        text="SCEWS",
        bg="#030A05",
        fg="#39FF6A",
        font=("Consolas", 23, "bold")
    ).pack(anchor="w")

    tk.Label(
        header,
        text="USER AGREEMENT  |  v" + VERSION + " BETA",
        bg="#030A05",
        fg="#7DBD88",
        font=("Consolas", 10)
    ).pack(anchor="w")

    footer = tk.Frame(root, bg="#030A05")
    footer.pack(side="bottom", fill="x", padx=24, pady=18)

    tk.Checkbutton(
        footer,
        text="Don't show this agreement again",
        variable=remember,
        bg="#030A05",
        fg="#85EB9B",
        selectcolor="#103D1C",
        activebackground="#030A05",
        activeforeground="#B7FFC8",
        font=("Consolas", 10)
    ).pack(anchor="w", pady=(0, 15))

    buttons = tk.Frame(footer, bg="#030A05")
    buttons.pack(fill="x")

    def decline():
        root.destroy()

    def accept():
        nonlocal accepted

        if remember.get():
            try:
                save_agreement()
            except OSError:
                messagebox.showwarning(
                    "SCEWS",
                    "Unable to save your preference. "
                    "The agreement may appear again.",
                    parent=root
                )

        accepted = True
        root.destroy()

    tk.Button(
        buttons,
        text="DECLINE & EXIT",
        command=decline,
        bg="#08180D",
        fg="#B7FFC8",
        activebackground="#103D1C",
        activeforeground="#B7FFC8",
        relief="flat",
        font=("Consolas", 10),
        padx=18,
        pady=9
    ).pack(side="left")

    tk.Button(
        buttons,
        text="AGREE & CONTINUE",
        command=accept,
        bg="#17672B",
        fg="#B7FFC8",
        activebackground="#216B32",
        activeforeground="#B7FFC8",
        relief="flat",
        font=("Consolas", 10, "bold"),
        padx=18,
        pady=9
    ).pack(side="right")

    body = tk.Frame(root, bg="#08180D")
    body.pack(fill="both", expand=True, padx=24)

    scrollbar = ttk.Scrollbar(body)
    scrollbar.pack(side="right", fill="y")

    text = tk.Text(
        body,
        wrap="word",
        bg="#08180D",
        fg="#85EB9B",
        font=("Consolas", 10),
        relief="flat",
        padx=18,
        pady=15,
        spacing3=3,
        yscrollcommand=scrollbar.set
    )

    text.pack(fill="both", expand=True)
    scrollbar.config(command=text.yview)

    text.tag_configure(
        "heading",
        foreground="#39FF6A",
        font=("Consolas", 10, "bold")
    )

    for line in AGREEMENT.splitlines():
        if line and line.isupper():
            text.insert("end", line + "\n", "heading")
        else:
            text.insert("end", line + "\n")

    text.configure(state="disabled")

    root.protocol("WM_DELETE_WINDOW", decline)
    root.bind("<Escape>", lambda event: decline)

    root.mainloop()

    return accepted


def notify(title, text, flags=0x40):

    return ctypes.windll.user32.MessageBoxW(
        None,
        text,
        title,
        flags | 0x00010000
    )


def startup():
    from mfd_theme import set_app_identity
    set_app_identity()

    if not acquire_instance():

        notify(
            "SCEWS",
            "SCEWS is already running.\n\n"
            "Please check your system tray."
        )

        return False

    if not agreement_remembered():

        if not show_agreement():
            return False

    return True

