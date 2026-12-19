# TowerLCD Studio — v1.0.0-beta.1

First public beta candidate, maintained by [KaiserWerke](https://github.com/KaiserWerke). Based on the maintainer-accepted 0.30.0 development version; publication and clean-machine beta validation remain pending.

TowerLCD Studio is a free, open-source display studio for the Thermaltake Tower 300 3.9-inch LCD.

## Included

- 345 built-in layout definitions, with clocks, telemetry, artwork-centered, retro and modern designs.
- Layer-based Designer with groups, widget library, masks, gradients, reusable styles and portable preset export, and Save as new preset for reusable custom designs.
- Image, GIF and video playback with crop, trim, speed, reverse and ping-pong tools.
- Local CPU/GPU statistics, optional advanced temperature/power/fan readings, system metrics and external frame-rate capture support.
- Windows music sessions, album artwork, optional system audio capture and audio-reactive layouts.
- Automatic application, music, time and temperature profiles; Windows sign-in playback.
- Landscape and portrait support, native output and a virtual LCD preview.
- Safe mode, backups, recovery and private-safe diagnostic export.

## Installing

Download the named Online-Setup.zip from Releases, extract all files, and double-click Install.cmd normally. Missing dependencies are obtained from their providers on your PC. An internet connection and Windows App Installer may be required. Advanced sensor setup may require a .NET SDK download and administrator permission. Existing approved compatible readers are reused when possible.

Upgrades preserve existing media, settings and custom presets. Save open designs before installation. See [installation guidance](installation.md).

## Known limitations

- Earlier builds were tested by the maintainer on one Windows 11 x64 PC with a genuine Tower 300 480 × 128 LCD. The beta is not broad compatibility certification.
- Other proprietary LCD hardware is unsupported. Windows 10 and ARM64 have not been verified.
- Sensors and their accuracy vary by CPU, GPU, mainboard, permissions and available hardware drivers. Some CPU sensors need the separately installed PawnIO driver. Unavailable values may be blank.
- Fan monitoring is read-only. FPS readings require an external supported capture source. Windows media applications may expose different track metadata; profiles and audio visualization depend on available local signals.
- Some distributions of Windows lack working WinGet or have network/administrator restrictions. Setup can fail to install missing requirements in those environments.
- Close competing LCD-control apps. A USB descriptor error or hardware connection problem is outside Studio's ability to repair.
- No code-signing certificate or independent security audit has been obtained. Do not bypass security warnings on an untrusted download.
- The initial public distribution is the online source installer. The private standalone binary is not included.

## Feedback

Use GitHub Issues for bug reports and compatibility reports. Please redact logs, screenshots and any private user identifiers. For suspected vulnerabilities, follow [SECURITY.md](../SECURITY.md).

## Acknowledgements

TowerLCD Studio retains code and credit from Kraken LCD Studio and its ttlcd attribution, and uses open-source dependencies listed in [THIRD_PARTY.md](../THIRD_PARTY.md). See the [GPL-3.0-or-later license](../LICENSE) and [credits](../CREDITS.md).
