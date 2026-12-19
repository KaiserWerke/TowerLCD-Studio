# TowerLCD Studio — Packaging Workshop (historical 0.25.x notes)

For the current version see [OPEN-SOURCE-0280.md](OPEN-SOURCE-0280.md). **PRIVATE DEVELOPMENT BUILD.** This version is the packaging step toward v1.0, not a public release. The working v0.24.2 physical USB transport, preset libraries, and protected sensor implementation remain the reference baseline.

## Sensor upgrade hotfix 0.25.2

The 0.25.1 compiled successfully on the development PC but upgrading its protected sensor configuration failed in Windows PowerShell 5.1: File.Replace received an invalid backup pathname. This update passes an actual, unique backup path within the protected reader directory. It preserves the previous pointer if the task update fails, and does not delete a reader that a failed rollback might still reference. No changes to LCD transport, monitoring protocol, permission boundaries or user data. The Windows builder now runs a temporary-file test of first installation, upgrading, backup and rollback with the real Windows PowerShell before expensive compilation. Use the existing compiled 0.25.1 for the one-time manual pointer-backup workaround, or build 0.25.2 for the permanent correction.

## Build hotfix 0.25.1

Internal Designer workflow module renamed to tower_workflow to avoid an unrelated PyInstaller hook for the existing third-party workflow package. All project imports follow the new name. The builder also scopes ordinary same-name hook collisions to the verified source module without altering dependency packages. Existing build cache is reused. Extract into a new folder rather than merging with v0.25.0. No changes to preset data or LCD transport.

## Create your first standalone installer

On your existing Windows x64 development PC:

1. Save your work in Studio, extract the entire developer ZIP into a new folder.
2. Double-click **Build-Release.cmd normally** (do not Run as administrator).
3. Approve the build confirmation. The isolated build environment downloads Python wheels and builds native sensors using the .NET 8 SDK and cached verified Go toolchain; no ordinary Studio settings are changed. Missing SDK/media tools may be offered through Windows Package Manager. Have internet access and at least 6 GB free on the system drive; first build may take several minutes or longer.
4. Wait for the build window to say **Private installer built**. In Downloads, look for **TowerLCD-Studio-v0.28.0-Private-Build-...**. The folder contains:
   - **TowerLCDSetup.exe** — the single installer executable, with the checked payload embedded.
   - **TowerLCD-source.zip** — verified Studio source and build instructions.
   - **build-report.json**, **SHA256SUMS.txt**, **build-inventory/** — private audit and test artifacts.
   - The release checklist and privacy notes.

Do not run Install.cmd instead if your goal is to test the standalone executable. That file is the old developer/source installer. Building does not install over your existing Studio; the actual setup executable is the separately approved next step. The builder does not activate a physical LCD or start the protected sensor task.

## Test the actual installer

Run **TowerLCDSetup.exe** normally. It embeds the Python runtime, Qt GUI, required hardware/media libraries, FFmpeg and FFprobe, and the compiled protected sensor helper. End users should not need Python, Go, the .NET SDK, FFmpeg, or WinGet for these bundled components. Windows may warn about this unsigned private test binary; do not disable Defender, SmartScreen, Secure Boot, or other protections. If Windows blocks it, report the warning.

- Verify installation over a source build keeps all settings, libraries, presets and automatic profiles.
- Select hardware monitoring if you want temperature readings. The standard Studio process does not require administrator access. One administrator approval installs the isolated sensor reader (an update/removal of that reader needs approval again). A Windows account without administrator rights can leave this option unchecked and still use dashboards with basic Windows metrics, media, clocks and virtual LCD. No legacy HTTP server is enabled by opting out.
- Some hardware requires a separately installed PawnIO driver, including certain CPU temperature sensors. Setup does **not** silently install a kernel driver, change firmware, or disable any Windows security controls. If necessary, obtain the driver from its official site https://pawnio.eu/ following its instructions. Existing working installations need no driver change. Not all sensors and systems are supported.
- Restart and confirm playback without another approval. Verify temperatures and a five-second audition.
- On a disposable test account or VM, verify installation with no Python, SDK, FFmpeg, or external LibreHardwareMonitor, including with networking disabled. Test both opting out of monitoring and the approved protected helper on a compatible administrator account. Hardware tests still need the real Tower 300.

The setup verifies the internal payload before replacing the existing application and preserves the personal folder. Windows Installed apps uses the small included maintenance executable rather than another copy of the large installer. Uninstall archives the active program and leaves personal settings/media/backups, which means it may not free all program storage immediately.

## What counts as a successful build?

Build-PC smoke tests must pass: native runtime imports, representative orientation rendering, offline FFmpeg frame rendering, setup UI runtime, integrity of the embedded archive and the maintenance application. The non-elevated sensor protocol is also probed, but missing temperatures on a build PC are not a build failure. The result records that full hardware validation is pending. Build checks do not prove the Windows task works on every system.

If the build stops, send the exact error and the build log at:
**%LOCALAPPDATA%\TowerLCDBuild\release-build.log**

## What remains before public release?

This unsigned development binary is not cleared to publish. We still need clean Windows validation, real hardware testing beyond your one PC, exact dependency licenses and corresponding source, artwork/font provenance, installer signing or a clear unsigned-distribution approach, and GitHub distribution review. See PUBLIC-RELEASE-CHECKLIST.md. Do not upload this preview publicly merely because it builds.
