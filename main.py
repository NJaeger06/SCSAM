
"""SCEWS v0.13.1 - Starcitizen Early Warning System.
Independent radar and flight mode channels. Missiles lead the main warning channel.
"""

import time
import math
import threading
import queue
from settings import mixer_levels, WARNINGS
from flight_calls import FlightCalls, FLIGHT_TOGGLES
from audio_engine import AudioEngine, LEVELS


# ==========================================
# SYSTEM PARAMETERS
# ==========================================

TELEMETRY_TIMEOUT = 5.0
FIRST_FRAME_TIMEOUT = 90.0
RECONNECT_DELAY = 3.0
CLEAR_DELAY = 1.0

LOW = .20
FUEL_CONFIRM_SECONDS = .5

SINK_SPEED = 40
PULL_SECONDS = 4
MIN_PULL_SPEED = 10
GEAR_DEPLOYED = 3  # SDK VehicleComponentDeploymentState.DEPLOYED


# ==========================================
# TELEMETRY FIELD READER
# ==========================================

def read(msg, key):

    if msg is None:
        return None

    field = msg.DESCRIPTOR.fields_by_name.get(key)

    if field is None or (
        field.has_presence and not msg.HasField(key)
    ):
        return None

    return getattr(msg, key)


# ==========================================
# TELEMETRY PROCESSOR
# ==========================================

SHIELD_LIMITS = {"SH_DOWN": 0.0, "SH_CRIT": .15000001, "SH_LOW": .30000002}


class TelemetryProcessor:

    def __init__(self, audio, settings=None):
        self.audio = audio
        self.enabled = True
        self.warnings = dict.fromkeys(WARNINGS, True)
        self.reset()
        if settings is not None:
            self.apply_settings(settings)

    def apply_settings(self, settings):
        enabled = settings["enabled"]
        if enabled != self.enabled:
            self.reset()
        self.enabled = enabled
        self.warnings = settings["warnings"]
        self.flight_calls.prune(self.warnings, time.monotonic())
        for mode, channel in self.audio.mode_channels.items():
            if not self.warnings[mode]:
                channel.stop()
        if self.audio.state and not self.warnings[self.audio.state]:
            self.audio.warning(None)
        if not self.warnings["LOCK"]:
            self.audio.radar_warning(False)
        if self.callout and not self.warnings[self.callout]:
            self.audio.voice.stop()
            self.callout = None
        self.audio.set_volumes(mixer_levels(settings))

    def acknowledge(self):
        self.acknowledged.update(self.active)
        self.shield_candidate = None
        self.pending.clear()
        self.flight_calls.pending_boost = None
        self.audio.stop_all()
        self.callout = None

    def audible(self, key):
        return self.warnings[key] and key not in self.acknowledged

    def reset(self):

        self.audio.stop_all()

        self.ship = None
        self.high = {}
        self.status = {}
        self.pending = {}
        self.flight_calls = FlightCalls()
        self.reset_shields()
        self.low_fuel_since = None

        self.previous = None
        self.armed = set()

        self.prox = None
        self.clear_at = None

        self.missile_spoken = False

        self.holds = {}
        self.missing_since = None

        self.last_sink = -100
        self.last_frame = None
        self.shield_display = "Waiting for shields"
        self.shield_next_report = 0

        self.callout = None
        self.active = set()
        self.acknowledged = set()

    # ======================================
    # WARNING HOLD / CLEAR DELAY
    # ======================================

    def held(self, key, active, now, delay, valid=True):

        # Immediate activation.
        # Require consecutive clear samples before release.

        if active:

            self.holds[key] = None

        elif key in self.holds:

            if not valid:

                self.holds[key] = None

            elif self.holds[key] is None:

                self.holds[key] = now

            elif now - self.holds[key] >= delay:

                del self.holds[key]

        return key in self.holds

    # ======================================
    # RESOURCE WARNINGS
    # ======================================

    def clear_shield_queue(self):
        self.shield_candidate = None
        for key in SHIELD_LIMITS:
            self.pending.pop(key, None)

    def reset_shields(self):
        self.clear_shield_queue()
        self.shield_last = None
        self.shield_armed = set()
        if getattr(self, "callout", None) in SHIELD_LIMITS:
            self.audio.voice.stop()
            self.callout = None

    def update_shields(self, ship, now):
        power = read(ship, "power")
        shields = read(ship, "shields")
        raw = read(shields, "level")
        flags = [read(power, key) for key in ("powerplants", "shield_generators", "shield_emitters")]
        valid = raw is not None and 0 <= raw <= 1
        level = raw if valid else None
        if now >= self.shield_next_report:
            self.shield_next_report = now + .25
            pct = f"{level:.1%}" if valid else "no level"
            bits = "/".join("ON" if x else "OFF" if x is False else "?" for x in flags)
            self.shield_display = f"Shields {pct} | Power/Gen/Emit {bits}"
        if not valid or not all(flags):
            self.reset_shields()
            return

        last, self.shield_last = self.shield_last, level
        if last is None:
            self.shield_armed = {k for k, limit in SHIELD_LIMITS.items() if level > limit}
            return

        # Ignore upward crossings and cancel stale announcements held by higher priorities.
        if level > last:
            # Ignore small increases within the same band during confirmation.
            # Never originate a callout from an upward crossing.
            if self.shield_candidate:
                key, since, minimum = self.shield_candidate
                if level > SHIELD_LIMITS[key] or level - minimum >= .005:
                    self.clear_shield_queue()
            else:
                self.clear_shield_queue()
            for key, limit in SHIELD_LIMITS.items():
                if level >= limit + .0199999:
                    self.shield_armed.add(key)
            return

        crossed = [k for k, limit in SHIELD_LIMITS.items() if last > limit >= level]
        if crossed:
            self.clear_shield_queue()
            key = crossed[0]  # deepest threshold only
            if self.callout in SHIELD_LIMITS:
                self.audio.voice.stop()
                self.callout = None
            if key in self.shield_armed and self.warnings[key]:
                self.shield_candidate = (key, now, level)
            self.shield_armed.difference_update(crossed)

        # Let delayed shutdown flags catch up before speaking.
        if self.shield_candidate:
            key, since, minimum = self.shield_candidate
            self.shield_candidate = (key, since, min(level, minimum))
            if now - since >= .18:
                self.shield_candidate = None
                if self.warnings[key]:
                    self.pending[key] = key

    def update_fuel(self, ship, inst, now):
        engines = read(read(ship, "power"), "engines")
        amount = read(inst, "hydrogen_fuel") if engines is True else None
        # This proto3 scalar has no presence bit. Zero can mean no reading.
        valid = amount is not None and math.isfinite(amount) and 0 < amount <= 1
        if not self.warnings["FUEL"] or not valid or amount >= .22 - 1e-7:
            self.low_fuel_since = None
            self.pending.pop("FUEL", None)
            self.status.pop("FUEL", None)
            if self.callout == "FUEL":
                self.audio.voice.stop()
                self.callout = None
            return

        if self.status.get("FUEL"):
            return
        # Allow for float32 rounding at the 20% and 22% thresholds.
        if amount > LOW + 1e-7:
            self.low_fuel_since = None
            return
        if self.low_fuel_since is None:
            self.low_fuel_since = now
        if now - self.low_fuel_since >= FUEL_CONFIRM_SECONDS:
            self.status["FUEL"] = self.pending["FUEL"] = "FUEL"

    def resource(self, key, amount):
        if amount is None or amount < 0 or not math.isfinite(amount):
            return
        maximum = self.high[key] = max(amount, self.high.get(key, 0))
        if not maximum:
            return
        old = self.status.get(key)
        if amount == 0:
            new = "EMPTY_" + key
        elif amount <= LOW * maximum:
            new = key
        else:
            new = None
        self.status[key] = new

        if new != old:

            self.pending.pop(key, None)

            if new:

                self.pending[key] = new

    # ======================================
    # ALTITUDE / TERRAIN WARNING SYSTEM
    # ======================================

    def altitude(self, height, vsi, landed, gear_down=False):

        if (
            landed
            or height is None
            or vsi is None
            or height <= 0
            or not math.isfinite(height)
            or not math.isfinite(vsi)
        ):

            self.previous = None
            self.armed.clear()

            return None, None

        prior = self.previous
        self.previous = height

        for n in LEVELS:

            if height > n and (
                prior is None
                or height >= n + max(2, n * .03)
            ):

                self.armed.add(n)

        down = -vsi
        number = None

        # Descending altitude callouts.

        if prior is not None and height < prior:

            crossed = [
                n for n in self.armed
                if height <= n < prior
            ]

            self.armed.difference_update(crossed)

            if crossed and down > .3:

                number = str(min(crossed))

        # Skip only Pull Up on approach. Still evaluate Sink Rate and crossings.

        if (
            not gear_down
            and down >= MIN_PULL_SPEED
            and height <= PULL_SECONDS * down
        ):

            return "PULL", None

        # Excessive descent rate.

        if height < 500 and down > SINK_SPEED:

            return "SINK", None

        return None, number

    # ======================================
    # PROCESS LIVE TELEMETRY
    # ======================================

    def process(self, data):

        if not self.enabled:
            return

        ship = read(
            read(data, "vehicle"),
            "state"
        )

        if not read(ship, "class_name"):

            if self.ship is not None:

                self.reset()

            return

        ident = (
            ship.class_name,
            ship.name
        )

        if ident != self.ship:

            self.reset()
            self.ship = ident

            print("[SHIP]", ident[0])

        now = time.monotonic()

        # Reset altitude tracking after interrupted frames.

        if (
            self.last_frame is not None
            and now - self.last_frame > 1
        ):

            self.previous = None
            self.armed.clear()
            self.reset_shields()
            self.flight_calls = FlightCalls()
            self.holds = dict.fromkeys(self.holds)
            self.low_fuel_since = None

        self.last_frame = now

        # ==================================
        # ANNUNCIATORS
        # ==================================

        ann = read(ship, "annunciators")

        prox = read(ann, "prox")
        missile = read(ann, "misl")

        flight = read(ship, "flight")
        # Highest priority. No warning can delay or interrupt these transitions.
        for mode, clip in self.flight_calls.mode_changes(flight, read, self.warnings):
            self.audio.announce_mode(mode, clip)

        inst = read(flight, "instruments")
        flight_state = read(flight, "state")
        landed = read(flight_state, "is_landed")
        gear_down = read(flight_state, "gear") == GEAR_DEPLOYED

        # ==================================
        # PROXIMITY WARNING
        # ==================================

        if gear_down:
            # End both warning episodes immediately, bypassing their clear
            # delays. On retraction only current hazards should sound.
            self.prox = None
            self.clear_at = None
            self.holds.pop("RED", None)
            self.holds.pop("PULL", None)

        elif prox == 1:

            if self.clear_at is None:

                self.clear_at = now + CLEAR_DELAY

            if now >= self.clear_at:

                self.prox = None

        else:

            self.clear_at = None

            self.prox = {
                3: "YELLOW",
                4: "YELLOW",
                5: "RED",
                6: "RED"
            }.get(prox)

        # ==================================
        # FUEL WARNING
        # ==================================

        self.update_shields(ship, now)
        self.update_fuel(ship, inst, now)
        self.flight_calls.update_boost(flight, read, self.warnings, now)

        # ==================================
        # COUNTERMEASURE WARNINGS
        # ==================================

        frame = read(data, "weapons")

        if frame is not None:

            for cm in frame.countermeasures:

                name = {
                    1: "FLARES",
                    2: "NOISE"
                }.get(cm.type)

                if name:

                    self.resource(
                        name,
                        read(cm, "amount")
                    )

        # ==================================
        # TERRAIN PROCESSING
        # ==================================

        terrain, number = self.altitude(
            read(inst, "radar_altitude"),
            read(inst, "vertical_speed_indicator"),
            landed,
            gear_down
        )

        if landed:

            self.holds.clear()
            self.prox = None
            self.clear_at = None

        # Missing instruments cannot immediately
        # confirm a safe recovery.

        if self.previous is None:

            if self.missing_since is None:

                self.missing_since = now

            elif now - self.missing_since >= 1:

                self.holds.pop("PULL", None)
                self.holds.pop("SINK", None)

        else:

            self.missing_since = None

        pull = self.held(
            "PULL",
            terrain == "PULL",
            now,
            1.0,
            self.previous is not None
        )

        sink = self.held(
            "SINK",
            terrain == "SINK",
            now,
            .6,
            self.previous is not None
        )

        red = self.held(
            "RED",
            self.prox == "RED",
            now,
            .4
        )

        # Nominal proximity already has a
        # one-second clear delay.

        if prox == 1 and self.prox is None:

            self.holds.pop("RED", None)
            red = False

        # ==================================
        # MISSILE ANNOUNCEMENT RESET
        # ==================================

        if missile != 5:

            self.missile_spoken = False

        # ==================================
        # V8 MAIN WARNING PRIORITIES
        # ==================================

        # Radar lock and flight mode announcements play independently.
        #
        # Priority 1: Incoming missile
        # Priority 2: Pull up
        # Priority 3: Red collision
        # Priority 4: Sink rate
        # Priority 5: Yellow proximity

        priority = (
            (missile == 5, "MISSILE"),
            (pull, "PULL"),
            (red, "RED"),
            (sink, "SINK"),
            (self.prox == "YELLOW", "YELLOW"),
        )
        self.active = {name for active, name in priority if active}
        if missile == 6:
            self.active.add("LOCK")
        # Resource severity has its own episode (low and empty can each alert).
        self.active.update(value for value in self.status.values() if value)
        self.acknowledged.intersection_update(self.active)

        self.audio.radar_warning(missile == 6 and self.audible("LOCK"))
        state = next(
            (name for active, name in priority if active and self.audible(name)),
            None,
        )

        changed = self.audio.state != state

        self.audio.warning(
            state,
            announce=(
                state != "MISSILE"
                or not self.missile_spoken
            )
        )

        if state == "MISSILE":

            self.missile_spoken = True

        # ==================================
        # SINK RATE REPETITION
        # ==================================

        if state == "SINK":

            if changed:

                self.last_sink = now

            elif (
                now - self.last_sink >= 3
                and not self.audio.voice.get_busy()
            ):

                self.audio.speak("SINK")
                self.last_sink = now

        # Drop disabled or acknowledged resource announcements even while
        # another warning owns the voice channel.
        for key, episode in tuple(self.pending.items()):
            if not self.warnings[key] or episode in self.acknowledged:
                del self.pending[key]

        # ==================================
        # SUPPRESS LOWER PRIORITY VOICES
        # ==================================

        if state in (
            "MISSILE",
            "PULL",
            "RED",
            "SINK"
        ):

            self.callout = None
            return

        number = number if self.warnings["ALTITUDE"] else None
        if self.callout == "ALTITUDE" and (landed or self.previous is None):
            self.audio.voice.stop()
            self.callout = None

        # Only boost uses the main voice channel among the flight toggles.
        if self.callout in FLIGHT_TOGGLES:
            if self.pending or self.flight_calls.pending_boost:
                self.audio.voice.stop()
                self.callout = None

        if number and self.callout != "ALTITUDE":
            self.audio.voice.stop()

        if not self.audio.voice.get_busy():
            self.callout = None

            if number:
                self.audio.speak(number)
                self.callout = "ALTITUDE"
            elif self.pending:
                key = next(iter(self.pending))
                self.audio.speak(self.pending.pop(key))
                self.callout = key
            elif self.flight_calls.pending_boost:
                self.callout = self.flight_calls.pop_boost()
                self.audio.speak(self.callout)


# ==========================================
# TELEMETRY CONNECTION
# ==========================================


import logging
import os
from pathlib import Path
from logging.handlers import RotatingFileHandler

from app_paths import user_data_dir

LOG_DIR = user_data_dir() / "Logs"

logger = logging.getLogger("SCEWS")
logger.setLevel(logging.INFO)

try:
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    handler = RotatingFileHandler(
        LOG_DIR / "SCEWS.log",
        maxBytes=1000000,
        backupCount=3,
        encoding="utf-8"
    )

    handler.setFormatter(logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s"
    ))

    logger.addHandler(handler)

except OSError:
    logger.addHandler(logging.NullHandler())


def connect(method, processor, stop, drain_commands, report, passphrase, automatic=None):

    import grpc
    from telemetry_decoder import open_channel, subscribe

    channel = open_channel()
    stream = None
    reader = None

    stopped = threading.Event()
    packets = queue.Queue(maxsize=128)
    errors = queue.Queue()

    sequence = None
    current_status = None

    def status(text):
        nonlocal current_status

        if text != current_status:
            current_status = text
            if not text.startswith("Connected"):
                logger.info(text)
            report(text)

    try:
        status("Connecting to Star Citizen...")

        ready = grpc.channel_ready_future(channel)
        deadline = time.monotonic() + 5

        try:
            while not stop.is_set():
                if drain_commands():
                    return "changed"

                try:
                    ready.result(timeout=0.1)
                    break

                except grpc.FutureTimeoutError:
                    if time.monotonic() >= deadline:
                        raise
            else:
                return

        finally:
            ready.cancel()

        if automatic is not None:
            passphrase, reason = automatic.retrieve()
            if not passphrase:
                status(reason)
                return
            if drain_commands() or stop.is_set():
                return "changed"
        status("Waiting for telemetry...")

        stream = subscribe(channel, method, passphrase)
        last_packet = time.monotonic()

        def read_stream():
            try:
                for packet in stream:

                    if stopped.is_set() or stop.is_set():
                        break

                    try:
                        packets.put_nowait(packet)

                    except queue.Full:
                        try:
                            packets.get_nowait()
                        except queue.Empty:
                            pass

                        packets.put_nowait(packet)

            except Exception as error:
                if not stopped.is_set() and not stop.is_set():
                    errors.put(error)

            finally:
                stopped.set()

        reader = threading.Thread(
            target=read_stream,
            daemon=True
        )

        reader.start()

        while not stop.is_set():
            if drain_commands():
                return "changed"
            elapsed = time.monotonic() - last_packet
            if sequence is None:
                # A reachable gRPC service may not have begun publishing frames.
                # Keep the subscription open through slow loads and option changes.
                if elapsed >= FIRST_FRAME_TIMEOUT:
                    status("No telemetry frames - retrying subscription")
                    return
                if elapsed >= TELEMETRY_TIMEOUT:
                    status("Waiting for first frame - no warnings yet.\n"
                           "Check Game Telemetry = Yes in Comms.")
            elif elapsed >= TELEMETRY_TIMEOUT:
                status("Telemetry interrupted - reconnecting")
                return

            try:
                data = packets.get(timeout=0.1)

            except queue.Empty:

                if stopped.is_set():
                    try:
                        error = errors.get_nowait()
                    except queue.Empty:
                        status("Stream closed - reconnecting")
                        return

                    raise error

                continue

            if not data.HasField("header"):
                status("Telemetry error - missing SDK frame header")
                return
            if sequence == data.header.sequence:
                continue  # Frozen frames must not keep warnings alive.
            if sequence is None:
                logger.info("First telemetry frame after %.2f s", time.monotonic() - last_packet)
            sequence = data.header.sequence
            last_packet = time.monotonic()

            ship = read(read(data, "vehicle"), "state")

            processor.process(data)
            if read(ship, "class_name"):
                status("Connected - Monitoring\n" + (processor.shield_display if processor.enabled else "Paused"))
            else:
                status("Connected - On standby")

    except grpc.FutureTimeoutError:
        status("Waiting for Star Citizen...")

    except grpc.RpcError as error:
        code = error.code()
        if code in (grpc.StatusCode.UNAUTHENTICATED, grpc.StatusCode.PERMISSION_DENIED):
            if automatic is not None:
                automatic.rejected = hash(passphrase)
                status("Passphrase rejected - waiting for a new game passphrase.")
                return
            status("Passphrase rejected - open Telemetry and paste a new one.")
            return "rejected"
        if code == grpc.StatusCode.RESOURCE_EXHAUSTED:
            status("Rate limited - waiting to reconnect")
        elif code == grpc.StatusCode.UNAVAILABLE:
            status("Waiting for Star Citizen - check Game Telemetry")
        else:
            status(f"Connection error - {code.name}")

    except Exception as error:
        # Log only the type, never server text or request metadata.
        logger.error("Telemetry failure (%s)", type(error).__name__)
        status("Telemetry error - reconnecting")

    finally:
        stopped.set()

        if stream is not None:
            stream.cancel()

        channel.close()

        if reader is not None and reader.is_alive():
            reader.join(timeout=1)

        processor.reset()


def monitor(settings, commands, stop, report):
    audio = None
    try:
        from telemetry_decoder import load_schema, valid_passphrase
        from game_profile import AutoConnect

        audio = AudioEngine(settings["voice_pack"])
        processor = TelemetryProcessor(audio, settings)
        logger.info("SCEWS v0.13.1 starting")
        try:
            method = load_schema()
            logger.info("Telemetry SDK sc-5.0.4 loaded")
        except Exception as error:
            logger.exception("Schema loading failed")
            report(f"Schema error: {error}")
            return

        passphrase = None
        automatic = AutoConnect() if settings.get("auto_telemetry") else None
        if automatic is None:
            report("Open Telemetry to connect to Star Citizen 5.0.")

        def drain_commands():
            # Only this worker owns audio, warning state and the session secret.
            nonlocal passphrase, automatic
            changed = False
            while not stop.is_set():
                try:
                    kind, value = commands.get_nowait()
                except queue.Empty:
                    break
                if kind == "ack":
                    processor.acknowledge()
                elif kind == "sound":
                    audio.replace_sound(*value)
                elif kind == "pack":
                    for key, sound in value.items():
                        audio.replace_sound("Voice", key, sound)
                elif kind == "settings":
                    processor.apply_settings(value)
                elif kind == "auto":
                    changed = True
                    passphrase = None
                    if automatic is None:
                        automatic = AutoConnect()
                elif kind == "session":
                    automatic = None
                    changed = True
                    passphrase = value if valid_passphrase(value) else None
                    if not passphrase:
                        report("Disconnected - open Telemetry to connect.")
            return changed

        while not stop.is_set():
            drain_commands()
            if not passphrase and automatic is None:
                stop.wait(.05)
                continue
            result = connect(method, processor, stop, drain_commands, report, passphrase, automatic)
            if result == "rejected":
                passphrase = None
                continue
            if result == "changed":
                continue
            end = time.monotonic() + RECONNECT_DELAY
            while time.monotonic() < end and not stop.wait(.1):
                if drain_commands():
                    break
    except Exception as error:
        logger.exception("Monitoring stopped")
        report(f"Monitoring stopped: {error}")
        raise
    finally:
        if audio is not None:
            audio.shutdown()


if __name__ == "__main__":

    import sys

    # Tcl 8.6 can drop a directory when normalizing a path under a restricted
    # Windows user profile. Keep PyInstaller's exact paths for this process.
    if sys.platform == "win32" and getattr(sys, "frozen", False):
        for key in ("TCL_LIBRARY", "TK_LIBRARY"):
            path = Path(os.environ[key])
            if path.is_absolute() and len(path.drive) == 2:
                os.environ[key] = "//?/" + path.as_posix()

    if sys.argv[1:] == ["--self-test"]:
        # Unattended verification of the packaged client without player data.
        from sdk_test import run_packaged
        run_packaged(sys.modules[__name__])
        raise SystemExit(0)

    from startup import startup

    if not startup():
        raise SystemExit(0)

    from gui import run_panel

    run_panel(monitor)

