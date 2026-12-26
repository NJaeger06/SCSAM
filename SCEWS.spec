# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

source = Path(SPECPATH)
shared = source
icon = source / "SCEWS-mfd.ico"
analysis = Analysis(
    [str(source / "main.py")],
    pathex=[str(shared)],
    datas=[
        (str(icon), "."),
        (str(shared / "Assets" / "Voices"), "Assets/Voices"),
        (str(shared / "Assets" / "RadioMale"), "Assets/RadioMale"),
        (str(shared / "VOICE-PACKS.txt"), "."),
        (str(shared / "Assets" / "warning Beeps"), "Assets/warning Beeps"),
        (str(source / "SDK"), "SDK"),
    ],
    hiddenimports=["pystray._win32", "google._upb._message"],
    excludes=["numpy"],  # pygame mixer does not use surfarray or sndarray
)
pyz = PYZ(analysis.pure)
exe = EXE(
    pyz,
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    name="SCEWS",
    icon=str(icon),
    console=False,
)


# Portable distribution runs directly from the extracted directory.
portable = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="SCEWS-Portable",
    icon=str(icon),
    console=False,
)
distribution = COLLECT(
    portable,
    analysis.binaries,
    analysis.datas,
    name="SCEWS-v0.13.1",
)

