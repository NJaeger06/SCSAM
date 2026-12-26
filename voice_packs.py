"""Voice pack discovery, filename contract and validated audio loading."""
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

import pygame

from settings import SETTINGS_PATH
from flight_calls import FLIGHT_VOICES

ROOT = Path(__file__).resolve().parent

ASSETS = ROOT / "Assets"

LEVELS = (
    2500, 1000, 500, 400, 300, 200,
    100, 50, 40, 30, 20, 10, 5
)

VOICES = {
    "SH_LOW": "ShieldsLow.mp3", "SH_CRIT": "ShieldCritical.mp3", "SH_DOWN": "SchieldDown.mp3",
    "MISSILE": "MISSLE!FLARE!FLARE!.wav",
    "RED": "Obstacle.wav",
    "PULL": "PULL!UP!.mp3",
    "SINK": "SINKRATE!.mp3",
    "FUEL": "BingoFuel.mp3",
    "FLARES": "BingoFlares.mp3",
    "NOISE": "BingoNoise.mp3",
    "EMPTY_FLARES": "FlaresEmpty.mp3",
    "EMPTY_NOISE": "NoiseEmpty.mp3",
    **{key: name + ".mp3" for key, name in FLIGHT_VOICES.items()},
    **{str(n): f"{n}.mp3" for n in LEVELS}
}

GUIDE = ROOT / "VOICE-PACKS.txt"
DIRECTORY = SETTINGS_PATH.parent / "VoicePacks"
BESIDE_APP = (Path(sys.executable).parent if getattr(sys, "frozen", False) else ROOT) / "VoicePacks"
LIMIT = 5 * 1024 * 1024

# Only these warning slots participate. Numbers and tones remain shared.
NAMES = {
    "MISSILE": "MissileFlareFlare", "PULL": "PullUp", "RED": "Obstacle",
    "SINK": "SinkRate", "SH_LOW": "ShieldsLow", "SH_CRIT": "ShieldsCritical",
    "SH_DOWN": "ShieldsDown", "FUEL": "BingoFuel", "FLARES": "BingoFlares",
    "NOISE": "BingoNoise", "EMPTY_FLARES": "FlaresEmpty", "EMPTY_NOISE": "NoiseEmpty",
    **FLIGHT_VOICES,
}
SLOTS = {name.casefold(): key for key, name in NAMES.items()}
# Accept original Vesper and RadioMale spellings without renaming user files.
SLOTS["boost50%"] = "BOOST_50"
SLOTS.update(missleflareflare="MISSILE", shieldcritical="SH_CRIT",
             shielddown="SH_DOWN", schielddown="SH_DOWN")
BUILTINS = {"Vesper": None, "RadioMale": ASSETS / "RadioMale"}


def decode(data):
    if not data or len(data) > LIMIT:
        raise ValueError("Choose a nonempty file up to 5 MB.")
    sound = pygame.mixer.Sound(file=BytesIO(data))
    if not 0 < sound.get_length() <= 15:
        raise ValueError("Use a clip up to 15 seconds long.")
    return sound


def read_clip(path):
    with path.open("rb") as stream:
        data = stream.read(LIMIT + 1)
    return data, decode(data)


def discover():
    """Use only actual direct children. Never turn a saved setting into a path."""
    packs = BUILTINS.copy()
    seen = {name.casefold() for name in packs}
    for root in dict.fromkeys((DIRECTORY, BESIDE_APP)):
        try:
            folders = sorted(root.iterdir(), key=lambda p: p.name.casefold())
        except OSError:
            continue
        for folder in folders:
            if folder.name.startswith(".") or folder.name.casefold() in seen:
                continue
            if folder.is_dir() and not folder.is_symlink() and not folder.is_junction():
                packs[folder.name] = folder
                seen.add(folder.name.casefold())
    return packs


@dataclass
class Pack:
    name: str
    clips: dict = field(default_factory=dict)
    files: dict = field(default_factory=dict)
    issues: list = field(default_factory=list)


def scan(folder):
    pack = Pack(folder.name)
    try:
        files = sorted(folder.iterdir(), key=lambda p: (p.suffix.lower() != ".wav", p.name.casefold()))
    except OSError:
        pack.issues.append("Folder unavailable")
        return pack
    for path in files:
        if path.suffix.lower() not in (".mp3", ".wav"):
            continue
        stem = path.stem.casefold().translate(str.maketrans("", "", " !_-"))
        key = SLOTS.get(stem)
        if not key or key in pack.clips:
            pack.issues.append("Ignored " + path.name)
            continue
        try:
            if path.is_symlink() or not path.is_file():
                raise ValueError("Expected a regular file.")
            _, sound = read_clip(path)
        except (ValueError, OSError, pygame.error):
            pack.issues.append("Cannot play " + path.name)
            continue
        pack.clips[key] = sound
        pack.files[key] = path
    return pack


def load_pack(name):
    for label, folder in discover().items():
        if label.casefold() == name.casefold():
            return Pack(label) if folder is None else scan(folder)
    return Pack(name, issues=["Pack unavailable. Using Vesper until you restore it or select another."])


def default_voice(pack, key):
    if key in pack.clips:
        return pack.clips[key]
    path = ASSETS / "Voices" / VOICES[key]
    if key == "MISSILE" and not path.exists():
        path = path.with_name("Missile.wav")
    return pygame.mixer.Sound(str(path))


def import_pack(folder):
    """Install a local copy of recognized clips only. Never replace a pack."""
    if not folder.name or folder.name.startswith("."):
        raise ValueError("Choose a named folder containing the audio files.")
    if folder.name.casefold() in {name.casefold() for name in discover()}:
        raise ValueError("Pack already listed. Select it or use a different folder name.")
    pack = scan(folder)
    if not pack.files:
        raise ValueError("No playable warnings found. Check the filename guide and select the folder containing the audio.")
    DIRECTORY.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=DIRECTORY, prefix=".import-") as temp:
        staging = Path(temp) / folder.name
        staging.mkdir()
        for key, source in pack.files.items():
            target = staging / (NAMES[key] + source.suffix.lower())
            target.write_bytes(read_clip(source)[0])
        staging.rename(DIRECTORY / folder.name)
    return pack
