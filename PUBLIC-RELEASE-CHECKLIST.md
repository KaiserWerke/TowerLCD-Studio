# TowerLCD Studio — v1.0 release gate

Baseline: the project maintainer confirmed Assurance v0.26 and Polish v0.27 on one Windows PC. This is not broad compatibility certification. v0.28 private Windows build and acceptance checklist passed on the maintainer’s PC. v0.29 online installation accepted by the maintainer on the same Windows PC; clean-PC and additional hardware checks remain pending. v0.30 source-package update and six custom-preset acceptance checks passed on the maintainer’s PC. v1.0.0-beta.1 is the next source-release candidate; final publication and contribution-rights approval are pending.

## A. Private installer — on your PC

- [x] Assurance recovery checklist in ASSURANCE-0260.md completed on the development PC.
- [x] POLISH-0270.md workspace accepted by the maintainer.
- [x] OPEN-SOURCE-0280.md private candidate acceptance (maintainer-reported).
- [x] DISTRIBUTION-0290.md online candidate acceptance (maintainer-reported).
- [x] 0.30 installation and six custom-preset acceptance checks (maintainer-reported; GitHub publication not yet approved).
- [x] Standalone-to-online update accepted by the maintainer; stale FFmpeg path regression test passed.

- [ ] Windows PowerShell sensor pointer first-install, replacement and rollback regression test passes (runs before compilation).
- [ ] Build-Release.cmd finishes and produces a single TowerLCDSetup.exe.
- [ ] build-report.json says embedded setup, runtime and maintenance smoke tests passed.
- [ ] Double-click setup normally; one-time administrator prompt is confined to the protected sensor reader.
- [ ] No missing package, DLL, Python, Go, .NET SDK, or media tool prompt in the standalone installer.
- [ ] Existing library, custom presets, layouts and profiles preserved.
- [ ] Existing playback autostart returns after restart.
- [ ] CPU temperature/power/frequency and GPU metrics match the previously validated v0.24.2 behavior.
- [ ] Media-only preview, GIF/video, dashboard, music visualization, portrait/landscape and five-second audition work.
- [ ] Normal appearance theme switching, 1440p workspace, full-screen virtual LCD.
- [ ] No new repeated UAC prompt, web server, unnecessary processes or noticeable performance regression.

## B. Clean PC / disposable Windows VM

### Initial online beta

- [ ] Fresh Windows 11 x64 installation with working WinGet and internet, without Python or FFmpeg already installed.
- [ ] Setup provisions dependencies, offers optional advanced hardware reader, and runs as current user.
- [ ] Test skip-sensor setup on a standard account and optional approved sensor setup on an administrator account.
- [ ] Verify backup, first-run virtual playback and startup after reboot.
- [ ] Test another owner when available. Label the project public beta and state that only one physical LCD/PC configuration has been tested so far.

### Separate offline build (private until binary review)

- [ ] Windows 11 x64 fresh account, no Python/FFmpeg/.NET SDK/WinGet dependencies, external LibreHardwareMonitor absent; standalone installation works with network disconnected.
- [ ] Standard account: skip hardware monitoring; virtual LCD, media and basic Windows metrics work.
- [ ] Administrator account: protected task installs, account SID and task access controls remain restricted, and starts only its fixed executable on demand.
- [ ] Without PawnIO: missing CPU temperatures are unavailable, not a fabricated 0°C value or failed Studio startup.
- [ ] Supported PawnIO setup where needed, followed by correct temperatures; no driver bypass, no silent driver installation.
- [ ] UAC canceled: previous installation remains usable, or return to options and install without advanced hardware monitoring.
- [ ] Hardware absent and USB disconnect/reconnect; preview and playback recover.
- [ ] Sleep/resume, lock/unlock, reboot, long gaming session, streaming/video, and music autoplay behavior.
- [ ] Install with a non-English Windows account and spaces in username/path.
- [ ] Verify source-to-bundled update, bundled-to-bundled update, close-editor refusal and damaged archive rejection.
- [ ] Windows Installed apps opens the small maintenance program; uninstall removes owned shortcuts, protected reader and task, and preserves personal data. Shared driver is left alone.
- [ ] Validate Windows 10 only if we intend to advertise that OS; verify supported OS versions and hardware-specific requirements.
- [ ] Test another Tower 300 LCD owner and at least one additional CPU/GPU configuration. Do not advertise other LCD models.

## C. Open-source and content review (source channel first; offline binary separate)

- [x] Verified the retained Kraken controller against the supplied original ZIP, retained original GPL license, and added the upstream attribution and modification date. See docs/source-audit.md and docs/kraken-transport.patch.
- [x] Source archive review found no bundled third-party artwork, personal data or system font binaries. Portable export now uses custom font names by default and prompts before explicitly embedding font files.
- [ ] Confirm rights to each included contribution and any future shared art/font files. The maintainer is responsible for permission to redistribute contributions; asset gating does not determine copyright.
### Separate offline executable obligations

- [ ] Audit the actual built executable's dependencies, not merely development requirements. Build-inventory captures wheel versions and available notices, package lock and NuGet notices, Go license and FFmpeg information. Resolve any missing notices and exact license terms.
- [ ] FFmpeg and FFprobe: review the exact binaries, versions, build flags, linked libraries and corresponding source/build scripts; supply required complete corresponding sources and licenses, or use a deliberately reproducible redistribution-reviewed build. Do not publish an arbitrary local gyan.dev build based on a general upstream source link.
- [ ] Qt/PySide6, Python, Pillow, WinRT, psutil, pywinusb, NumPy, PyAudioWPatch, tzdata, PyInstaller and bundled DLLs: verify licensing and actual corresponding source / notices obligations.
- [ ] LibreHardwareMonitorLib, .NET self-contained libraries, NuGet transitive packages, native Go launcher and any included driver modules: verify notices and required source. PawnIO driver is deliberately not bundled; verify any modules shipped by the library and whether additional terms apply.
- [ ] Validate exact TowerLCD corresponding source archive and build scripts for each released binary. Maintain accessible sources, notices, and rights to modify/redistribute under applicable GPL terms. Avoid DRM or contractual restrictions that prevent exercise of those license rights. Review final terms with a qualified licensing professional if needed.
### Source package and public presentation

- [x] Documented the online dependency sources and baseline versions. The source archive includes no third-party executable payload.
- [x] Recreated geometric icon/image-state artwork from documented drawing source; no external images are inputs. Added explicit non-affiliation wording.
- [ ] Maintainer confirms preferred public credit and permission to distribute their contributions/photos.
- [x] Updated candidate privacy notes and security reporting guidance, including opt-in weather, legacy localhost and portable-package risks. No absolute security claim.
- [ ] Code signing decision, test Defender/SmartScreen handling, publish checksums, malware scan. Do not tell customers to disable Windows protections.
- [ ] Document known limitations, required privileges and potential hardware-driver/anti-cheat compatibility. Do not promise arbitrary hardware sensor or game FPS availability.

## D. Free GitHub release

- [ ] Create the repository with the maintainer's chosen account and final public credit. Review the source and intended public visibility before publishing.
- [x] Prepared the public-facing README, native landscape, portrait and music render examples, supported hardware, installation/troubleshooting and contribution instructions.
- [x] Prepared the source-only package generator and checksum artifact workflow.
- [x] Prepared the first-beta release notes and hardware compatibility report template.
- [ ] Maintainer approves public README and chosen credit. Real hardware photographs are optional; all current preview images are labelled renderer samples.
- [ ] Keep private configuration, logs, and personal media out of the repository.
- [ ] Tag the initial public beta and attach the reviewed online installer source ZIP, release notes and checksum. Attach offline release binaries only after their separate redistribution and corresponding-source review.
- [ ] Publish checksums and release notes; test downloads and installation on a clean Windows PC.
- [x] Prepared issue templates and non-publishing checks workflow; supported hardware and non-affiliation documented.
- [ ] Enable private vulnerability reporting and run the checks on GitHub once repository exists.
- [ ] Steam distribution is out of scope for the planned free GitHub release.

## Reference links

- GNU GPL v3: https://www.gnu.org/licenses/gpl-3.0.html
- GNU GPL FAQ: https://www.gnu.org/licenses/gpl-faq.html
- Kraken attribution: https://github.com/krakenunbound/kraken-lcd-studio
- FFmpeg license: https://ffmpeg.org/legal.html
- Qt for Python license information: https://doc.qt.io/qtforpython-6/licenses.html
- LibreHardwareMonitor: https://github.com/LibreHardwareMonitor/LibreHardwareMonitor
- PawnIO official repository: https://github.com/namazso/PawnIO
- PawnIO downloads: https://pawnio.eu/
