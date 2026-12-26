"""User audio clips stored independently from bundled assets."""
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
import pygame
from settings import mixer_levels, SETTINGS_PATH, WARNINGS
from voice_packs import (ASSETS, VOICES, DIRECTORY as PACKS, GUIDE, NAMES,
                         default_voice, discover, import_pack, load_pack, read_clip)

DIRECTORY = SETTINGS_PATH.parent / "CustomSounds"
LABELS = {**WARNINGS, "COUPLED": "Coupled", "DECOUPLED": "Decoupled",
          "LIMITER_ON": "Speed limiter on", "LIMITER_OFF": "Speed limiter off",
          "EMPTY_FLARES": "Flares empty", "EMPTY_NOISE": "Noise empty",
          "FLARES": "Low flares", "NOISE": "Low noise decoys",
          "TARGET": "Target lock (offline test only)"}


def clip_path(kind, key):
    return DIRECTORY / f"{kind}_{key}.clip"


def save_clip(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        pending = Path(tmp.name)
        try:
            tmp.write(data)
            tmp.close()
            pending.replace(path)
        finally:
            tmp.close()
            pending.unlink(missing_ok=True)


def load_clip(kind, key, default):
    path = clip_path(kind, key)
    try:
        return read_clip(path)[1]
    except FileNotFoundError:
        pass
    except (OSError, ValueError, pygame.error) as error:
        print("Using default for", path, error)
    return default()



def pack_sounds(pack):
    # Decode before queueing a switch so disk I/O cannot delay telemetry.
    return {key: load_clip("Voice", key, lambda: default_voice(pack, key))
            for key in NAMES}


def open_editor(root, settings, commands, persist):
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from audio_engine import TONES
    from mfd_theme import set_window_icon, GREEN

    win = tk.Toplevel(root)
    set_window_icon(win)
    win.title("SCEWS | Voice packs & custom sounds")
    win.transient(root)
    win.resizable(False, False)
    win.grab_set()
    box = ttk.Frame(win, padding=16)
    box.pack(fill="both", expand=True)
    ttk.Label(box, text="VOICE PACK / LANGUAGE", foreground=GREEN).pack(anchor="w")
    row = ttk.Frame(box)
    row.pack(fill="x", pady=(6, 0))
    selector = ttk.Combobox(row, state="readonly", width=34)
    selector.pack(side="left", fill="x", expand=True)
    summary = tk.StringVar()
    ttk.Label(box, textvariable=summary, wraplength=460).pack(anchor="w", pady=6)
    tools = ttk.Frame(box)
    tools.pack(fill="x")
    ttk.Label(box, text="Drop one folder per language into VoicePacks, then refresh.\n"
              "Missing lines use Vesper. Altitude and tones stay the same.",
              style="Subtitle.TLabel").pack(anchor="w", pady=(8, 0))
    ttk.Separator(box).pack(fill="x", pady=14)
    ttk.Label(box, text="INDIVIDUAL SOUND", foreground=GREEN).pack(anchor="w")
    slots = {}
    for kind, keys in (("Voice", [*NAMES, *(k for k in VOICES if k.isdigit())]),
                       ("Tone", TONES)):
        for key in keys:
            if key != "TARGET":
                slots[f"{kind}  |  {LABELS.get(key, 'Altitude ' + key)}"] = (kind, key)
    picker = ttk.Combobox(box, values=list(slots), state="readonly", width=44)
    picker.pack(fill="x", pady=(6, 0))
    picker.current(0)
    info = tk.StringVar()
    ttk.Label(box, textvariable=info, wraplength=460).pack(anchor="w", pady=6)
    actions = ttk.Frame(box)
    actions.pack(fill="x")
    pack = None
    channel = None

    def stop():
        if channel is not None and pygame.mixer.get_init():
            channel.stop()

    def refresh(event=None):
        stop()
        kind, key = slots[picker.get()]
        custom = clip_path(kind, key).is_file()
        if kind == "Tone":
            label = "Standard tone"
        elif key in pack.files:
            label = f"{pack.name} / {pack.files[key].name}"
        else:
            label = "Vesper / " + VOICES[key]
        info.set(("Custom override  |  Replaces " if custom else "Source  |  ") + label)
        reset.configure(state="normal" if custom else "disabled")

    def switch(event=None):
        nonlocal pack
        stop()
        selector.configure(values=list(discover()))
        try:
            candidate = load_pack(selector.get() or settings["voice_pack"])
            sounds = pack_sounds(candidate)
        except (OSError, ValueError, pygame.error) as error:
            selector.set(settings["voice_pack"])
            messagebox.showerror("Voice pack unavailable", str(error), parent=win)
            return
        pack = candidate
        selector.set(pack.name)
        if pack.name == "Vesper":
            summary.set(f"{len(NAMES)} original warnings")
        else:
            count = len(pack.clips)
            text = f"{count}/{len(NAMES)} warnings loaded"
            if count < len(NAMES):
                text += f"  |  {len(NAMES) - count} use Vesper"
            if pack.issues:
                text += "\n" + pack.issues[0]
                if len(pack.issues) > 1:
                    text += f" (+{len(pack.issues)-1} more)"
            summary.set(text)
        # Reopening the editor also picks up files changed on disk.
        commands.put(("pack", sounds))
        if settings["voice_pack"] != pack.name:
            settings["voice_pack"] = pack.name
            persist()
        refresh()

    def install():
        folder = filedialog.askdirectory(parent=win, mustexist=True,
                                         title="Choose a folder of WAV or MP3 warnings")
        if not folder:
            return
        try:
            added = import_pack(Path(folder))
        except (OSError, ValueError, pygame.error) as error:
            messagebox.showerror("Cannot import folder", str(error), parent=win)
            return
        selector.set(added.name)
        switch()
        if added.issues:
            messagebox.showinfo("Skipped files", "\n".join(added.issues[:12]), parent=win)

    def show(path):
        try:
            if path == PACKS:
                path.mkdir(parents=True, exist_ok=True)
            os.startfile(str(path))
        except OSError as error:
            messagebox.showerror("Cannot open", str(error), parent=win)

    def action(mode):
        nonlocal channel
        kind, key = slots[picker.get()]
        path = clip_path(kind, key)

        def default():
            if kind == "Voice":
                return default_voice(pack, key)
            return pygame.mixer.Sound(str(ASSETS / "warning Beeps" / f"SCEWS_{TONES[key]}.wav"))

        try:
            if not pygame.mixer.get_init():
                raise ValueError("Audio is unavailable. Check the main panel.")
            if mode == "reset":
                sound = default()
                path.unlink(missing_ok=True)
                commands.put(("sound", (kind, key, sound)))
                refresh()
                return
            if mode == "choose":
                filename = filedialog.askopenfilename(parent=win, filetypes=[("Audio", "*.mp3 *.wav")])
                if not filename:
                    return
                source = Path(filename)
                if source.suffix.lower() not in (".wav", ".mp3"):
                    raise ValueError("Choose an MP3 or WAV.")
                data, sound = read_clip(source)
            else:
                sound = load_clip(kind, key, default)
            channel = pygame.mixer.Channel(7)
            group = "voice" if kind == "Voice" else ("radar" if key == "LOCK" else "warning")
            volumes = mixer_levels(settings)
            channel.set_volume(volumes["master"] * volumes[group])
            channel.play(sound)
            if mode == "choose" and messagebox.askyesno(
                    "Assign sound", f"Use {source.name} for {picker.get()} across all packs?", parent=win):
                save_clip(path, data)
                commands.put(("sound", (kind, key, sound)))
                refresh()
        except (OSError, ValueError, pygame.error) as exc:
            messagebox.showerror("Sound unavailable", str(exc), parent=win)

    ttk.Button(row, text="Refresh", command=switch).pack(side="left", padx=(8, 0))
    for title, command in (("Import folder", install), ("Open VoicePacks", lambda: show(PACKS)),
                           ("Filename guide", lambda: show(GUIDE))):
        ttk.Button(tools, text=title, command=command).pack(side="left", padx=(0, 6))
    for title, mode in (("Preview", "preview"), ("Upload MP3 / WAV", "choose"), ("Clear override", "reset")):
        reset = ttk.Button(actions, text=title, command=lambda m=mode: action(m))
        reset.pack(side="left", padx=(0, 6))
    ttk.Label(box, text="Overrides follow you across packs. Clear one to hear the\n"
              "selected pack again. Changes save automatically.",
              style="Subtitle.TLabel").pack(anchor="w", pady=(8, 0))
    ttk.Button(box, text="Close", command=win.destroy).pack(anchor="e", pady=(12, 0))
    win.bind("<Destroy>", lambda e: stop() if e.widget == win else None)
    win.bind("<Escape>", lambda e: win.destroy())
    picker.bind("<<ComboboxSelected>>", refresh)
    selector.bind("<<ComboboxSelected>>", switch)
    if not pygame.mixer.get_init():
        win.destroy()
        messagebox.showerror("Audio unavailable", "Wait for audio to start, then try again.", parent=root)
        return
    switch()

