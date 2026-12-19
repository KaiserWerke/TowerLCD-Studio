# Installation, updates and troubleshooting

## Internet installation and private standalone testing

- The **online installer** (`Install.cmd`) automatically provisions needed dependencies on the machine with user consent. Internet access and Windows App Installer (WinGet) may be required. For a new advanced sensor reader, setup may download .NET 8 SDK and Go after the user selects hardware monitoring. Previously approved compatible readers can be reused.
- The **private standalone builder** (`Build-Release.cmd`) uses Python 3.12 x64 and downloads build dependencies, FFmpeg, .NET 8 SDK and the verified Go toolchain as necessary. Allow at least 6 GB free on the system drive. The built installer contains its runtime; a target PC should not need Python, FFmpeg, Go, or the .NET SDK installed separately.
- The built installer is unsigned and private. Do not publish it or bypass Windows security warnings. See the public release checklist.

Both installers run normally as the current Windows user. Advanced sensor setup may require administrator approval for the reader and missing .NET SDK. Studio playback itself runs without elevation. If you cancel permission or dependency installation, you can retry with advanced sensors unchecked. See [dependency sources](dependency-versions.md).

## Updating

Save your design. Extract the whole new source ZIP into a new directory. Run the appropriate installer. It verifies the package, stops owned Studio processes, backs up the old app and retains personal media and settings. Do not uninstall first. If the installer cannot close a process, use the error message and Diagnostics; do not kill unrelated processes.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| LCD stuck on an old picture | In Devices confirm Physical output, press Reconnect. Close any other LCD-control utility and check Diagnostics. |
| Device not detected | Check Windows Device Manager, internal USB connection and device VID/PID. A USB descriptor error is a hardware/enumeration problem; Studio cannot repair firmware. |
| CPU temperature missing | Check the advanced sensor provider and permission in Settings. Some CPUs need the official PawnIO driver. Missing readings may be unavailable; CPU load can still work. |
| Spotify profile not activating | Check Music settings and current Windows media session. Enable the profile; other priority rules may take precedence. |
| Audio spectrum not moving | Enable system-audio capture, ensure the playback endpoint is active, and check visualization sensitivity. |
| Preset preview differs from LCD | Gallery uses sample data, not live readings. Try on LCD temporarily or view F11. Applied profile rules may override the manual display. |
| Application starts but playback doesn't | Diagnostics: check safe mode, output selection, playback status and Startup repair. |
| Builder fails | Review `%LOCALAPPDATA%\TowerLCDBuild\release-build.log` locally. Share only reviewed excerpts. |

If hardware is unavailable, select Virtual LCD to test designs safely without USB writes.

## Logs and removal

Local data resides under `%LOCALAPPDATA%\TowerLCD`. Use Diagnostics' private-safe report instead of unredacted logs when asking for help. Back up important media and designs before any maintenance.

Windows Installed apps opens the current uninstaller. It removes installed application files and owned shortcuts/task, while preserving user data and shared dependencies. Delete retained personal data only when you intentionally no longer need it.
