SCEWS v0.13.1 for Windows x64 | Star Citizen Alpha 5.0.0

Independent, unofficial cockpit audio assistant. Neither RSI nor Cloud Imperium
Games endorses or supports SCEWS. Warnings may be inaccurate, delayed or missing.
Support and privacy contact is NJaeger06 at https://github.com/NJaeger06/SCEWS/issues.
Never post passphrases, personal data or unreviewed logs.

Flight callouts in v0.13.1
Use Map Toggles > Flight & boost for the coupled mode and speed limiter pairs,
plus separate 50%, 25%, 10%, unavailable and available boost announcements.
Coupled mode and speed limiter changes play over any warning, even if both
change at once. A reversal replaces only that control's previous announcement.
Both use the voice volume and stop on Master ACK.
All seven switches start on. Voice packs can override all nine recordings.
The first sample after connection is silent. Boost thresholds rearm after
recharging five percentage points above each limit.

Rebrand in v0.12.3
SCEWS means Starcitizen Early Warning System. The app, tray, launcher, icon
filename, build configuration and bundled tone filenames use the new name.
Download SCEWS-v0.13.1.exe or SCEWS-v0.13.1-Windows.zip from
https://github.com/NJaeger06/SCEWS/releases/tag/v0.13.1
Run the EXE directly or extract the complete Windows ZIP.
For the ZIP, extract everything and run SCEWS-Portable.exe beside _internal.
Existing installations reuse %LOCALAPPDATA%\SCSAM when no SCEWS data folder
exists. This keeps settings, custom sounds, imported packs and agreement memory.
New installations use %LOCALAPPDATA%\SCEWS. Portable settings still take priority.
Logs are named SCEWS.log in the active data folder's Logs directory.
Exit any older SCSAM instance before starting SCEWS; they share an instance lock.

Controller checks in v0.12.2
Open MAP TOGGLES. Tap a spare controller button before selecting a cell.
Check Last press for the device name and button number. Release, select the
controller cell and press again. Allow a moment after plugging in a device.

Warning toggles in v0.12.1
Choose MAP TOGGLES under WARNING SYSTEMS or MAP CONTROLS under MASTER ACK.
Click a cell and press a key or joystick / MFD button. Esc cancels capture.
Clear removes one binding. Done returns to the panel. New slots start empty.
Each warning accepts both a key and a button. Existing Master ACK bindings
stay assigned. Clear or change an existing assignment before reusing it.

Press once to switch off, again to restore. Mappings and switch positions
save automatically. Shortcuts stay active in the tray. They pass through to
other apps, so choose unused inputs and avoid keys you use for chat.
Proximity controls the early beeps. Collision controls the urgent Obstacle
alert separately. Master ACK only acknowledges current warnings.

Voice packs in v0.12.0
Open VOICE PACKS & CUSTOM SOUNDS. Switch between Vesper and RadioMale or
use Import folder for another voice or language. To install by copying,
click Open VoicePacks, drop in a folder, click Refresh and choose its name.
Use Filename guide for the 21 WAV/MP3 names, or see VOICE-PACKS.txt.
Individual overrides stay active across packs and restarts. Clear override
restores one sound from the current pack. Vesper covers missing lines.
Altitude calls, warning tones, toggles and bindings remain independent.

Landing gear in v0.11.3
When telemetry reports deployed gear, SCEWS immediately stops Obstacle,
collision and proximity beeps, and the Pull Up voice and woop. Sink Rate and
altitude callouts keep their existing settings and priority while airborne.
As soon as retraction starts, current hazards can sound again. Deploying,
unknown or missing gear readings use normal warnings. Touchdown behaviour
is unchanged.

Connect
1. Exit older SCEWS versions from the system tray. Extract the full Windows ZIP.
   Keep _internal beside SCEWS-Portable.exe and run SCEWS-Portable.exe.
2. In Star Citizen, open Options > Comms, FOIP, VR & Head Tracking.
   Choose Local Only for Local Services Access and Yes for Game Telemetry.
   Leave Game Telemetry Actions and Debug Info off.
3. In SCEWS choose TELEMETRY > AUTO CONNECT once. This saves only your choice.
   Each time SCEWS connects, it checks which Windows process is listening at
   127.0.0.1:2942. For Bin64/StarCitizen.exe it reads GameTelemetryPassphrase
   from USER/Client/0/Profiles/default/attributes.xml in that installation.
   You can start SCEWS before the game. DISCONNECT turns off Auto Connect.
4. For manual entry, copy Game Telemetry Passphrase from Star Citizen, paste
   it in TELEMETRY and click CONNECT. This also turns off Auto Connect.
   Never enter your RSI password. If Windows cannot identify the game process,
   or the profile is missing or out of date, use this manual option.
5. Standby means frames are arriving without a controlled vehicle. Take the pilot
   seat and look for Monitoring, shield charge and Power/Gen/Emit indicators.

Security and troubleshooting
SCEWS uses the local gRPC stream at 127.0.0.1:2942. The game service is unencrypted.
Keep it local. No gameplay actions are sent. No game files, registry settings or
Windows environment settings are changed. You do not need the old 4.10 setup.
The passphrase stays in memory only during use. SCEWS forgets it when rejected,
on TELEMETRY > DISCONNECT or on exit. Closing to the tray keeps it active.
No raw telemetry frames or passphrases are written to logs. Diagnostic logs
record connection status and errors in the active data folder\Logs (up to four
files of about 1 MB). After quitting, delete those files to remove diagnostics.
Delete settings.json, CustomSounds or agreement_version.txt only if you wish
to reset preferences, imported sounds and agreement memory respectively.
Remove imported packs from VoicePacks to delete them. The game can revoke a passphrase with Regenerate. This affects other clients too.

If SCEWS is waiting for its first frame, the local server is reachable but
warnings are not active yet. Check Game Telemetry in the Comms tab. If it is
already Yes, switch it off, then back on. Leave Game Telemetry Actions off.
SCEWS waits up to 90 seconds for the first frame before retrying. Select
AUTO CONNECT again to retry immediately when using automatic mode.
After streaming starts, five seconds without a fresh frame silences warnings
and resets tracking. Temporary outages retry after three seconds. A rejected passphrase is not resent.
In automatic mode SCEWS waits for an updated profile value. In manual mode
open TELEMETRY to enter a new passphrase.
If the server is unavailable, check that the game is running with Game Telemetry
enabled. No administrator access is needed. See https://developers.robertsspaceindustries.com/sc/sdk/5.0.0/telemetry/

Controls
Uncheck Voice, Warning Tones or Radar Tone to mute that channel without losing its level. Custom previews use the same controls. Pull Up uses Warning Tones for the woop and Voice for the callout.

Voice-only shield warnings use overall shield level while powerplants, generators and emitters are on.
Low 30%, critical 15%, down 0%. Only downward crossings trigger after 180 ms confirmation.
Recovery cancels queued warnings. Each threshold rearms after recovery by 2 percentage points.
Power loss or missing data resets tracking. The first valid reading is silent.

Power/Gen/Emit shows powerplants, shield generators and shield emitters.
All three must report ON. Live testing confirmed the three shield callouts and quiet regeneration. A missing reading resets shield tracking.
The SDK reports overall shield charge as a fraction from 0 to 1.

First launch
Master 60%, Voice 30%, Warning 30%, Radar 30%.
Sink rate, altitude callouts and low fuel start off. Other warnings start on.
Changes save immediately. Closing the window hides it if the tray is active.
Choose Exit SCEWS in the tray to quit fully.

Preferences
New installations use %LOCALAPPDATA%\SCEWS\settings.json and CustomSounds in that folder.
Existing installs may keep using %LOCALAPPDATA%\SCSAM as described above.
For portable use, an existing settings.json beside SCEWS.exe takes priority. To keep older preferences, copy the old settings.json and any CustomSounds folder beside the new EXE before launch. To use new defaults, launch in a fresh folder without an older settings.json or previously saved per-user preferences.
The source version uses settings.json beside settings.py.

Bingo Fuel (off by default) requires engine power and positive hydrogen at or below 20% for 0.5 seconds. It rearms at 22% or after shutdown. Zero cannot be distinguished from missing fuel in this schema and is ignored.

SDK and credits
Earlier versions used schema resources from Sokren's SC Telemetry Deck (MPL-2.0).
https://github.com/Sokren/sc-telemetry-deck
This version uses CIG's Star Citizen SDK sc-5.0.4 for Alpha 5.0.0.
https://github.com/cig-oss/starcitizen-sdk/releases/tag/sc-5.0.4
The SDK directory includes the unmodified api.proto and types.proto, version
information, original LICENSE and NOTICE. SCEWS compiles the definitions into
telemetry.desc and implements a read-only Python client. RSI materials remain
under the Star Citizen Developer Terms and Licence. Free, noncommercial use.
The SDK viewer, game artwork and SDK binaries are not distributed.

Source build
Use 64-bit Python 3.12 with Tk on Windows. From the source folder run
  python -m pip install -r requirements.txt pyinstaller
  python rebrand_test.py
  python selftest.py
  python sdk_test.py
  4_Build_EXE.bat

The descriptor is supplied. To regenerate it with protoc 30.2, run
  protoc -I SDK/proto --include_imports --descriptor_set_out=SDK/telemetry.desc sc/game/telemetry/v1/api.proto

dist\SCEWS-v0.13.1 contains the portable build. dist\SCEWS.exe is a single-file
alternative that needs a working Windows temp directory for Tcl/Tk extraction.
If it reports an init.tcl error, use the portable folder instead.
Pass --self-test to either executable to use dummy audio and a temporary local
test server. Exit code 0 and "SDK self-test passed" in SCEWS.log indicate success.
No game or real passphrase is required.

