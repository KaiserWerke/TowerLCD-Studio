# TowerLCD Studio

**Your Tower 300 LCD, your design.**

A free, open-source Windows application for the Thermaltake Tower 300's 3.9-inch LCD. Create a display that matches your PC, use live hardware statistics, play artwork and video, or switch to your favorite layout automatically.

**v1.0.0-beta.1 — Public beta** · Windows 11 x64 · GPL-3.0-or-later

Maintained by [KaiserWerke](https://github.com/KaiserWerke).

[Installation](#installation) · [Supported hardware](#supported-hardware) · [Quick start](#quick-start) · [Troubleshooting](docs/installation.md) · [Credits](CREDITS.md)

![Ten native landscape examples including Obsidian Instrument, Worldtimer, Twin Cockpit, prism meters, clocks and audio visualizers](docs/preset-preview.png)

*Actual 480 × 128 preset render samples. Values, times and artwork are illustrative.*

## Features

| Create | Personalize | Automate |
| --- | --- | --- |
| 345 built-in layout definitions | Editable widget layers, fonts and graphs | Per-game and application profiles |
| Images, GIFs and video | Gradients, glass, masks and color palettes | Music playback and time-based profiles |
| System audio visualizers | Portrait and landscape layouts | Temperature-triggered switching |
| CPU/GPU and system metrics | Five-second preset auditions | Automatic playback at Windows sign-in |
| Windows music sessions and album artwork | Portable presets and media library | Sensor and LCD recovery, safe mode |

### Music and audio

![Four music styles rendered from sample album art and fictional track metadata](docs/music-preview.png)

When supported Windows music sessions are playing, Studio can display the track, artist, album artwork and optional progress. Audio visualization reacts to local system audio when enabled. No Spotify account integration or API subscription is required for Studio's local session reader.

### Portrait orientation

![Five actual portrait preset renders at 128 by 480](docs/portrait-preview.png)

Rotate the case or change the logical LCD orientation. Studio can reflow compatible layers and preserve separate orientation variants.

## Supported hardware

| Hardware or OS | Status |
| --- | --- |
| **Thermaltake Tower 300 3.9-inch LCD accessory**, native 480 × 128 (USB HID VID 264A / PID 233D) | Tested on one physical LCD and Windows 11 x64 configuration |
| Windows 11 x64 | Initial beta target |
| Virtual LCD / Windows-recognized display | Optional for preview and testing without the physical LCD |
| Other proprietary LCD models / Windows 10 / ARM64 | Unverified or unsupported; no compatibility promise |

The LCD is accessed through Windows HID. Studio neither flashes the LCD firmware nor installs a replacement LCD driver. Close other LCD-control software before using physical output.

Advanced temperature, power and fan readings depend on your hardware and optional sensor access. Fan monitoring is read-only. Game frame-rate data currently requires a compatible external PresentMon CSV capture.

## Installation

This candidate uses the **online source installer**, a small ZIP with source code, original art and setup scripts. It obtains missing dependencies from their providers.

1. Open the repository's [**Releases**](https://github.com/KaiserWerke/TowerLCD-Studio/releases) section and download the named **Online-Setup.zip** asset.
2. Extract all files. Open the `TowerLCD` folder and double-click `Install.cmd` normally.
3. Select your features. Allow time for any required downloads. Advanced sensor setup can request administrator approval for the protected reader and missing .NET SDK.
4. Open Studio. Choose the physical LCD or Virtual LCD and select the orientation, then try a starter preset.

Internet access and Windows App Installer (WinGet) may be required. Setup obtains missing Python, FFmpeg, Python libraries and optional sensor build tools automatically. It can reuse a compatible existing installation. Some advanced CPU readings require the separately obtained official PawnIO driver, which Studio does not install automatically. Hardware monitoring can be skipped.

**Updating?** Save your design and run the new `Install.cmd`. An uninstall is unnecessary. Setup backs up the previous program and retains your settings, custom presets and media.

[Detailed installation and troubleshooting](docs/installation.md) · [Dependency versions and sources](docs/dependency-versions.md)

## Quick start

- **Home** — see the current output and playback status.
- **Presets** — browse collections, try a layout on the LCD for five seconds, customize or apply it.
- **Media** — add and frame an image, GIF or video.
- **Designer** — change layers, styles, fonts and visualizations. Click **Save as new preset** (or press Ctrl+Shift+S) to store your draft in **Presets → My presets** for reuse, without applying it to the LCD. The Editor has the same action for media-only designs.
- **Profiles** — decide which layout to show when gaming, playing music or using a particular app.
- **Diagnostics** — check startup, device connection, local sensors and recovery.

F11 opens the live fullscreen preview, Ctrl+K opens commands, and F1 opens the workspace guide.

## About the beta

The 0.29 online update passed installation and hardware checks on one PC. The 0.30 candidate passed the maintainer’s custom-preset save, reload, preservation and profile assignment checks. This beta candidate follows that accepted version with release metadata updates. Clean installations and different hardware combinations still need community testing. No independent security audit has been performed.

This first beta is intended for community testing. It does not include the separate private standalone EXE or imply permission to redistribute that binary. [Beta release notes](docs/beta-release-notes.md) list the beta contents and known limitations.

## Report an issue or contribute

If something does not work, use the repository's **Issues** tab and choose a bug report or hardware compatibility report. Include your version, Windows configuration, LCD model, and a concise reproduction. Remove personal information from screenshots and diagnostics. Use the [security reporting guide](SECURITY.md) for vulnerability reports instead of a public issue.

[Contributing](CONTRIBUTING.md) · [Privacy](PRIVACY.md) · [Changelog](CHANGELOG.md) · [Device adapter API](docs/device-api.md)

For maintainers, [GitHub release preparation](docs/github-release.md) describes generating and publishing the reviewed source installer ZIP. The private offline builder remains in source for local development only.

## License and acknowledgement

TowerLCD Studio is licensed under [GPL-3.0-or-later](LICENSE). The native LCD transport derives from [Kraken LCD Studio](https://github.com/krakenunbound/kraken-lcd-studio), with retained credit to [ttlcd](https://github.com/bekindpleaserewind/ttlcd) for protocol validation. See [CREDITS.md](CREDITS.md), [THIRD_PARTY.md](THIRD_PARTY.md), and [source provenance](docs/source-audit.md).

Studio's original customization, presets, media, monitoring and Windows integration were developed with ChatGPT assistance under the project maintainer's design direction and hardware testing.

This is an unofficial community project and is not affiliated with Thermaltake, Kraken LCD Studio, Spotify, Microsoft or Valve. Product names identify compatibility or integrations only.
