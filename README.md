# SCEWS — Starcitizen Early Warning System

*Fly by instinct. Listen to your ship.*

**v0.13.1 pre-release · Windows x64 · Star Citizen Alpha 5.0.0**

SCEWS turns your ship's telemetry into spoken warnings and cockpit tones. Choose Vesper or RadioMale, import a voice pack in your language, or replace a single alert. SCEWS runs alongside the game and leaves flight controls to you.

[Setup and troubleshooting](README.txt) · [Voice pack filenames](VOICE-PACKS.txt) · [Changelog](CHANGELOG.md) · [Report an issue](https://github.com/NJaeger06/SCEWS/issues)

> **Alpha software.** Warnings can be late, inaccurate or missing. Check your HUD. SCEWS is an independent, free community project. Neither Cloud Imperium Games nor Roberts Space Industries endorses or supports it.

## [Download SCEWS v0.13.1 for Windows](https://github.com/NJaeger06/SCEWS/releases/tag/v0.13.1)

**No Python required.** Download [`SCEWS-v0.13.1.exe`](https://github.com/NJaeger06/SCEWS/releases/download/v0.13.1/SCEWS-v0.13.1.exe) and run it directly.

For the portable version, download [`SCEWS-v0.13.1-Windows.zip`](https://github.com/NJaeger06/SCEWS/releases/download/v0.13.1/SCEWS-v0.13.1-Windows.zip), extract the entire archive, and run `SCEWS-Portable.exe`. Keep the `_internal` folder beside it.

Upgrading? Exit the old app from the system tray first. SCEWS reuses your existing per-user settings, bindings and voice packs. If you saved settings beside the executable, keep them beside the new one.

Then follow [Connect to your ship](#connect-to-your-ship) below.

## Video tutorial

Watch the SCEWS introduction and setup walkthrough on YouTube.

[![Watch the SCEWS video tutorial](https://img.youtube.com/vi/1BhEQTr7-BM/hqdefault.jpg)](https://youtu.be/1BhEQTr7-BM)

[Watch the tutorial on YouTube](https://youtu.be/1BhEQTr7-BM)

## Flight and boost callouts

Switch between **Coupled** and **Decoupled** or turn the **speed limiter** on or off to hear the new state immediately. Each control has its own channel, so you can hear both during a missile warning. Switching back replaces only that control’s announcement. **Master ACK** silences all channels.

Boost callouts cover **50%, 25% and 10%** reserves, plus “Boost unavailable” and “Boost available” when the game locks and restores boost. The first valid reading is silent. Each threshold resets after reserves climb five percentage points above it.

All seven new switches start enabled. Set individual bindings in **Map Toggles → Flight & boost**. Packs that lack any of the nine new recordings use the bundled clips for those lines.

## Toggle warnings in flight

Flying low? Put **Altitude callouts** on one MFD button and **Proximity** on another. Switch either off during the run and press again to restore it. **Collision** controls the urgent Obstacle warning separately.

1. In **Warning Systems**, choose **Map Toggles**. **Map Controls** opens the same window.
2. Click a cell beside any of the 20 controls under **Warnings & ACK** or **Flight & boost**. Press one keyboard key or a joystick, HOTAS or MFD button. You can assign both to the same warning. Use **Esc** to cancel or **Clear** to remove a binding.
3. Choose **Done** and return to the game. One press flips the checkbox, even in the system tray. Holding the button does not keep switching it. Bindings and warning states save across restarts.

All new slots start empty. **Master ACK** still silences current alerts and keeps your existing assignments. SCEWS rejects duplicate assignments. Its global shortcuts also reach the game and other apps, so choose unused inputs and avoid keys you type in chat.

## Start from source

This repository includes the Python source, both voice packs, warning tones and the telemetry definitions for Alpha 5.0.0. Use **Code → Download ZIP**, extract the archive, then open PowerShell in the folder containing `main.py`. Install Python 3.12 (64-bit) with Tk first.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

### Connect to your ship

1. In Star Citizen, open **Options → Comms, FOIP, VR & Head Tracking**. Set **Local Services Access** to **Local Only** and **Game Telemetry** to **Yes**. Leave **Game Telemetry Actions** off.
2. In SCEWS, select **Telemetry → Auto Connect** to read the running game's telemetry passphrase from its local profile. For a manual session, enter the **Game Telemetry Passphrase** instead. Never enter your RSI password.
3. Take the pilot seat. The status should change from **Standby** to **Monitoring**. If it keeps waiting, follow the [connection checks](README.txt).

Alpha 5.0 uses the in-game settings. You can skip the old PowerShell environment variable and legacy schema download.

## What you hear

| Event | SCEWS response |
| --- | --- |
| Incoming missile | Repeating warning tone and one spoken alert per continuous threat |
| Hostile radar lock | Independent radar tone |
| Shield damage | Spoken alerts at 30% (low), 15% (critical) and 0% (down) |
| Close obstacle | Proximity beeps, then faster beeps and a repeating obstacle callout |
| Rapid descent | Sink Rate and a higher-priority Pull Up warning when estimated time to impact is short |
| Flight modes | Coupled or decoupled and speed limiter on or off when the mode changes |
| Boost | 50%, low at 25%, critical at 10%, plus game lockout and recovery |
| Altitude | 13 descending callouts from 2,500 to 5 |
| Low hydrogen | Bingo Fuel at 20% with engines on and a valid positive reading |
| Countermeasures | Separate low and empty warnings for flares and noise decoys |

**Landing gear deployed** silences proximity beeps, Obstacle and Pull Up, including the woop. Sink Rate and altitude calls remain available while airborne. Retraction restores warnings for current hazards.

**Shield recovery** stays quiet. The alert logic checks power, generators and emitters. The three damage thresholds and quiet regeneration were confirmed in a live flight test.

**Limits** include reliance on the game's warning indicators. Pull Up estimates time to impact using radar altitude and descent speed. It cannot see terrain ahead. SCEWS does not confirm your own missile seeker lock.

## Make the cockpit yours

- Open **Voice Packs & Custom Sounds** to switch voices or choose **Import folder**. A pack can replace any of 21 spoken warnings. For example, put `MissileFlareFlare.wav` and `PullUp.mp3` directly inside a folder named `Deutsch`.
- A custom clip takes priority over the selected pack. Missing pack lines use Vesper. **Clear override** restores the selected pack's sound. Your selection and replacements survive restarts.
- Packs leave altitude calls and tones alone. You can still replace them individually. See the [complete naming and format guide](VOICE-PACKS.txt).
- Use **Master ACK** or bind a keyboard key or controller button to acknowledge active warnings. Adjust voice, warning and radar volume independently. Master starts at 60% and each channel at 30%.
- Sink Rate, altitude callouts and low fuel start disabled. Choose **Exit SCEWS** in the system tray to quit fully.

## Local data and support

SCEWS reads the local gRPC stream at `127.0.0.1:2942`. It sends no gameplay actions, reads no game memory and makes no changes to game files. Auto Connect remembers your preference. The telemetry passphrase stays in memory for the session. **Disconnect** clears it and disables Auto Connect.

Source runs keep settings and custom audio beside the scripts. New installations store diagnostic logs in `%LOCALAPPDATA%\SCEWS\Logs`. Existing installations reuse `%LOCALAPPDATA%\SCSAM` when no SCEWS data folder exists, preserving preferences, imported packs, custom sounds and agreement memory. Portable settings beside the app keep priority. See [storage, retention and removal](README.txt). For support or privacy questions, contact [NJaeger06 through Issues](https://github.com/NJaeger06/SCEWS/issues). Include the game version, ship, expected alert and what you heard. Keep passphrases, personal details and unreviewed logs out of public reports.

## Test and build

From the same PowerShell window, run the offline checks before building. The SDK test uses dummy audio and a temporary local server. You can run `audio_engine.py` separately to listen to the sounds.

```powershell
.\.venv\Scripts\python.exe rebrand_test.py
.\.venv\Scripts\python.exe selftest.py
.\.venv\Scripts\python.exe sdk_test.py
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm SCEWS.spec
```

The build produces `dist\SCEWS.exe` and a portable directory under `dist\SCEWS-v0.13.1`. Keep the portable executable and its `_internal` folder together.

## Credits and licences

Jaeger develops SCEWS with community feedback and AI-assisted programming. The project is free, with no paid features. Ship compatibility reports, documentation fixes and original audio contributions are welcome. Include the source and usage terms for any contributed audio.

Thanks to **Sokren** for [SC Telemetry Deck](https://github.com/Sokren/sc-telemetry-deck) and the schema work used by earlier SCSAM builds. This version uses [CIG's official Star Citizen SDK sc-5.0.4](https://github.com/cig-oss/starcitizen-sdk/releases/tag/sc-5.0.4).

[MIT licence for original code](LICENSE) · [SDK licence](SDK/LICENSE) · [SDK notice](SDK/NOTICE) · [Third-party notices and audio](THIRD_PARTY_NOTICES.md)

*No mission too far. No task too small.*  
— Jaeger

