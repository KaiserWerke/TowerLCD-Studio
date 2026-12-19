# TowerLCD Studio 0.29.0 — Distribution

This candidate prepares a source-based online installer for the first public beta. The Windows application, all 345 preset layouts, Designer, media, Spotify, audio, profiles and recovery code are preserved from 0.28.

## Install or update

1. Save any open designs and extract the entire ZIP into a new folder.
2. Double-click `Install.cmd` normally. Do not uninstall the previous version or run setup as administrator.
3. Leave the features you use selected. Setup obtains missing dependencies automatically. An internet connection and Windows App Installer (WinGet) may be needed. Initial advanced sensor setup may download the .NET 8 SDK and the verified Go build tool, and request administrator approval.
4. Choose Open Studio when setup finishes. Verify the LCD and CPU/GPU readings. Restart Windows to confirm startup.

Setup uses the same application-data folder and backs up the previous program. Existing compatible Python libraries and external FFmpeg tools can be reused. A responding, already approved 0.28.0 protected sensor reader is compatible with this unchanged native component and is reused when possible. If the reader is missing or fails its probe, setup offers the existing build/approval path. Skipping advanced sensor setup leaves basic Windows metrics, media and clocks available.

The source ZIP contains app code, original artwork, build instructions, source integrity manifest, tests and license documentation. It contains no Python, Qt, FFmpeg or hardware reader executables. Those dependencies are obtained on the user's computer. Existing standalone builds remain private. Running Build-Release.cmd is unnecessary for normal setup.

## What changed

- Required and optional top-level Python packages use versions recorded in the tested 0.28 Windows build. The smaller Qt Essentials package supplies the modules used by Studio. Compatible existing installations remain usable.
- Python dependencies are requested from PyPI, with package-index configuration isolated for this installation. WinGet installs missing Python and FFmpeg, and NuGet restores the hardware reader libraries. Existing verified Go archive checksum remains enforced. The source ZIP contains no cached dependency executables, wheel files or developer debug symbols.
- A source update never reuses an FFmpeg path inside the application directory it is about to replace. Missing independent FFmpeg tools are provisioned before replacing a working installation.
- Sensor setup verifies a compatible existing protected reader before requesting a new build or approval. Native helper, protected task and LCD protocol are unchanged.
- Online and private offline setup paths remain separate. The offline builder is still available for private testing.
- Attribution, licensing, versions and installation instructions are documented. See [dependency sources](docs/dependency-versions.md), [credits](CREDITS.md) and [third-party details](THIRD_PARTY.md).

## Acceptance checklist

- [ ] Update from the working 0.28 standalone installation without first uninstalling.
- [ ] Existing media library, selected designs, custom presets and automatic profiles are preserved.
- [ ] Dashboard, CPU/GPU temperatures and loads, GIF/video playback, artist/track and spectrum work.
- [ ] Automatic startup works after restarting Windows.
- [ ] No administrator prompt for a compatible working protected reader; a missing reader can be installed with explicit approval.
- [ ] Five-second audition and Designer work as before.
- [ ] Setup can be retried after correcting a failed download; a failed prerequisite does not replace the previous app.
- [ ] New installation with virtual output and optional sensors off works without the LCD attached.

Local checks passed for the source manifest, simulated fresh installation and standalone-to-source migration, failed-download preservation, protected reader reuse, package index selection, portable preset round trips, playback, profiles, presets, media encoding, protected sensor protocol, recovery and private installer staging. Twenty regression scripts passed. Full Windows setup has to be executed on Windows. One physical Tower 300 was tested by the maintainer on prior versions. Other systems have not yet been verified.

Public source publication remains subject to maintainer attribution and contribution rights confirmation. Exact offline binary corresponding-source and notices work remains separate. The online setup is the proposed first beta distribution method; it does not confer approval to redistribute arbitrary dependency binaries.
