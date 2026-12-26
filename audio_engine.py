
"""SCEWS v0.13.1 - Independent Radar Warning Audio Engine."""

from array import array
import time
import pygame

from settings import VOLUMES
from flight_calls import MODES
from custom_sounds import load_clip

from voice_packs import ASSETS, LEVELS, VOICES, load_pack, default_voice

TONES = {
    "MISSILE": "MissileIncoming",
    "LOCK": "RWR",
    "RED": "Collision",
    "YELLOW": "Proximity",
    "TARGET": "TargetLock",
    "PULL": "WoopWoop"
}


class AudioEngine:

    def __init__(self, voice_pack="Vesper"):

        pygame.mixer.init(48000, -16, 2, 512)
        pygame.mixer.set_num_channels(8)
        pygame.mixer.set_reserved(3 + len(MODES))

        # Independent audio channels
        self.voice = pygame.mixer.Channel(0)
        self.tone = pygame.mixer.Channel(1)
        self.radar = pygame.mixer.Channel(2)
        # A reversal replaces only the previous announcement for that control.
        self.mode_channels = {key: pygame.mixer.Channel(i) for i, key in enumerate(MODES, 3)}

        self.v = {}
        self.b = {}

        self.state = None
        self.radar_active = False

        print("=" * 50)
        print("SCEWS AUDIO ENGINE v0.13.1")
        print("=" * 50)

        pack = load_pack(voice_pack)
        for key in VOICES:
            try:
                self.v[key] = load_clip("Voice", key, lambda: default_voice(pack, key))
            except (OSError, ValueError, pygame.error) as exc:
                print("[MISSING OR UNREADABLE]", key, exc)

        for key, name in TONES.items():

            self.load(
                self.b,
                key,
                ASSETS / "warning Beeps" / f"SCEWS_{name}.wav"
            )

        print(
            f"Loaded {len(self.v)}/{len(VOICES)} voices "
            f"and {len(self.b)}/{len(TONES)} tones."
        )

        # Preserve the one-second obstacle repeat interval.
        if "RED" in self.v:

            rate, bits, channels = pygame.mixer.get_init()

            raw = self.v["RED"].get_raw()

            self.v["RED"] = pygame.mixer.Sound(
                buffer=raw.ljust(
                    rate * channels * (abs(bits) // 8),
                    b"\x00"
                )
            )

        self.terrain_parts = (
            ("warning", array("h", self.b["PULL"].get_raw()) if "PULL" in self.b else ()),
            ("voice", array("h", self.v["PULL"].get_raw()) if "PULL" in self.v else ()),
        )
        self.terrain_gains = None
        self.set_volumes(VOLUMES)

        print("[OK] Voice channel online.")
        print("[OK] Main warning channel online.")
        print("[OK] Independent radar channel online.")
        print("=" * 50)

    def replace_sound(self, kind, key, sound):
        """Runs on the monitor thread. Never retrigger an acknowledged alert."""
        voice = kind == "Voice"
        table = self.v if voice else self.b
        old = table.get(key)
        if voice and key == "RED":
            rate, bits, channels = pygame.mixer.get_init()
            raw = sound.get_raw().ljust(rate * channels * (abs(bits) // 8), bytes(1))
            sound = pygame.mixer.Sound(buffer=raw)
        # Refreshing an unchanged pack must not restart an active loop.
        if old is not None and key in ("RED", "PULL") and old.get_raw() == sound.get_raw():
            return
        table[key] = sound
        if key == "PULL":
            self.terrain_parts = tuple(
                (group, array("h", sounds[key].get_raw()) if key in sounds else ())
                for group, sounds in (("warning", self.b), ("voice", self.v)))
            self.terrain_gains = None
            if self.state == "PULL" and self.voice.get_busy():
                self.speak("TERRAIN", True)
            return
        channel = self.voice if voice else self.radar if key == "LOCK" else self.tone
        if old is not None and channel.get_sound() is old and channel.get_busy():
            if not voice or key == "RED":
                channel.play(sound, loops=-1)
            # A spoken one-shot finishes naturally. The next call uses the new clip.

    def set_volumes(self, volumes):
        self.volumes = volumes
        master = volumes["master"]
        self.voice.set_volume(master * (1 if self.state == "PULL" else volumes["voice"]))
        for channel in self.mode_channels.values():
            channel.set_volume(master * volumes["voice"])
        self.tone.set_volume(master * volumes["warning"])
        self.radar.set_volume(master * volumes["radar"])
        if self.state == "PULL" and self.terrain_gains != self.pull_gains():
            self.speak("TERRAIN", True)

    def pull_gains(self):
        return tuple(self.volumes[key] for key, _ in self.terrain_parts)

    def prepare_terrain(self):
        gains = self.pull_gains()
        if gains == self.terrain_gains:
            return
        combined = array("h")
        for gain, (_, samples) in zip(gains, self.terrain_parts):
            combined.extend(int(sample * gain) for sample in samples)
        if combined:
            self.v["TERRAIN"] = pygame.mixer.Sound(buffer=combined.tobytes())
        self.terrain_gains = gains

    def load(self, table, key, path):

        try:
            table[key] = load_clip("Tone", key, lambda: pygame.mixer.Sound(str(path)))

        except (OSError, pygame.error) as exc:

            print("[MISSING OR UNREADABLE]", path, exc)

    # ==========================================
    # VOICE ANNOUNCEMENTS
    # ==========================================

    def announce_mode(self, mode, clip):
        channel = self.mode_channels[mode]
        if clip not in self.v:
            channel.stop()
            return
        channel.play(self.v[clip])
        channel.set_volume(self.volumes["master"] * self.volumes["voice"])

    def speak(self, key, loop=False):

        if key == "TERRAIN":
            self.prepare_terrain()

        if key in self.v:

            print("[BETTY]", key)

            self.voice.play(
                self.v[key],
                loops=-1 if loop else 0
            )
            gain = 1 if key == "TERRAIN" else self.volumes["voice"]
            self.voice.set_volume(self.volumes["master"] * gain)

    # ==========================================
    # INDEPENDENT RADAR WARNING
    # ==========================================

    def radar_warning(self, active):

        active = bool(active)

        if active:

            if "LOCK" not in self.b:
                return

            if not self.radar_active or not self.radar.get_busy():

                self.radar.play(
                    self.b["LOCK"],
                    loops=-1
                )
                self.radar.set_volume(self.volumes["master"] * self.volumes["radar"])

                self.radar_active = True

                print("[RWR] Enemy radar lock detected.")

        elif self.radar_active:

            self.radar.stop()
            self.radar_active = False

            print("[RWR] Enemy radar lock cleared.")

    # ==========================================
    # MAIN WARNING SYSTEM
    # ==========================================

    def warning(self, state, announce=True):

        # Compatibility with older audio tests.
        # Radar lock no longer modifies the main warning state.
        if state == "LOCK":

            self.radar_warning(True)
            return

        if self.state == state:
            return

        print("[WARNING]", state or "CLEAR")

        critical = (
            "PULL",
            "RED",
            "MISSILE",
            "SINK"
        )

        if self.state in critical or state in critical:
            self.voice.stop()

        # Only stop the main warning tone.
        # Independent radar audio remains untouched.
        self.tone.stop()

        self.state = state

        if state in self.b and state != "PULL":

            self.tone.play(
                self.b[state],
                loops=-1
            )
            self.tone.set_volume(self.volumes["master"] * self.volumes["warning"])

        if state == "PULL":

            self.speak("TERRAIN", True)

        elif announce and state in ("RED", "MISSILE", "SINK"):

            self.speak(
                state,
                state == "RED"
            )

    # ==========================================
    # STOP ALL AUDIO
    # ==========================================

    def stop_all(self):

        self.state = None
        self.radar_active = False

        self.voice.stop()
        self.tone.stop()
        self.radar.stop()
        for channel in self.mode_channels.values():
            channel.stop()

    # ==========================================
    # SHUTDOWN
    # ==========================================

    def shutdown(self):

        self.stop_all()
        pygame.mixer.quit()


# ==============================================
# OFFLINE AUDIO TEST
# ==============================================

if __name__ == "__main__":

    from settings import load_settings
    audio = AudioEngine(load_settings()[0]["voice_pack"])

    try:

        while True:

            print()
            print("=" * 50)
            print("SCEWS v0.13.1 AUDIO TEST")
            print("=" * 50)

            print("1  - WOOP + PULL UP")
            print("2  - Sink rate")
            print("3  - Parking simulation")
            print("4  - Incoming missile")
            print("5  - Altitude numbers")
            print("6  - Resource warnings")
            print("7  - Enemy radar lock")
            print("8  - Target lock tone")
            print("9  - Radar + terrain overlap")
            print("10 - Combat simulation")
            print("0  - Exit")

            choice = input("Select: ").strip()

            audio.stop_all()

            if choice == "0":
                break

            elif choice in ("5", "6"):

                keys = (
                    [str(n) for n in LEVELS]
                    if choice == "5"
                    else [
                        "FUEL",
                        "FLARES",
                        "EMPTY_FLARES",
                        "NOISE",
                        "EMPTY_NOISE"
                    ]
                )

                for key in keys:

                    audio.speak(key)

                    while audio.voice.get_busy():
                        time.sleep(0.03)

                    time.sleep(0.15)

            elif choice == "7":

                audio.radar_warning(True)
                time.sleep(5)

            elif choice == "9":

                print("[TEST] Terrain warning active.")

                audio.warning("PULL")
                time.sleep(3)

                print("[TEST] Enemy radar lock detected.")

                audio.radar_warning(True)
                time.sleep(5)

                print("[TEST] Radar lock cleared.")

                audio.radar_warning(False)
                time.sleep(3)

            elif choice == "10":

                print("[TEST] Approaching terrain.")

                audio.warning("YELLOW")
                time.sleep(2)

                print("[TEST] Enemy radar lock.")

                audio.radar_warning(True)
                time.sleep(2)

                print("[TEST] Obstacle detected.")

                audio.warning("RED")
                time.sleep(3)

                print("[TEST] PULL UP!")

                audio.warning("PULL")
                time.sleep(3)

                print("[TEST] MISSILE INCOMING!")

                audio.radar_warning(False)
                audio.warning("MISSILE")
                time.sleep(5)

                print("[TEST] Missile threat cleared.")

                audio.warning("PULL")
                time.sleep(3)

                print("[TEST] Terrain cleared.")

                audio.warning(None)

            else:

                sequences = {
                    "1": [("PULL", 8)],
                    "2": [("SINK", 4)],
                    "3": [
                        ("YELLOW", 2),
                        ("RED", 5),
                        ("YELLOW", 2)
                    ],
                    "4": [("MISSILE", 7)],
                    "8": [("TARGET", 2)]
                }

                for state, seconds in sequences.get(choice, []):

                    audio.warning(state)
                    time.sleep(seconds)

            audio.stop_all()

    except KeyboardInterrupt:

        pass

    finally:

        audio.shutdown()
        print("[SCEWS] Audio engine offline.")

