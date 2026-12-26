"""Keyboard and joystick assignments for Master ACK and warning toggles."""
import tkinter as tk
from tkinter import ttk

from mfd_theme import AMBER, GREEN, set_window_icon
from flight_calls import FLIGHT_TOGGLES
from settings import WARNINGS, assign, bindings, routes

ACTIONS = {"ACK": "Master ACK", **WARNINGS}


class BindingEditor:
    def __init__(self, root, settings, hook, controller, save):
        self.settings = settings
        self.hook = hook
        self.controller = controller
        self.save = save
        self.target = None
        self.token = None
        self.cells = {}
        win = self.win = tk.Toplevel(root)
        win.title("SCEWS | Warning bindings")
        win.transient(root)
        win.resizable(False, False)
        set_window_icon(win)
        box = ttk.Frame(win, padding=14)
        box.grid()
        tabs = ttk.Notebook(box)
        tabs.grid(sticky="ew", columnspan=5)
        pages = {}
        for flight, title in ((False, "Warnings & ACK"), (True, "Flight & boost")):
            page = pages[flight] = ttk.Frame(tabs, padding=6)
            tabs.add(page, text=title)
            for col, text in ((0, "ACTION"), (1, "KEYBOARD"), (3, "CONTROLLER / MFD")):
                ttk.Label(page, text=text, foreground=GREEN).grid(row=0, column=col, sticky="w")
        tabs.bind("<<NotebookTabChanged>>", lambda event: self.reset() if self.target else None)
        for row, (action, name) in enumerate(ACTIONS.items(), 1):
            page = pages[action in FLIGHT_TOGGLES]
            ttk.Label(page, text=name).grid(row=row, column=0, sticky="w", padx=(0, 12))
            for col, kind, width, device in ((1, "keybind", 16, hook), (3, "controller", 32, controller)):
                target = action, kind
                button = ttk.Button(page, width=width, command=lambda t=target: self.begin(t))
                button.grid(row=row, column=col, pady=1)
                if device is None:
                    button.state(["disabled"])
                clear = None
                if target != ("ACK", "keybind"):
                    clear = ttk.Button(page, text="Clear", width=5,
                                       command=lambda t=target: self.clear(t))
                    clear.grid(row=row, column=col + 1, padx=(3, 9))
                self.cells[target] = button, clear
        self.input_status = ttk.Label(box, foreground=GREEN, wraplength=610)
        self.input_status.grid(row=len(ACTIONS)+1, columnspan=5, sticky="w", pady=(9, 0))
        self.show_input()
        footer = ttk.Frame(box)
        footer.grid(row=len(ACTIONS)+2, columnspan=5, sticky="ew", pady=(10, 0))
        self.hint = ttk.Label(footer, wraplength=470)
        self.hint.pack(side="left")
        self.done = ttk.Button(footer, command=self.dismiss)
        self.done.pack(side="right")
        win.protocol("WM_DELETE_WINDOW", self.close)
        win.bind("<Escape>", lambda event: self.reset() if self.target else None)
        win.bind("<FocusOut>", lambda event: root.after_idle(self.check_focus))
        self.refresh()
        win.grab_set()
        win.focus_set()

    def show_input(self):
        if not self.controller:
            label = "Controller input unavailable"
        else:
            count = len(self.controller.devices)
            last = self.controller.last_press
            label = f"{count} connected  |  "
            label += "Last press  " + self.controller.describe(last) if last else "Tap a button to test input"
        self.input_status.configure(text=label)

    def check_focus(self):
        if self.target and self.win.winfo_exists() and self.win.focus_displayof() is None:
            self.reset()

    def refresh(self, message=None):
        for target, (button, clear) in self.cells.items():
            action, kind = target
            value = bindings(self.settings, action)[kind]
            if target == self.target:
                text = "Press key..." if kind == "keybind" else "Press button..."
            elif not value:
                text = "Unassigned"
            elif kind == "keybind":
                text = value["label"]
            else:
                name = value["name"]
                if len(name) > 18:
                    name = name[:15] + "..."
                text = f"{name} #{value['slot'] + 1} / B{value['button'] + 1}"
            button.configure(text=text)
            if clear is not None:
                clear.state(["!disabled"] if value else ["disabled"])
        self.done.configure(text="Cancel" if self.target else "Done")
        if self.target:
            action, kind = self.target
            prompt = "a key" if kind == "keybind" else "a controller or MFD button"
            if kind == "controller" and not self.controller.devices:
                prompt = "a button after connecting a controller"
            text = f"{ACTIONS[action]}  |  Press {prompt}. Esc cancels."
        else:
            text = "Select a cell to bind. Each press toggles one warning.\nUse inputs that are free in Star Citizen."
        self.hint.configure(text=message or text, foreground=AMBER if message else GREEN)

    def configure_inputs(self):
        if self.hook:
            self.hook.configure({} if self.target else routes(self.settings, "keybind"),
                                self.token if self.target and self.target[1] == "keybind" else None)
        if self.controller:
            self.controller.routes = {} if self.target else routes(self.settings, "controller")
            self.controller.capturing = bool(self.target and self.target[1] == "controller")

    def begin(self, target):
        self.win.focus_set()
        self.target = target
        self.token = object()
        self.configure_inputs()
        self.refresh()

    def reset(self, message=None):
        self.target = self.token = None
        self.configure_inputs()
        self.refresh(message)

    def clear(self, target):
        assign(self.settings, *target, None)
        self.reset()
        self.save()

    def receive(self, kind, token, value):
        # A key can already be queued when capture changes or is cancelled.
        if not self.target or self.target[1] != kind or token is not self.token:
            return
        if value is None:
            self.reset()
            return
        owner = assign(self.settings, *self.target, value)
        if owner:
            self.reset(f"Already used by {ACTIONS[owner]}. Choose another input.")
        else:
            self.reset()
            self.save()

    def dismiss(self):
        if self.target:
            self.reset()
        else:
            self.close()

    def close(self):
        self.reset()
        self.win.destroy()

