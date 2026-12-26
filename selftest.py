"""Offline regression checks for settings, global binding and telemetry episodes."""
from pathlib import Path
from queue import SimpleQueue
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import main
from audio_engine import ASSETS, TONES, VOICES, AudioEngine
from hotkey import GlobalHotkey
from joystick_input import JoystickInput
from settings import WARNINGS, assign, load_settings, routes, save_settings


def check_settings():
    with TemporaryDirectory() as folder:
        path = Path(folder) / "settings.json"
        settings, error = load_settings(path)
        assert not error
        assert settings["auto_telemetry"] is False
        settings["auto_telemetry"] = True
        assert settings["keybind"]["label"] == "8"
        settings["keybind"] = dict(scan_code=65, keypad=False, label="f7")
        settings["warnings"]["LOCK"] = False
        assert {k for k, v in settings["warnings"].items() if not v} == {"LOCK", "SINK", "ALTITUDE", "FUEL"}
        assert settings["volumes"] == dict(master=.6, voice=.3, warning=.3, radar=.3)
        settings["warnings"].update(SINK=True, ALTITUDE=True, FUEL=True)
        settings["enabled"] = False
        settings["volumes"].update(master=.87, voice=0, warning=.7, radar=1)
        save_settings(settings, path)
        assert load_settings(path) == (settings, "")
        path.write_text('{"warnings": {"LOCK": false}, "volumes": {"voice": "bad"}}')
        partial, error = load_settings(path)
        assert not error and not partial["warnings"]["LOCK"] and partial["volumes"]["voice"] == .3
        path.write_text("{")
        assert load_settings(path)[1]


def check_hotkey():
    keyboard, events = Mock(), SimpleQueue()
    settings, _ = load_settings(Path("unused-selftest-settings.json"))
    hook = GlobalHotkey(keyboard, routes(settings, "keybind"), events)
    keyboard.hook.assert_called_once_with(hook.handle, suppress=False)

    def key(scan, name, keypad=False, event_type="down"):
        hook.handle(NS(scan_code=scan, name=name, is_keypad=keypad, event_type=event_type))

    key(9, "8", True)
    assert events.empty()
    key(9, "8")
    key(9, "8")
    assert events.get_nowait() == ("action", "ACK") and events.empty()
    key(9, "8", event_type="up")
    token = object()
    hook.configure({}, token)
    key(1, "esc")
    assert events.get_nowait() == ("binding", (token, None))
    hook.configure({}, token)
    key(65, "f7")
    value = dict(scan_code=65, keypad=False, label="f7")
    assert events.get_nowait() == ("binding", (token, value))
    assert not assign(settings, "ACK", "keybind", value)
    hook.configure(routes(settings, "keybind"))
    key(65, "f7")
    assert events.empty()
    key(65, "f7", event_type="up")
    key(65, "f7")
    assert events.get_nowait() == ("action", "ACK")
    for i, action in enumerate(WARNINGS, 20):
        assert not assign(settings, action, "keybind", dict(scan_code=i, keypad=False, label=str(i)))
        assert not assign(settings, action, "controller", dict(guid="g", name="MFD", slot=0, button=i))
    assert assign(settings, "RED", "keybind", dict(value, label="other")) == "ACK"
    assert assign(settings, "ACK", "controller", settings["warning_bindings"]["RED"]["controller"]) == "RED"
    hook.configure(routes(settings, "keybind"))
    for i, action in enumerate(WARNINGS, 20):
        key(i, str(i))
        key(i, str(i))
        assert events.get_nowait() == ("action", action) and events.empty()
        key(i, str(i), event_type="up")
    hook.close()
    keyboard.unhook.assert_called_once_with(keyboard.hook.return_value)
    with TemporaryDirectory() as folder:
        path = Path(folder) / "settings.json"
        save_settings(settings, path)
        assert load_settings(path) == (settings, "")
        path.write_text('{"warnings":{"ALTITUDE":true},"warning_bindings":{"RED":{"keybind":'
                        '{"scan_code":9,"keypad":false,"label":"ack"}},"LOCK":{"controller":5}}}')
        restored, error = load_settings(path)
        assert not error and restored["warnings"]["ALTITUDE"]
        assert routes(restored, "keybind") == {(9, False): "ACK"}
        assert not routes(restored, "controller")


@patch("joystick_input.windows_buttons", return_value={})
def check_buttons(_native):
    p = Mock()
    p.JOYBUTTONDOWN, p.JOYBUTTONUP, p.JOYDEVICEADDED, p.JOYDEVICEREMOVED = range(4)
    p.joystick.get_count.return_value = 0
    pad = JoystickInput(p, {})
    states = {0: set(), 1: set()}
    def device(n):
        return NS(get_numbuttons=lambda: 44, get_button=lambda b: b in states[n], quit=lambda: None)
    pad.devices = {n: (device(n), "g", "MFD", n) for n in (0, 1)}

    def press(instance, kind=0, button=2):
        return NS(instance_id=instance, type=kind, button=button)

    pad.capturing = True
    p.event.get.return_value = [press(0), press(0)]
    assert list(pad.poll()) == [("binding", dict(guid="g", name="MFD", slot=0, button=2))]
    pad.routes = {("g", "MFD", 0, 2): "ALTITUDE", ("g", "MFD", 1, 2): "YELLOW"}
    p.event.get.return_value = [press(0), press(1), press(1), press(0, 1), press(0)]
    assert list(pad.poll()) == [("action", "YELLOW"), ("action", "ALTITUDE")]
    p.event.get.return_value = [press(0, 3), press(0)]
    assert not list(pad.poll()) and (0, 2) not in pad.down
    pad.routes = {("g", "MFD", 1, i): action for i, action in enumerate(WARNINGS, 3)}
    p.event.get.return_value = [press(1, button=i) for i in range(3, 3+len(WARNINGS))]
    assert list(pad.poll()) == [("action", name) for name in WARNINGS]
    p.event.get.return_value = []
    assert not list(pad.poll())
    # Physical button polling without SDL events, including buttons above 32.
    p.event.get.return_value = []
    pad.routes = {("g", "MFD", 1, 14): "YELLOW", ("g", "MFD", 1, 40): "RED"}
    mask = 1 << 14
    pad.native = {1: lambda: mask}
    pad.capturing = True
    assert list(pad.poll()) == [("binding", dict(guid="g", name="MFD", slot=1, button=14))]
    assert not list(pad.poll())
    mask = 0
    assert not list(pad.poll())
    states[1] = {14, 40}
    mask = 1 << 14
    p.event.get.return_value = [press(1, button=14)]
    assert list(pad.poll()) == [("action", "YELLOW"), ("action", "RED")]
    assert not list(pad.poll())
    p.event.get.return_value = []
    states[1].clear()
    assert not list(pad.poll())
    mask = 0
    assert not list(pad.poll())
    pad.ready_at[1] = float("inf")
    mask = 1 << 14
    assert not list(pad.poll())
    pad.ready_at[1] = 0
    assert not list(pad.poll())
    mask = 0
    assert not list(pad.poll())
    mask = 1 << 14
    assert list(pad.poll()) == [("action", "YELLOW")]
    pad.close()


class Channel:
    def __init__(self):
        self.sound = None
        self.gain = None

    def stop(self):
        self.sound = None

    def get_busy(self):
        return self.sound is not None

    def play(self, sound, loops=0):
        self.sound = sound

    def set_volume(self, gain):
        self.gain = gain


def check_telemetry():
    audio = AudioEngine.__new__(AudioEngine)
    audio.v = {key: key for key in (*VOICES, "TERRAIN")}
    audio.b = {key: key for key in TONES}
    audio.voice, audio.tone, audio.radar = Channel(), Channel(), Channel()
    audio.mode_channels = {"COUPLING": Channel(), "LIMITER": Channel()}
    audio.terrain_parts, audio.terrain_gains = (), ()
    settings, _ = load_settings(Path("unused-selftest-settings.json"))
    settings["warnings"]["ALTITUDE"] = True
    processor = main.TelemetryProcessor(audio, settings)
    instruments = NS(radar_altitude=550, vertical_speed_indicator=-5, hydrogen_fuel=.9)
    annunciators = NS(prox=1, misl=1)
    flight = NS(instruments=instruments, state=NS(is_landed=False))
    ship = NS(name="Test", class_name="Simulator", annunciators=annunciators, flight=flight)
    flares = NS(type=1, amount=96)
    telem = NS(vehicle=NS(state=ship), weapons=NS(countermeasures=[flares]))
    main.read = lambda obj, key: getattr(obj, key, None)
    clock = 100.
    main.time = NS(monotonic=lambda: clock)

    def step(dt=.1):
        nonlocal clock
        clock += dt
        processor.process(telem)

    settings["warnings"]["FUEL"] = True
    processor.apply_settings(settings)
    def fuel(power, amount):
        ship.power = NS(engines=power) if power is not None else None
        instruments.hydrogen_fuel = amount
        step()
    for power, amount in [(False, 0), (False, .08), (None, .12), (True, None),
                          (True, float("nan")), (True, -1), (True, 1.1), (True, 0)]:
        for _ in range(8):
            fuel(power, amount)
            assert "FUEL" not in processor.pending and not audio.voice.sound
    fuel(True, .12)
    fuel(False, 0)
    assert not audio.voice.sound
    for _ in range(8):
        fuel(True, .20)
    assert audio.voice.sound == "FUEL"
    fuel(False, .12)
    assert not audio.voice.sound
    audio.voice.sound = "OTHER"
    for _ in range(8):
        fuel(True, .15)
    assert processor.pending.get("FUEL") == "FUEL"
    fuel(False, 0)
    assert audio.voice.sound == "OTHER" and "FUEL" not in processor.pending
    audio.voice.stop()
    for _ in range(8):
        fuel(True, .12)
    assert audio.voice.sound == "FUEL"
    audio.voice.stop()
    for _ in range(8):
        fuel(True, .21)
        fuel(True, .19)
        assert not audio.voice.sound
    fuel(True, .22)
    for _ in range(8):
        fuel(True, .18)
    assert audio.voice.sound == "FUEL"
    fuel(True, .9)
    assert not audio.voice.sound
    step()
    instruments.radar_altitude = 395
    step()
    assert audio.voice.sound == "400"
    settings["warnings"]["ALTITUDE"] = False
    processor.apply_settings(settings)
    assert not audio.voice.sound
    annunciators.prox, annunciators.misl = 3, 6
    step()
    assert audio.tone.sound == "YELLOW" and audio.radar.sound == "LOCK"
    settings["warnings"]["YELLOW"] = False
    processor.apply_settings(settings)
    step()
    assert not audio.tone.sound and audio.radar.sound == "LOCK"
    settings["warnings"]["YELLOW"] = True
    processor.apply_settings(settings)
    step()
    assert audio.tone.sound == "YELLOW" and audio.radar.sound == "LOCK"
    processor.acknowledge()
    assert not audio.voice.sound and not audio.tone.sound and not audio.radar.sound
    step()
    assert not audio.tone.sound and not audio.radar.sound
    annunciators.prox = 5
    step()
    assert audio.tone.sound == "RED" and audio.voice.sound == "RED"
    instruments.radar_altitude, instruments.vertical_speed_indicator = 180, -55
    step()
    assert audio.voice.sound == "TERRAIN"
    annunciators.misl = 5
    step()
    assert audio.tone.sound == "MISSILE" and audio.voice.sound == "MISSILE"
    processor.acknowledge()
    step()
    assert not audio.tone.sound and not audio.voice.sound
    annunciators.misl = 1
    step()
    annunciators.misl = 5
    step()
    assert audio.tone.sound == "MISSILE" and audio.voice.sound == "MISSILE"
    settings["warnings"]["MISSILE"] = False
    processor.apply_settings(settings)
    assert not audio.tone.sound and not audio.voice.sound
    annunciators.misl, annunciators.prox = 6, 1
    instruments.vertical_speed_indicator = -5
    step()
    assert audio.radar.sound == "LOCK"
    step(.6)
    step(.6)
    flares.amount = 10
    step()
    assert audio.voice.sound == "FLARES"
    processor.acknowledge()
    step()
    assert not audio.voice.sound
    flares.amount = 0
    step()
    assert audio.voice.sound == "EMPTY_FLARES"
    settings["volumes"].update(master=.5, voice=.6, warning=.4, radar=.2)
    processor.apply_settings(settings)
    assert (audio.voice.gain, audio.tone.gain, audio.radar.gain) == (.3, .2, .1)
    assert all(channel.gain == .3 for channel in audio.mode_channels.values())
    settings["enabled"] = False
    processor.apply_settings(settings)
    step()
    assert not audio.voice.sound and not audio.tone.sound and not audio.radar.sound
    settings["enabled"] = True
    processor.apply_settings(settings)
    step()
    assert audio.radar.sound == "LOCK"


if __name__ == "__main__":
    for key, name in VOICES.items():
        path = ASSETS / "Voices" / name
        assert path.is_file() or (key == "MISSILE" and path.with_name("Missile.wav").is_file()), path
    for name in TONES.values():
        path = ASSETS / "warning Beeps" / f"SCEWS_{name}.wav"
        assert path.is_file(), path
    check_settings()
    check_hotkey()
    check_buttons()
    import joystick_input
    if joystick_input.sys.platform == "win32":
        with patch("joystick_input.ctypes.WinDLL") as dll:
            dll.return_value.joyGetNumDevs.return_value = 1
            dll.return_value.joyGetDevCapsW.side_effect = OSError("WinMM unavailable")
            assert joystick_input.windows_buttons({0: (None, "0300" + "0"*28, "MFD", 0)}) == {}
            dll.return_value.joyGetDevCapsW.assert_called_once()
    check_telemetry()
    print("Settings, binding and warning episode checks passed.")

