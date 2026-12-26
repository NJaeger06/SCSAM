# SCEWS changelog

## v0.13.1 - 26 December 2026 (Windows pre-release)

### Changes since v0.12.3

- Hear Coupled, Decoupled, Speed limiter on and Speed limiter off immediately, even during an active warning. Switching back replaces only that control’s previous callout.
- Hear boost alerts at 50%, 25% and 10%, plus alerts when boost becomes unavailable or returns. The first valid reading is silent. Each threshold resets five percentage points above the limit.
- Map seven new switches under **Map Toggles → Flight & boost**. All start enabled. Voice volume, individual switches and Master ACK still apply.
- Customize nine new recordings. If a pack lacks a clip, SCEWS uses the bundled recording for that line.
- Keep SDL controller input working if Windows cannot read joystick capabilities.

## v0.13.0 - 25 December 2026 (local build)

- Added coupled mode, speed limiter and boost callouts. Five boost alerts cover 50%, 25%, 10%, game lockout and recovery.
- Added seven mappable switches and nine voice pack slots. Missing clips fall back to the bundled recordings.
- Kept gear-down warning suppression unchanged. Flight messages yield to existing urgent warnings.
- Retain SDL input when the optional Windows joystick capability query raises an OS error.

## v0.12.3 - 23 December 2026 (Windows pre-release)

- Rename the project to SCEWS (Starcitizen Early Warning System), including app windows, tray menus, launcher, icon filename, build outputs and bundled warning-tone filenames.
- Update repository links and documentation. Publish the standalone EXE and portable ZIP under the SCEWS name.
- Keep portable preferences and reuse existing SCSAM per-user data when no SCEWS data folder exists. Preserve custom clips, imported voice packs, bindings and agreement memory.
- Share the legacy single-instance lock with older builds to prevent both versions playing alerts together.

## v0.12.2 - 21 December 2026

- Read button state directly as well as listening for controller events. On Windows, also check the first 32 buttons of uniquely matched USB devices through WinMM.
- Show the last pressed button in Map Toggles and ignore held switches while a controller initializes.

## v0.12.1 · 21 December 2026

### In-flight warning toggles

- Assign a key and a joystick or MFD button to each of the 13 warning switches in **Map Toggles**.
- Press once to switch a warning off or on while flying. The panel and saved settings update together, even in the tray.
- Keep existing Master ACK controls. New bindings start empty. Duplicate assignments show the name of the existing action.
- Cancel with Esc or clear individual bindings. Holding a control counts as one press.

## v0.12.0 · 20 December 2026

### Voice packs

- Switch between Vesper, RadioMale and community packs without restarting.
- Import a folder of WAV or MP3 recordings, or drop it into VoicePacks and select Refresh. The [filename guide](VOICE-PACKS.txt) lists all 12 warnings.
- Use partial packs in any language. Vesper fills gaps when a recording is missing or unreadable.
- Preview and override individual sounds. Overrides follow you across packs. Clear one to restore the current pack's recording.
- Remember the selected voice and custom clips across restarts. Keep altitude calls and tones independent of pack selection.

### Verification

Offline tests covered pack switching and import, missing files, persistence, the control panel, telemetry reconnects, landing gear transitions and shields. Live flight testing confirmed low, critical and down shield callouts and quiet shield regeneration.

## v0.11.3 · 19 December 2026

- Suppress Obstacle, collision and proximity beeps, and Pull Up with its woop while landing gear is deployed.
- Keep airborne Sink Rate and altitude calls available and restore warnings for current hazards on retraction.

## Earlier milestones

- **v0.11.x** moved to the official Star Citizen 5.0 Telemetry SDK and in-game telemetry settings. Added automatic connection and manual session passphrases.
- **v0.10.x** introduced the cockpit control panel, configurable alerts, audio controls, keyboard and controller acknowledgement, custom sounds and saved preferences.

