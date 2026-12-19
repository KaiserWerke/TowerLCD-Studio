# TowerLCD Studio 0.24.0 — Release Candidate (private Windows test)

This archive is the **source update and Windows release builder**. It is not a precompiled Windows executable. The supported physical LCD remains the Thermaltake Tower 300 3.9-inch 480 × 128 kit. The working USB transport is unchanged.

## Install and validate integrated monitoring

1. Save the current design and stop Studio. Extract the full ZIP. Double-click **Install.cmd** normally (not as administrator).
2. Keep **Private hardware monitor** checked. Source RC setup reuses compatible Python/FFmpeg and provisions the Microsoft .NET 8 SDK via WinGet if needed to compile the sensor adapter. The SDK is a build-machine dependency, not a customer runtime dependency. Approve a genuine Microsoft installer prompt if shown. Internet is needed for source setup/build.
3. Before stopping the previous Studio, Setup builds a self-contained x64 helper against the official LibreHardwareMonitorLib NuGet 0.9.6. If this build fails, the old installation stays in place. The helper is not a separate LibreHardwareMonitor GUI, server, or remotely accessible service.
4. Open **Settings → Hardware monitoring & privacy**. Integrated (private) is selected by default. Select Setup assistant to check real CPU/GPU readings. Once confirmed, close the old LibreHardwareMonitor application and disable its own automatic startup or web server if you no longer need them. This update does not alter another application's settings or firewall.
5. Verify CPU and GPU temperatures/load, other sensor widgets, startup and profiles that depend on thermal readings. A missing reading stays missing. Some sensors require a compatible driver or administrator rights; this release does not auto-install kernel drivers, disable Windows protections, or silently elevate Studio. Keep the legacy local monitor only if necessary, using a loopback-only configuration and appropriate Windows Firewall restrictions.
6. The optional legacy provider uses only http://127.0.0.1:8085/data.json with redirects and proxies disabled. Private mode never opens that URL. Selecting Windows metrics only disables extra hardware monitoring.

## Build a self-contained offline Windows release

On your development PC, double-click **Build-Release.cmd** from the extracted source directory. Confirm the build dialog. It prepares an isolated Python 3.12 build environment, installs pinned PyInstaller and current required app dependencies, publishes the C# read-only adapter with its .NET runtime, and copies verified FFmpeg/FFprobe. It records the dependency versions and available wheel notices, and smoke-tests the packaged runtime/imports before writing the ZIP. The smoke test records actual private sensor protocol status (which may be unavailable on a build PC). The build may need several GB and several minutes. The exact output path is printed, and the ZIP is saved in Downloads.

On a **test Windows account/PC without Python, .NET SDK or FFmpeg installed**, extract the generated Windows x64 ZIP and double-click **TowerLCDSetup.exe** normally. The offline installer verifies the package SHA-256 inventory, validates the media binaries, uses the targeted process shutdown/transactional swap, preserves user data, creates shortcuts and registers an uninstaller. The app launches through TowerLCDStudio.exe and its accompanying _internal folder; that folder must not be separated from the executable. No customer-side SDK, Python installation, package manager, or external media tools should be needed. The same package can update an earlier source installation; old program backups are archived outside the active app.

Build files: %LOCALAPPDATA%\TowerLCDBuild\release-build.log. Installer logs: %LOCALAPPDATA%\TowerLCD\setup.log. Source setup and offline installer are separate paths; the latter exists only after successfully running the Windows builder.

## Privacy model

The integrated provider launches a standard-user, read-only helper only while sensor readings are needed. The helper accepts fixed sample/close commands on anonymous stdin/stdout pipes and exits on EOF. It does not provide an HTTP endpoint, open a listening socket, accept remote requests, change fan speeds, or write device controls. Dedicated controller discovery is disabled to avoid unnecessarily probing unrelated USB controllers. The rendering worker is the single owner; Studio uses its existing validated snapshot/lease. Independent Windows metrics continue on errors. Weather and other explicitly configured online features are unchanged; this does not claim the entire application is network-free. Existing external LibreHardwareMonitor web servers are outside Studio's control and must be disabled separately if not needed.

## Acceptance checklist

- [ ] Source update preserves all settings, media and custom presets.
- [ ] Private helper successfully builds and appears in Settings.
- [ ] CPU/GPU sensor values are real and matched to the right hardware.
- [ ] Stop the separate LHM application; integrated readings continue without accessing port 8085.
- [ ] Windows metrics only and explicit legacy mode work; no hidden fallback.
- [ ] Media playback, five-second audition, hardware orientation, Spotify and system audio work.
- [ ] Auto startup and update shutdown work normally.
- [ ] Build Release produces an unsigned Windows x64 ZIP and Setup/Studio executables.
- [ ] Offline install on a spare clean Windows PC/account with no build tools or FFmpeg; launch, sensors, media, Spotify and audio.
- [ ] Offline upgrade from prior source installation, shortcuts, restart, repair, and uninstall preserve personal files.

## Important release limitations

Linux source/simulated integration tests do not compile or run Windows .NET, PyInstaller, driver, WinGet, registry, UAC, or physical HID paths. The generated Windows binaries are not included here; they require the Windows build above. Real sensor support, driver availability, standard-user permissions and binary distribution must be validated before publishing. The build is unsigned, not a Steam-ready package or a licensed-redistribution clearance. Preserve source and all relevant license obligations (GPL, Qt, FFmpeg, LibreHardwareMonitor including driver/dependency notices). Exact FFmpeg corresponding source and third-party assets still need audit before any public distribution. A missing privileged sensor is not a license to disable Windows protection.
