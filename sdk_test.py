"""Offline checks using CIG messages and a temporary loopback test service."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import game_profile
from queue import SimpleQueue, Empty
from threading import Event, Thread
import time

import grpc
from google.protobuf.message_factory import GetMessageClass

import telemetry_decoder as sdk
from settings import load_settings
from shield_test import check_shields
from gear_test import check_gear
from flight_test import check_flight


def check_connection(app):
    method = sdk.load_schema()
    assert method.full_name == "sc.game.telemetry.v1.GameTelemetryService.TelemetryStream"
    assert method.input_type.name == "TelemetryStreamRequest"
    Frame = GetMessageClass(method.output_type)
    assert Frame.DESCRIPTOR.name == "TelemetryStreamResponse"
    for bad in ("", " ", "abc\n", "a" * 129, "é"):
        assert not sdk.valid_passphrase(bad)
    assert sdk.valid_passphrase("a" * 128)

    received = []
    release = Event()
    first_frame = Event()
    def stream(request, context):
        assert request == b""
        token = dict(context.invocation_metadata()).get("authorization")
        received.append(token)
        if token == "Bearer test-throttled":
            context.abort(grpc.StatusCode.RESOURCE_EXHAUSTED, "blocked")
        if token == "Bearer test-unavailable":
            context.abort(grpc.StatusCode.UNAVAILABLE, "offline")
        if token not in ("Bearer test-valid", "Bearer test-stale", "Bearer test-silent"):
            context.abort(grpc.StatusCode.UNAUTHENTICATED, "test-invalid")
        if token == "Bearer test-silent":
            while context.is_active() and not first_frame.wait(.02):
                pass
            if not context.is_active():
                return
        frame = Frame()
        frame.header.sequence = 1
        yield frame.SerializeToString()
        ship = frame.vehicle.state
        ship.class_name = "Simulator"
        ship.power.powerplants = ship.power.shield_generators = ship.power.shield_emitters = True
        ship.shields.level = .75
        ship.annunciators.misl = 5
        frame.header.sequence = 2
        while context.is_active():
            yield frame.SerializeToString()
            if token in ("Bearer test-valid", "Bearer test-silent"):
                frame.header.sequence += 1
                if release.is_set():
                    context.abort(grpc.StatusCode.UNAUTHENTICATED, "replaced")
            time.sleep(.025)

    commands, statuses = SimpleQueue(), SimpleQueue()
    # This fixture is the only game profile used for offline authentication.
    fixture = TemporaryDirectory()
    image = Path(fixture.name) / "Bin64/StarCitizen.exe"
    profile = image.parent.parent / "USER/Client/0/Profiles/default/attributes.xml"
    profile.parent.mkdir(parents=True)
    def write_profile(value):
        profile.write_text(f'<Attributes><Attr name="GameTelemetryPassphrase" value="{value}"/></Attributes>')

    assert game_profile.profile_passphrase(image) is None
    for invalid in ("<Attributes>", "<Attributes/>", '<Attributes><Attr name="SomethingElse" value="ignore"/></Attributes>'):
        profile.write_text(invalid)
        assert game_profile.profile_passphrase(image) is None
    write_profile("test-invalid")
    assert game_profile.profile_passphrase(image.with_name("another.exe")) is None
    assert game_profile.profile_passphrase(image) == "test-invalid"
    stop = Event()
    def wait_for(text):
        until = time.monotonic() + 6
        seen = []
        while time.monotonic() < until:
            try:
                status = statuses.get(timeout=.1)
            except Empty:
                continue
            seen.append(status)
            if text in status:
                return status
        raise AssertionError((text, seen))

    original = sdk.ENDPOINT, app.TELEMETRY_TIMEOUT, app.RECONNECT_DELAY, app.FIRST_FRAME_TIMEOUT
    with ThreadPoolExecutor(max_workers=3) as pool:
        server = grpc.server(pool)
        server.add_generic_rpc_handlers((grpc.method_handlers_generic_handler(
            "sc.game.telemetry.v1.GameTelemetryService",
            {"TelemetryStream": grpc.unary_stream_rpc_method_handler(stream)}),))
        port = server.add_insecure_port("127.0.0.1:0")
        assert port > 0
        sdk.ENDPOINT = f"127.0.0.1:{port}"
        app.TELEMETRY_TIMEOUT, app.RECONNECT_DELAY, app.FIRST_FRAME_TIMEOUT = .45, .3, 1.6
        settings, _ = load_settings(Path("unused-selftest-settings.json"))
        server.start()
        assert game_profile.listener_image(port) == Path(sys.executable)
        original_listener = game_profile.listener_image
        game_profile.listener_image = lambda: image
        worker = Thread(target=app.monitor, args=(settings, commands, stop, statuses.put), daemon=True)
        worker.start()
        try:
            wait_for("Open Telemetry")
            assert not received
            commands.put(("session", "test-invalid"))
            wait_for("rejected")
            time.sleep(.5)
            assert received == ["Bearer test-invalid"]
            for key, expected in (("throttled","Rate limited"), ("unavailable","Waiting for Star Citizen"),
                                  ("silent","Waiting for first frame")):
                commands.put(("session", "test-" + key))
                wait_for(expected)
            # A later first frame starts monitoring on the SAME subscription.
            time.sleep(.5)
            first_frame.set()
            wait_for("Monitoring")
            assert received.count("Bearer test-silent") == 1
            first_frame.clear()
            commands.put(("session", "test-silent"))
            wait_for("Waiting for first frame")
            commands.put(("session", ""))
            wait_for("Disconnected")
            commands.put(("session", "test-silent"))
            wait_for("retrying subscription")
            commands.put(("session", "test-stale"))
            wait_for("interrupted")
            # A frozen stream should retry automatically without user input.
            wait_for("standby")
            wait_for("Monitoring")
            commands.put(("session", "test-valid"))
            wait_for("standby")
            assert "75.0%" in wait_for("Monitoring")
            commands.put(("session", ""))
            wait_for("Disconnected")
            commands.put(("session", "test-valid"))
            wait_for("Monitoring")
            release.set()
            wait_for("rejected")
            count = len(received)
            time.sleep(.5)
            assert len(received) == count
            release.clear()
            commands.put(("auto", None))
            wait_for("rejected")
            time.sleep(.7)
            assert len(received) == count + 1, "retried rejected profile value"
            write_profile("test-valid")
            wait_for("Monitoring")
            assert received[-1] == "Bearer test-valid"
            commands.put(("session", ""))
            wait_for("Disconnected")
            count = len(received)
            time.sleep(.5)
            assert len(received) == count
        finally:
            stop.set()
            worker.join(3)
            server.stop(0).wait(2)
            game_profile.listener_image = original_listener
            fixture.cleanup()
            sdk.ENDPOINT, app.TELEMETRY_TIMEOUT, app.RECONNECT_DELAY, app.FIRST_FRAME_TIMEOUT = original
        assert not worker.is_alive()


def check_bindings(root):
    from binding_editor import BindingEditor
    from settings import WARNINGS, routes
    from types import SimpleNamespace

    settings, _ = load_settings(Path("unused-selftest-settings.json"))
    saves = []
    class Hook:
        def configure(self, mapping, capture=None):
            self.mapping, self.capture = mapping, capture

    hook = Hook()
    controller = SimpleNamespace(devices={0: "MFD"}, last_press=None)
    editor = BindingEditor(root, settings, hook, controller, lambda: saves.append(True))
    try:
        for i, action in enumerate(WARNINGS, 20):
            editor.cells[action, "keybind"][0].invoke()
            assert hook.capture is not None and not hook.mapping
            editor.receive("keybind", hook.capture, dict(scan_code=i, keypad=False, label=str(i)))
            assert hook.mapping[i, False] == action
            editor.cells[action, "controller"][0].invoke()
            assert controller.capturing and not controller.routes
            editor.receive("controller", editor.token, dict(guid="g", name="MFD", slot=0, button=i))
            assert controller.routes["g", "MFD", 0, i] == action
        assert len(saves) == len(WARNINGS) * 2
        editor.begin(("RED", "keybind"))
        stale = hook.capture
        editor.dismiss()
        editor.begin(("YELLOW", "keybind"))
        editor.receive("keybind", stale, dict(scan_code=70, keypad=False, label="stale"))
        assert editor.target == ("YELLOW", "keybind")
        editor.receive("keybind", hook.capture, settings["keybind"])
        assert "Master ACK" in editor.hint.cget("text")
        assert "YELLOW" in hook.mapping.values()
        for kind in ("keybind", "controller"):
            editor.cells["YELLOW", kind][1].invoke()
            assert "YELLOW" not in routes(settings, kind).values()
        editor.begin(("ACK", "controller"))
    finally:
        editor.close()
    assert not controller.capturing and hook.mapping == routes(settings, "keybind")


def check_panel():
    import gui
    import startup
    assert startup.VERSION == "0.13.1"
    from tkinter import Tk, Entry, ttk
    root = Tk()
    root.withdraw()
    try:
        gui.apply_theme(root)
        check_bindings(root)
        commands = SimpleQueue()
        gui.telemetry_dialog(root, commands)
        dialog = root.winfo_children()[0]
        box = dialog.winfo_children()[0]
        entry = next(c for c in box.winfo_children() if isinstance(c, Entry))
        assert entry.cget("show") == "*"
        buttons = {c.cget("text"): c for row in box.winfo_children()
                   for c in row.winfo_children() if isinstance(c, ttk.Button)}
        buttons["CONNECT"].invoke()
        assert commands.empty()
        entry.insert(0, "test-valid")
        buttons["CONNECT"].invoke()
        assert commands.get_nowait() == ("session", "test-valid")
        gui.telemetry_dialog(root, commands)
        box = root.winfo_children()[0].winfo_children()[0]
        for row in box.winfo_children():
            for button in row.winfo_children():
                if isinstance(button, ttk.Button) and button.cget("text") == "DISCONNECT":
                    button.invoke()
                    break
        assert commands.get_nowait() == ("session", "")
        prefs = []
        gui.telemetry_dialog(root, commands, False, prefs.append)
        box = root.winfo_children()[0].winfo_children()[0]
        next(c for c in box.winfo_children() if isinstance(c, ttk.Button)
             and c.cget("text") == "AUTO CONNECT").invoke()
        assert commands.get_nowait() == ("auto", None)
        assert prefs == [True]
    finally:
        root.destroy()


def run_packaged(app):
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    try:
        check_panel()
        from pack_test import check_packs
        check_packs()
        app.logger.info("Voice packs, editor, import, fallback and persistence checks passed")
        import audio_engine
        audio = audio_engine.AudioEngine()
        try:
            assert set(audio_engine.VOICES) <= set(audio.v)
            assert set(audio_engine.TONES) <= set(audio.b)
            frame = GetMessageClass(sdk.load_schema().output_type)()
            check_flight(app.TelemetryProcessor(audio), type(frame)())
            app.logger.info("Flight and boost callout checks passed")
            check_gear(app.TelemetryProcessor(audio), type(frame)())
            app.logger.info('Gear transition and audio checks passed')
            processor = app.TelemetryProcessor(audio)
            check_shields(processor, frame)
            processor.reset()
            ship = frame.vehicle.state
            ship.class_name = "Simulator"
            ship.power.engines = False
            ship.flight.instruments.hydrogen_fuel = .15
            ship.shields.level = 1
            processor.process(frame)
            ship.shields.level = 0
            processor.process(frame)
            time.sleep(.2)
            processor.process(frame)
            assert processor.callout == "SH_DOWN"
            ship.power.shield_generators = False
            processor.process(frame)
            assert not audio.voice.get_busy()
            ship.annunciators.misl = 5
            processor.process(frame)
            assert audio.state == "MISSILE"
            frame.ClearField("vehicle")
            processor.process(frame)
            assert audio.state is None and not audio.tone.get_busy()
        finally:
            audio.shutdown()
        check_connection(app)
    except Exception:
        app.logger.exception("SDK self-test failed")
        raise SystemExit(1)
    app.logger.info("SDK self-test passed")


if __name__ == "__main__":
    import main
    run_packaged(main)
    print("SDK schema, session, loopback, audio, gear, shield and panel checks passed.")

