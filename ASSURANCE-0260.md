# TowerLCD Studio 0.26.0 — Assurance

Private development update toward a free GitHub release. The previously tested v0.25.1 standalone installer and v0.25.2 PowerShell pointer replacement correction are the baseline. The actual Windows release must be rebuilt and tested.

## Install the standalone update

1. Save edits and extract the entire source ZIP into a new directory.
2. Double-click **Build-Release.cmd normally**. It reuses the existing build environment and first runs the Windows sensor-pointer regression test from the previous hotfix.
3. Wait for the new **TowerLCD-Studio-v0.26.0-Private-Build-…** directory under Downloads. Run its **TowerLCDSetup.exe normally**, not as administrator. Approve one UAC prompt for the private sensor update if selected.
4. Do not uninstall first. The installer retains user data and backs up the installed program. The build does not overwrite your working version until you run Setup.

The source-only Install.cmd is not the standalone installation test. Do not distribute the private, unsigned build before license, dependency, artwork and clean Windows validation.

## Assurance

- Existing automatic HID reconnect and sleep/resume watchdog remain in place. A short period of failed USB enumeration is not a reason to quit safe playback permanently; the engine retries at bounded intervals. No device protocol or physical panel frame format changed.
- Three worker exits, launch failures or watchdog timeouts within 120 seconds activate persisted safe mode; long sleep and manual reconnect are not counted as crashes. Three successive configuration/other playback errors without successful output also invoke safe mode. USB busy/disconnect and media-classified failures continue ordinary retries.
- In safe mode the supervisor and tray stay running, but the background worker stops and releases its USB handle, media decoder, music/audio capture and sensor requests. The physical panel can retain its last image. Safe mode does not alter settings, profiles, output selection or startup. Exit it explicitly in Diagnostics, Home, the tray or Recovery tools. Normal playback respects the saved pause state.
- The tray includes independent **Recovery tools**, using a minimal Tk window that does not load Qt Designer. If the main editor raises during startup, the launcher opens Recovery after releasing the normal Studio instance guard. Close Studio before independent recovery. This cannot fix a broken executable, missing bundled Tk or native OS-level crashes.
- Existing rolling configuration snapshots are checksum-verified before restoring or loading a backup. Restore retains a raw safety copy; a damaged latest snapshot will not be used as a fallback. Original media are not backed up by this feature.
- Diagnostics can reset the interface layout/theme, automatic profile rules, or current applied design/draft separately. Reset waits for explicit approval, saves exact prior affected configuration files and closes Studio to reload. The current-design reset pauses playback and loads a standard dashboard. Preset collections, media, device selection, sensor provider and startup remain intact. Other display workspaces are not reset. Safety copies are retained in the backups directory; use normal configuration snapshots for ordinary restoration.
- Diagnostics checks device detection without opening USB, hashes all installed manifest-listed program files asynchronously, and launches a user-selected trusted original setup executable for repair. It does not download, auto-execute, or modify binaries by itself. Hash comparison is not a signature, malware scan, or check of unlisted extra files.
- The performance card shows measured P95 decode, render, and encode/output/mirror timings, slowest measured stage, overrun proportion and total process working set. It does not attribute time to individual widgets. No periodic per-layer instrumentation or render quality changes were introduced.
- Copy/save a shareable technical JSON report. It uses an allowlist of numerical readings/status categories: no raw logs, file paths, usernames, profile/song titles, rule text, process IDs, or network identifiers. Nothing automatically uploads. Raw logs and local backups may contain personal file paths; review before sharing.

## Acceptance checklist

- [ ] Update from v0.25.1 normally with the corrected protected pointer step; previous settings and sensors intact.
- [ ] After reboot, CPU/GPU readings, GIF/video, Spotify, system audio, profile switching, both orientations and five-second auditions still work.
- [ ] Unplug/reconnect LCD USB carefully; reconnect without editing settings; sleep/resume Windows.
- [ ] Enter safe mode in Diagnostics; within a few seconds the worker stops, CPU falls, and the tray stays available. Exit and confirm saved design and automation resume.
- [ ] Kill only the background worker identified in Diagnostics once; it restarts. Three genuine rapid failures should activate safe mode. Exit it explicitly when ready.
- [ ] With Studio closed, open Recovery tools from tray; check that snapshots are visible and safe mode can be toggled. Do not reset or restore a valuable design just to test; use a disposable test profile or backup first.
- [ ] Back up now; select a snapshot and restore on a test configuration. Confirm reload and safety copy. Try selective resets only on a disposable test account.
- [ ] Check installed files: all manifest-listed files verified. USB detection agrees with Devices. Repair by selecting the original same-version installer; personal files preserved.
- [ ] Copy/save report and inspect for privacy. CPU/RAM/P95 stage timings update; stale worker samples disappear.
- [ ] Check Dark, Light, Follow Windows on 1440p. No new UAC prompts except protected reader installer approval.

Portable tests cover crash-window decisions, a real mock supervisor with killed worker processes, safe mode persistence, byte-preserving resets and backup integrity, release integrity, synthetic path/title leakage, and existing playback tests. Windows HID and protected task operation must be verified by the actual user. The independent recovery window and Qt layout require Windows/UI testing.
