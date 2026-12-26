"""Offline voice pack, editor, import and persistence checks."""
from pathlib import Path
from queue import SimpleQueue
from tempfile import TemporaryDirectory
from tkinter import Tk, ttk

import pygame

import audio_engine
import custom_sounds as custom
import voice_packs as packs
from settings import load_settings, save_settings


def check_packs():
    original = packs.DIRECTORY, packs.BESIDE_APP, custom.DIRECTORY, custom.PACKS
    with TemporaryDirectory() as temp:
        root = Path(temp)
        packs.DIRECTORY = custom.PACKS = root / "user" / "VoicePacks"
        packs.BESIDE_APP = root / "portable" / "VoicePacks"
        custom.DIRECTORY = root / "user" / "CustomSounds"
        try:
            run_case(root)
        finally:
            pygame.mixer.quit()
            packs.DIRECTORY, packs.BESIDE_APP, custom.DIRECTORY, custom.PACKS = original


def run_case(root):
    settings_path = root / "settings.json"
    settings_path.write_text('{"volumes": {"master": 0.42}}')
    prefs, error = load_settings(settings_path)
    assert not error and prefs["voice_pack"] == "Vesper"
    guide = packs.GUIDE.read_text(encoding="utf-8")
    assert all(name + ".wav" in guide for name in packs.NAMES.values())
    audio = audio_engine.AudioEngine()
    original = {key: sound.get_raw() for key, sound in audio.v.items()}
    tones = audio.b.copy()
    radio = packs.load_pack("RadioMale")
    assert set(radio.clips) == set(packs.NAMES) - set(packs.FLIGHT_VOICES) and not radio.issues
    assert len(packs.NAMES) == 21 and len(packs.LEVELS) == 13
    assert all(clip.get_raw() != original[key] for key, clip in radio.clips.items())
    wav = radio.files["MISSILE"].read_bytes()
    mp3 = (packs.ASSETS / "Voices" / "BingoFuel.mp3").read_bytes()
    source = root / "Deutsch \u00dc"
    source.mkdir()
    (source / "MissileFlareFlare.WAV").write_bytes(wav)
    (source / "Missile_Flare-Flare!.mp3").write_bytes(mp3)
    (source / "Pull up!.WAV").write_bytes(b"broken audio")
    (source / "PullUp.mp3").write_bytes(mp3)
    (source / "ShieldsLow.mp3").write_bytes(b"")
    (source / "10.mp3").write_bytes(mp3)
    (source / "Other.txt").write_text("skip")
    added = packs.import_pack(source)
    assert len(added.issues) == 4
    assert set(p.name for p in (packs.DIRECTORY / source.name).iterdir()) == {
        "MissileFlareFlare.wav", "PullUp.mp3"}
    try:
        packs.import_pack(source)
    except ValueError:
        pass
    else:
        raise AssertionError("Overwrote existing pack")
    other = packs.BESIDE_APP / "Mixed"
    other.mkdir(parents=True)
    for name in packs.NAMES.values():
        (other / (name + ".MP3")).write_bytes(mp3)
    assert len(packs.load_pack("Mixed").clips) == len(packs.NAMES)
    assert not packs.load_pack("../Mixed").clips
    selected = packs.load_pack(source.name)
    assert set(selected.clips) == {"MISSILE", "PULL"}
    assert selected.clips["MISSILE"].get_raw() == radio.clips["MISSILE"].get_raw()
    assert selected.clips["PULL"].get_raw() == original["FUEL"]
    assert packs.default_voice(selected, "SH_LOW").get_raw() == original["SH_LOW"]
    override = custom.clip_path("Voice", "MISSILE")
    custom.save_clip(override, mp3)
    commands = SimpleQueue()

    def apply():
        while not commands.empty():
            kind, value = commands.get_nowait()
            if kind == "pack":
                for key, sound in value.items():
                    audio.replace_sound("Voice", key, sound)
            else:
                assert kind == "sound"
                audio.replace_sound(*value)

    import mfd_theme
    window = Tk()
    window.withdraw()
    try:
        mfd_theme.apply_theme(window)
        custom.open_editor(window, prefs, commands, lambda: save_settings(prefs, settings_path))
        dialog = window.winfo_children()[0]
        box = dialog.winfo_children()[0]
        controls = [w for row in box.winfo_children() for w in row.winfo_children()]
        selector = next(w for w in controls if isinstance(w, ttk.Combobox))
        buttons = {w.cget("text"): w for w in controls if isinstance(w, ttk.Button)}
        assert "RadioMale" in selector.cget("values")
        selector.set("RadioMale")
        selector.event_generate("<<ComboboxSelected>>")
        apply()
        assert prefs["voice_pack"] == "RadioMale"
        assert audio.v["MISSILE"].get_raw() == original["FUEL"]
        assert audio.v["PULL"].get_raw() == radio.clips["PULL"].get_raw()
        assert audio.v["RED"].get_length() >= 1
        assert audio.b == tones
        assert all(audio.v[k].get_raw() == original[k] for k in packs.FLIGHT_VOICES)
        assert all(audio.v[str(n)].get_raw() == original[str(n)] for n in packs.LEVELS)
        audio.warning("PULL")
        assert audio.voice.get_busy()
        selector.set(source.name)
        selector.event_generate("<<ComboboxSelected>>")
        apply()
        assert audio.voice.get_busy() and audio.v["PULL"].get_raw() == original["FUEL"]
        audio.stop_all()
        audio.shutdown()
        restored, error = load_settings(settings_path)
        assert not error and restored["voice_pack"] == source.name
        assert restored["volumes"]["master"] == .42
        audio = audio_engine.AudioEngine(restored["voice_pack"])
        assert audio.v["MISSILE"].get_raw() == original["FUEL"]
        buttons["Preview"].invoke()
        assert pygame.mixer.Channel(7).get_busy()
        buttons["Clear override"].invoke()
        apply()
        assert not override.exists()
        assert audio.v["MISSILE"].get_raw() == radio.clips["MISSILE"].get_raw()
        assert audio.v["PULL"].get_raw() == original["FUEL"]
        installed = packs.DIRECTORY / source.name
        installed.rename(root / "removed")
        buttons["Refresh"].invoke()
        apply()
        assert audio.v["MISSILE"].get_raw() == original["MISSILE"]
        assert prefs["voice_pack"] == source.name
        (root / "removed").rename(installed)
        buttons["Refresh"].invoke()
        apply()
        assert audio.v["MISSILE"].get_raw() == radio.clips["MISSILE"].get_raw()
    finally:
        window.destroy()
        audio.shutdown()
