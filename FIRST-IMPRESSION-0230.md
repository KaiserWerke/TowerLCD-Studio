# TowerLCD Studio 0.23.1 — First Impression

Supported physical output remains the Thermaltake Tower 300 compatible 3.9-inch LCD kit (VID 264A/PID 233D), 480 × 128. The original Thermaltake USB driver and Precision playback optimizations are unchanged.

## 0.23.1 permission-handling hotfix

A Windows process may deny a wait handle even after termination begins. Setup now verifies process exit with bounded PID/identity checks. If a previously elevated session is still running, setup stops safely and reports its PID and how to close it; it never continues replacement merely because access is denied. No installer elevation is required.

## Install/update

1. Save your current Studio design and extract the full archive to a normal folder.
2. **Double-click Install.cmd normally. Do not run as administrator.** Setup now runs for the signed-in user.
3. Select the desired components. Missing Python 3.12 is offered through WinGet before the Setup window opens. Missing FFmpeg/FFprobe are installed via the exact Gyan.FFmpeg WinGet package if media tools are selected. WinGet/App Installer and internet access are required for automated downloads. Package/source agreements must be accepted. Setup never disables hash checks or edits security settings. Optional music and audio components have separate controls.
4. Click Install/Update. Setup validates source hashes, copies and verifies a staging directory, verifies Python module imports, and prepares media tools before stopping the old app. It closes the editor normally with permission and stops only matching TowerLCD-owned processes. It backs up the previous application and metadata, then switches directories. If replacement fails, the prior app is restored.
5. Click Finish. On a new workspace, the first-run assistant will guide LCD detection, orientation, optional hardware reading checks, and choose an actual editable starter preset. Existing upgrades will not open the first-run flow or reset any layout.
6. Settings → Setup assistant can recheck the connection and sensors without changing your current design. Diagnostics → Repair startup is still available.

If WinGet is unavailable, install/update Microsoft's App Installer, or manually install 64-bit Python 3.12 and FFmpeg/FFprobe. Setup can be retried; a dashboard-only installation is possible if media installation is unchecked. Missing optional dependencies do not block the application.

New installations use a private Python virtual environment under the TowerLCD data directory. Updates reuse a working compatible environment when possible; if needed they create a private environment. Nothing is bundled as a third-party binary in this ZIP. Python package installation may take several minutes. Setup leaves a detailed local setup.log.

## Sensor assistant

The assistant reads only the local LibreHardwareMonitor endpoint http://127.0.0.1:8085/data.json; it never opens an external server, changes firewall settings, exposes a port, installs a kernel driver or changes LHM settings itself. Use the official releases link if LHM is absent, enable its local web server, enter port 8085, then check again. Existing users may already have this running. CPU/GPU aliases recognize common Intel/AMD CPUs and NVIDIA/AMD/Intel graphics names; all raw sensors are still available. For multiple GPUs, a recognized discrete adapter is preferred, with the existing Radeon RX 7600 preference preserved. Unknown readings remain missing; the assistant reports actual values and selected hardware path, not simulated probe results.

## Uninstall

Open Windows Settings → Apps → Installed apps → TowerLCD Studio → Uninstall, or use Uninstall.cmd from the installed TowerLCD folder. Setup asks before stopping playback and removes its own Windows shortcuts and registration. The active program folder is archived so custom files inside it cannot be lost. Personal settings, presets, art, backups and the reusable private Python runtime/dependencies are retained intentionally. It does not remove other applications, system runtimes, media files or LHM. The data folder is %LOCALAPPDATA%\TowerLCD.

## Test checklist (Windows)

- [ ] Extract ZIP and double-click Install.cmd **without elevation**.
- [ ] Existing Python and FFmpeg are reused without unnecessary downloads.
- [ ] Update finishes, desktop/Start menu shortcut works and previous presets/settings/profiles survive.
- [ ] Studio does not open first-run setup over an existing workspace.
- [ ] Settings → Setup assistant detects LCD and reports real CPU/GPU readings; close leaves design unchanged.
- [ ] Resume or switch profiles, try presets, play GIFs; Precision behavior unchanged.
- [ ] Startup after reboot still works and remains subject to Windows Startup Apps setting.
- [ ] Uninstall/repair tests should be done on a spare Windows account or machine, not on your only working setup unless you wish to remove it.
- [ ] Fresh installation on a spare Windows account with no Python/FFmpeg: WinGet, pip and managed runtime provisioning; first-run orientation and virtual fallback; optional dependency failure can be retried.

## Verification limits

The installer backend's staged copy, integrity validation, rollback, metadata, optional dependency behavior and uninstall preservation are covered by synthetic tests on Linux. Qt onboarding is exercised offscreen (Qt5 compatibility adapter for Qt6 code); the real hardware/Windows WinGet/COM shortcuts, App Settings registration, PowerShell bootstrap, USB detection, fresh Windows installation and registry integration still require on-device testing. This is an online setup wizard, not a signed standalone EXE or Steam-ready offline installer.
