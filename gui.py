"""Tkinter control panel. Tk widgets and settings stay on the main thread."""
from copy import deepcopy
from queue import Empty, SimpleQueue
from threading import Event, Thread
import tkinter as tk
from tkinter import ttk
from mfd_theme import ICON, apply_theme, telemetry_colour, GREEN

import pygame

from hotkey import GlobalHotkey
from joystick_input import JoystickInput
from flight_calls import FLIGHT_TOGGLES
from settings import WARNINGS, load_settings, save_settings, routes
from binding_editor import BindingEditor


def telemetry_dialog(root, commands, auto_enabled=False, remember=None):
    from mfd_theme import set_window_icon, PANEL, TEXT, GREEN
    from telemetry_decoder import valid_passphrase

    win = tk.Toplevel(root)
    win.title("SCEWS | Star Citizen 5.0 telemetry")
    win.transient(root)
    win.resizable(False, False)
    set_window_icon(win)
    box = ttk.Frame(win, padding=16)
    box.grid()
    ttk.Label(box, text="GAME TELEMETRY", style="Title.TLabel").grid(sticky="w")
    ttk.Label(box, text=(
        "In Star Citizen, go to Options > Comms, FOIP, VR & Head Tracking.\n"
        "Set Game Telemetry to Yes. Choose Local Only for access.\n"
        "Game Telemetry Actions can stay off."
    )).grid(sticky="w", pady=(6, 14))
    def choose(automatic, value=None):
        if remember is not None:
            remember(automatic)
        commands.put(("auto" if automatic else "session", value))
        win.destroy()

    ttk.Label(box, text="AUTO CONNECT  |  " + ("ON" if auto_enabled else "OFF"),
              foreground=GREEN).grid(sticky="w")
    ttk.Label(box, text=(
        "Read the telemetry passphrase from the running game's profile.\n"
        "Remember this choice on startup. Disconnect turns it off."
    )).grid(sticky="w", pady=(4, 6))
    ttk.Button(box, text="AUTO CONNECT", command=lambda: choose(True)).grid(sticky="ew")
    ttk.Separator(box).grid(sticky="ew", pady=14)
    ttk.Label(box, text="MANUAL PASSPHRASE  |  TURNS OFF AUTO CONNECT", foreground=GREEN).grid(sticky="w")
    entry = tk.Entry(box, show="*", exportselection=False, bg=PANEL,
                     fg=TEXT, insertbackground=GREEN, relief="solid",
                     highlightthickness=1, highlightcolor=GREEN)
    entry.grid(sticky="ew", ipady=5, pady=5)
    hint = ttk.Label(box, text="Session only  |  127.0.0.1:2942  |  Never use your RSI password.")
    hint.grid(sticky="w")
    row = ttk.Frame(box)
    row.grid(sticky="ew", pady=(14, 0))

    def submit(event=None):
        value = entry.get()
        if not valid_passphrase(value):
            hint.configure(text="Enter 1-128 printable ASCII characters.", style="Error.TLabel")
            entry.focus_set()
            return
        choose(False, value)

    def disconnect():
        choose(False, "")

    ttk.Button(row, text="DISCONNECT", command=disconnect).pack(side="left")
    ttk.Button(row, text="CONNECT", command=submit).pack(side="right")
    ttk.Button(row, text="CANCEL", command=win.destroy).pack(side="right", padx=8)
    win.bind("<Escape>", lambda event: win.destroy())
    entry.bind("<Return>", submit)
    win.grab_set()
    entry.focus_set()
    return win


def run_panel(monitor):
    root = tk.Tk()
    style = apply_theme(root)
    root.title("SCEWS v0.13.1 | TACTICAL GREEN")
    icon = ICON
    root.resizable(False, False)
    settings, load_error = load_settings()
    commands, status, keys = SimpleQueue(), SimpleQueue(), SimpleQueue()
    stop = Event()
    tray = None
    tray_actions = SimpleQueue()
    hook = None
    controller = None

    panel = ttk.Frame(root, padding=18)
    panel.grid(sticky="nsew")
    ttk.Label(panel, text="SCEWS  v0.13.1", style="Title.TLabel").grid(sticky="w")
    ttk.Label(panel, text="STARCITIZEN EARLY WARNING SYSTEM", style="Subtitle.TLabel").grid(sticky="w", pady=(0, 10))

    def persist():
        try:
            save_settings(settings)
            settings_status.set("")
        except OSError as error:
            settings_status.set(f"Could not save settings: {error}")

    def change():
        commands.put(("settings", deepcopy(settings)))
        persist()

    enabled = tk.BooleanVar(value=settings["enabled"])

    def toggle_system():
        settings["enabled"] = enabled.get()
        change()

    system = ttk.Frame(panel)
    system.grid(sticky="ew")
    def configure_telemetry():
        # Ignore keyboard shortcuts while typing the game passphrase.
        if hook is not None:
            hook.configure({})

        def remember(automatic):
            settings["auto_telemetry"] = automatic
            persist()

        try:
            dialog = telemetry_dialog(root, commands, settings["auto_telemetry"], remember)
            root.wait_window(dialog)
        finally:
            if hook is not None:
                hook.configure(routes(settings, "keybind"))

    ttk.Button(system, text="TELEMETRY", command=configure_telemetry).pack(side="right")
    ttk.Checkbutton(system, text="MASTER SYSTEM ENABLED", variable=enabled,
                    command=toggle_system).pack(side="left")
    telemetry_status = tk.StringVar(value="Starting audio and telemetry...")
    telemetry_label = ttk.Label(
        panel,
        textvariable=telemetry_status,
        style="Telemetry.TLabel",
        wraplength=380
    )

    telemetry_label.grid(sticky="w", pady=(3, 6))

    def update_telemetry_colour(*args):
        telemetry_label.configure(
            foreground=telemetry_colour(telemetry_status.get())
        )

    telemetry_status.trace_add(
        "write",
        update_telemetry_colour
    )

    update_telemetry_colour()

    ack = ttk.LabelFrame(panel, text=" ACKNOWLEDGE WARNINGS ", padding=9)
    ack.grid(sticky="ew")
    ttk.Button(ack, text="MASTER ACK", style="Ack.TButton", command=lambda: commands.put(("ack", None))).grid(row=0, column=0)
    binding_status = tk.StringVar()
    controller_status = tk.StringVar()
    editor = None
    try:
        import keyboard
        hook = GlobalHotkey(keyboard, routes(settings, "keybind"), keys)
    except Exception as error:
        binding_status.set(f"Global key unavailable: {error}")

    try:
        controller = JoystickInput(pygame, routes(settings, "controller"))
    except pygame.error as error:
        controller_status.set(f"Controller input unavailable: {error}")

    def show_inputs():
        if hook:
            binding_status.set("Key  |  " + settings["keybind"]["label"])
        if controller:
            label = controller.describe(settings["controller"])
            controller_status.set(f"Button  |  {label}  ({len(controller.devices)} connected)")

    def save_inputs():
        show_inputs()
        persist()

    def edit_inputs():
        nonlocal editor
        editor = BindingEditor(root, settings, hook, controller, save_inputs)
        root.wait_window(editor.win)
        editor = None

    show_inputs()
    ttk.Button(ack, text="MAP CONTROLS", command=edit_inputs).grid(row=0, column=1, padx=(10, 0))
    for row, var in enumerate((binding_status, controller_status), 1):
        ttk.Label(ack, textvariable=var, wraplength=365).grid(
            row=row, column=0, columnspan=2, sticky="w", pady=(4, 0))

    warnings = ttk.LabelFrame(panel, text=" WARNING SYSTEMS ", padding=9)
    warnings.grid(sticky="ew", pady=10)
    toggles = {}

    def toggle_warning(key):
        settings["warnings"][key] = toggles[key].get()
        change()

    for column in range(3):
        warnings.columnconfigure(column, weight=1)
    base_count = len(WARNINGS) - len(FLIGHT_TOGGLES)
    for index, (key, label) in enumerate(WARNINGS.items()):
        row, col = divmod(index, 2) if index < base_count else (index - base_count, 2)
        toggles[key] = tk.BooleanVar(value=settings["warnings"][key])
        ttk.Checkbutton(warnings, text=label, variable=toggles[key],
                        command=lambda key=key: toggle_warning(key)).grid(
                            row=row, column=col, sticky="w", padx=(0, 12))

    ttk.Button(warnings, text="MAP TOGGLES", command=edit_inputs).grid(
        row=base_count // 2, column=base_count % 2, sticky="ew")

    def activate(action):
        if action == "ACK":
            commands.put(("ack", None))
        else:
            toggles[action].set(not toggles[action].get())
            toggle_warning(action)

    mixer = ttk.LabelFrame(panel, text=" AUDIO MIXER ", padding=9)
    mixer.grid(sticky="ew")
    from custom_sounds import open_editor
    audio_label = tk.StringVar()

    def show_pack():
        name = settings["voice_pack"]
        audio_label.set("VOICE PACKS & CUSTOM SOUNDS  |  " +
                        (name if len(name) <= 18 else name[:15] + "..."))

    def save_pack():
        show_pack()
        persist()

    show_pack()
    ttk.Button(mixer, textvariable=audio_label,
               command=lambda: open_editor(root, settings, commands, save_pack)).grid(
                   row=5, column=0, columnspan=3, sticky="ew", pady=(6, 0))
    mixer.columnconfigure(1, weight=1)
    percentages = {}

    def volume(key, value):
        level = round(float(value))
        percentages[key].set(f"{level}%")
        settings["volumes"][key] = level / 100
        change()

    for index, (key, value) in enumerate(settings["volumes"].items()):
        if key == "master":
            ttk.Label(mixer, text="MASTER").grid(row=index, column=0, sticky="w")
        else:
            labels = {"voice": "VOICE", "warning": "WARNING TONES", "radar": "RADAR TONE"}
            active = tk.BooleanVar(value=settings["channels"][key])

            def toggle_channel(key=key, active=active):
                settings["channels"][key] = active.get()
                change()

            ttk.Checkbutton(mixer, text=labels[key], variable=active,
                            command=toggle_channel).grid(row=index, column=0, sticky="w")
        slider = ttk.Scale(mixer, from_=0, to=100)
        slider.set(value * 100)
        slider.configure(command=lambda value, key=key: volume(key, value))
        slider.grid(row=index, column=1, sticky="ew", padx=10)
        percentages[key] = tk.StringVar(value=f"{value:.0%}")
        ttk.Label(mixer, textvariable=percentages[key], width=5, foreground=GREEN).grid(row=index, column=2)

    settings_status = tk.StringVar(value=load_error)
    ttk.Label(panel, textvariable=settings_status, style="Error.TLabel", wraplength=380).grid(sticky="w", pady=(6, 0))
    if not load_error:
        persist()
    worker = Thread(target=monitor, args=(deepcopy(settings), commands, stop, status.put))
    worker.start()

    def show_panel():
        root.deiconify()
        root.lift()
        root.focus_force()

    def close_panel():
        if tray is not None and tray.visible:
            root.withdraw()
        else:
            root.destroy()

    root.protocol("WM_DELETE_WINDOW", close_panel)
    if root.tk.call("tk", "windowingsystem") == "win32" and icon.is_file():
        try:
            from PIL import Image
            import pystray

            with Image.open(icon) as image:
                tray_image = image.convert("RGBA")
            tray = pystray.Icon(
                "SCEWS", tray_image, "SCEWS v0.13.1",
                pystray.Menu(
                    pystray.MenuItem("Open control panel", lambda: tray_actions.put("open"), default=True),
                    pystray.MenuItem("MASTER ACK", lambda: commands.put(("ack", None))),
                    pystray.MenuItem("Exit SCEWS", lambda: tray_actions.put("exit")),
                ),
            )
            tray.run_detached()
        except Exception as error:
            settings_status.set(f"System tray unavailable: {error}")

    def poll():
        try:
            while True:
                action = tray_actions.get_nowait()
                if action == "exit":
                    root.destroy()
                    return
                show_panel()
        except Empty:
            pass
        if controller is not None:
            before = tuple(controller.devices)
            last = controller.last_press
            for kind, value in controller.poll():
                if kind == "action":
                    activate(value)
                elif editor:
                    editor.receive("controller", editor.token, value)
            if editor and (last is not controller.last_press or tuple(controller.devices) != before):
                editor.show_input()
            if tuple(controller.devices) != before:
                show_inputs()
                if editor and editor.target:
                    editor.refresh()
        try:
            while True:
                kind, value = keys.get_nowait()
                if kind == "action":
                    activate(value)
                elif editor:
                    editor.receive("keybind", *value)
        except Empty:
            pass
        try:
            while True:
                telemetry_status.set(status.get_nowait())
        except Empty:
            pass
        root.after(15, poll)

    root.after(15, poll)
    try:
        root.mainloop()
    finally:
        stop.set()
        if tray is not None:
            if tray.visible:
                tray.visible = False
            tray.stop()
        if hook is not None:
            hook.close()
        if controller is not None:
            controller.close()
        worker.join()

