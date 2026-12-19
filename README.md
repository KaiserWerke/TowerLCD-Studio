# TowerLCD Studio

**Your LCD, your design.**

A free, open-source alternative to TT RGB Plus for the Thermaltake 3.9-inch LCD Screen Kit (AC-073-OO1NAN-A1).

TowerLCD Studio is a Windows application that gives you creative control over your PC's LCD screen. Design custom hardware monitoring dashboards, display images and animations, visualize music, or automatically switch between your favorite layouts depending on what you are doing on your computer.

Featuring integrated hardware monitoring designed for AMD, NVIDIA and Intel hardware, without requiring the standalone LibreHardwareMonitor application or its web server.

Designed for the Thermaltake 480 × 128 LCD and tested on the Tower 300. The same LCD accessory is also officially compatible with the Tower 250, Tower 600, Ceres 300, Ceres 330 and TR100. Community testing on those configurations is welcome.

**v1.0.0-beta.1 — Public beta** · Windows 11 x64 · GPL-3.0-or-later

Maintained by [KaiserWerke](https://github.com/KaiserWerke).

[Download](https://github.com/KaiserWerke/TowerLCD-Studio/releases) · [Installation](#installation) · [Supported hardware](#supported-hardware) · [Quick start](#quick-start) · [FAQ](#frequently-asked-questions) · [Troubleshooting](docs/installation.md) · [Credits](CREDITS.md)

![Ten native landscape examples including Obsidian Instrument, Worldtimer, Twin Cockpit, prism meters, clocks and audio visualizers](docs/preset-preview.png)

*Actual 480 × 128 preset render samples. Values, times and artwork are illustrative.*

## Why TowerLCD Studio?

TowerLCD Studio began as a personal project after experiencing repeated reliability and customization problems with TT RGB Plus on the Thermaltake Tower 300 LCD.

The goal is to provide an independent, flexible and visually expressive alternative for LCD customization, combining hardware monitoring, personal media, music visualization and intelligent automatic profiles in one application.

- Free and open-source
- No subscriptions
- No account required
- Extensive dashboard customization
- Integrated AMD, NVIDIA and Intel hardware monitoring
- Automatic playback at Windows sign-in
- Local hardware monitoring without a required web server
- Local music session integration
- Community-driven development

TowerLCD Studio is focused on LCD customization rather than replacing every RGB lighting or fan-control feature of TT RGB Plus.

## Features

| Create | Personalize | Automate |
| --- | --- | --- |
| 345 built-in layout definitions | Editable widget layers, fonts and graphs | Per-game and application profiles |
| Images, GIFs and video | Gradients, glass, masks and color palettes | Music playback and time-based profiles |
| Real-time system audio visualizers | Portrait and landscape layouts | Temperature-triggered switching |
| CPU/GPU and system metrics | Five-second preset auditions | Automatic playback at Windows sign-in |
| Windows music sessions and album artwork | Portable presets and media library | Sensor and LCD recovery, safe mode |

### Custom dashboard designer

Create your own LCD designs or customize existing presets.

- Editable text, fonts, colors and transparency
- Custom graphs, gauges, meters and hardware monitoring widgets
- Layer grouping, ordering and alignment
- Gradients, glass effects, masks and blending
- Custom color palettes and reusable styles
- Portrait and landscape layout variants
- Save custom designs as new presets
- Import and export portable presets

Choose from modern instrument panels, retro digital displays, clocks, minimal dashboards, decorative designs and media-focused layouts.

### Music and audio

![Four music styles rendered from sample album art and fictional track metadata](docs/music-preview.png)

When supported Windows music sessions are playing, Studio can display the track, artist, album artwork and optional progress.

Audio visualization reacts to actual local system audio when enabled, including customizable frequency bars, waveforms, circular spectrums and meters.

Automatic music profiles can switch the LCD to a music-focused design when playback begins and restore the appropriate profile when playback ends.

No Spotify account integration or API subscription is required for Studio's local session reader.

### Automatic profiles

Customize your LCD according to what you are doing on your computer.

- Individual games
- Creative applications
- Desktop and idle activity
- Watching supported streaming services
- Music playback
- Time-based schedules
- CPU and GPU temperature conditions

Profiles can use different presets, application rules, priorities, brightness and playback frame rates.

### Media playback

Personalize the LCD with your own images, animated GIFs and videos.

- Custom positioning, zoom and cropping
- Horizontal and vertical mirroring
- Playback speed adjustments
- Trimming and loop controls
- Reverse and ping-pong playback
- Media favorites and collections
- Optimized media playback
- Hardware information overlays

### Hardware monitoring

Display supported live system information using customizable widgets and dashboards.

- CPU temperature and utilization
- GPU temperature and utilization
- CPU and GPU frequencies and power
- RAM usage
- Storage and network activity
- Fan speed monitoring
- System uptime
- Frame rate and frame-time data through compatible external PresentMon CSV capture

#### AMD, NVIDIA and Intel compatibility

TowerLCD Studio is designed to monitor multiple hardware vendors rather than relying exclusively on NVIDIA-specific monitoring tools.

| Hardware family | Validation status |
| --- | --- |
| AMD Ryzen processors | Physically tested on Ryzen 5 7600 |
| AMD Radeon graphics | Physically tested on Radeon RX 7600 XT |
| Intel processors | Simulated sensor discovery tests passed |
| NVIDIA GeForce graphics | Simulated sensor discovery tests passed |
| Intel graphics | Simulated sensor discovery tests passed |

Support for additional CPU and GPU models depends on the sensors exposed by the corresponding hardware, firmware, drivers and monitoring dependencies.

Physical testing on additional hardware configurations is encouraged.

#### Integrated hardware sensor reader

TowerLCD Studio uses an integrated hardware monitoring reader based on LibreHardwareMonitorLib.

Unlike configurations that require users to separately launch LibreHardwareMonitor and enable its remote web server, Studio's integrated reader collects supported hardware measurements locally through its protected sensor process.

- No standalone LibreHardwareMonitor application required in integrated mode
- No required HTTP monitoring server
- No manual listening IP or port configuration
- Automatic sensor discovery
- Support for systems with multiple graphics adapters
- Administrator-approved access for advanced hardware readings
- Local, read-only hardware monitoring

Some hardware configurations require additional permissions or optional drivers to access advanced CPU and GPU sensors.

Missing readings may be unavailable depending on hardware support.

Fan monitoring is read-only. TowerLCD Studio does not currently control fan speeds.

### Portrait orientation

![Five actual portrait preset renders at 128 by 480](docs/portrait-preview.png)

Rotate the case or change the logical LCD orientation. Studio can reflow compatible layers and preserve separate orientation variants.

## Supported hardware

TowerLCD Studio targets the following LCD accessory:

| Specification | Details |
| --- | --- |
| Manufacturer | Thermaltake |
| Product | 3.9-inch LCD Screen Kit |
| Part number | AC-073-OO1NAN-A1 |
| Display | 3.9-inch TFT LCD |
| Native resolution | 480 × 128 landscape / 128 × 480 portrait |
| Communication | Windows USB HID |
| Tested USB identifiers | VID 264A / PID 233D |

According to [Thermaltake's official product specifications](https://thermaltakeusa.com/products/3-9-lcd-screen-kit-ac-073-oo1nan-a1), the same LCD accessory is compatible with the following cases:

| Computer case | TowerLCD Studio compatibility |
| --- | --- |
| Thermaltake Tower 300 | Tested on one physical LCD and Windows 11 x64 configuration |
| Thermaltake Tower 600 | Expected compatibility; community testing required |
| Thermaltake Tower 250 | Expected compatibility; community testing required |
| Thermaltake Ceres 300 | Expected compatibility; community testing required |
| Thermaltake Ceres 330 | Expected compatibility; community testing required |
| Thermaltake TR100 | Expected compatibility; community testing required |

Compatibility depends on the LCD hardware and communication protocol, not simply the computer case.

The additional cases listed above use the same officially supported LCD accessory, but successful operation with TowerLCD Studio has not yet been independently verified. Hardware or firmware revisions may affect compatibility.

### Operating system compatibility

| Platform | Status |
| --- | --- |
| Windows 11 x64 | Initial beta target |
| Virtual LCD / Windows-recognized display | Optional for preview and testing without the physical LCD |
| Windows 10 | Unverified |
| Windows ARM64 | Unverified |
| Linux / macOS | Not supported |
| Other proprietary LCD models | No compatibility promise |

The LCD is accessed through Windows HID. Studio neither flashes the LCD firmware nor installs a replacement LCD driver.

Close other LCD-control software before using physical output.

Advanced temperature, power and fan readings depend on your hardware and optional sensor access. Fan monitoring is read-only. Game frame-rate data currently requires a compatible external PresentMon CSV capture.

## Installation

The public beta uses the **online source installer**, a small ZIP containing source code, original art and setup scripts. It obtains missing dependencies from their providers.

1. Open the repository's [**Releases**](https://github.com/KaiserWerke/TowerLCD-Studio/releases) section and download the named **Online-Setup.zip** asset.
2. Extract all files. Open the `TowerLCD` folder and double-click `Install.cmd` normally.
3. Select your features. Allow time for any required downloads. Advanced sensor setup can request administrator approval for the protected reader and missing .NET SDK.
4. Open Studio. Choose the physical LCD or Virtual LCD and select the orientation, then try a starter preset.

Internet access and Windows App Installer (WinGet) may be required.

Setup obtains missing Python, FFmpeg, Python libraries and optional sensor build tools automatically. It can reuse a compatible existing installation.

Some advanced CPU readings require the separately obtained official PawnIO driver, which Studio does not install automatically. Hardware monitoring can be skipped.

**Updating?** Save your design and run the new `Install.cmd`. An uninstall is unnecessary. Setup backs up the previous program and retains your settings, custom presets and media.

[Detailed installation and troubleshooting](docs/installation.md) · [Dependency versions and sources](docs/dependency-versions.md)

## Quick start

- **Home** — See the current output and playback status.
- **Presets** — Browse collections, try a layout on the LCD for five seconds, customize or apply it.
- **Media** — Add and frame an image, GIF or video.
- **Designer** — Change layers, styles, fonts and visualizations. Click **Save as new preset** (or press Ctrl+Shift+S) to store your draft in **Presets → My presets** for reuse, without applying it to the LCD. The Editor has the same action for media-only designs.
- **Profiles** — Decide which layout to show when gaming, playing music or using a particular app.
- **Diagnostics** — Check startup, device connection, local sensors and recovery.

F11 opens the live fullscreen preview, Ctrl+K opens commands, and F1 opens the workspace guide.

## Frequently asked questions

### Is there an alternative to TT RGB Plus for the Thermaltake Tower 300 LCD?

Yes. TowerLCD Studio is an independent, open-source application designed to control and customize the Thermaltake 3.9-inch LCD Screen Kit without requiring TT RGB Plus for LCD playback.

It focuses on LCD customization and does not replace all of Thermaltake's RGB lighting or fan-control functionality.

### Does TowerLCD Studio work with the Tower 600?

The Tower 600 officially supports the same Thermaltake 3.9-inch LCD Screen Kit as the Tower 300.

Compatibility is expected when the LCD hardware and communication protocol match, but physical testing on a Tower 600 is still needed.

The same applies to the Tower 250, Ceres 300, Ceres 330 and TR100.

### Does TowerLCD Studio support AMD Radeon GPUs?

Yes. TowerLCD Studio includes integrated hardware monitoring designed to access supported AMD Radeon GPU sensors.

The application has been physically tested with the AMD Radeon RX 7600 XT and AMD Ryzen 5 7600.

Depending on hardware and driver support, Studio can display GPU temperature, utilization, frequency, power consumption and other available measurements.

You do not need an NVIDIA graphics card to use TowerLCD Studio.

### Does TowerLCD Studio support NVIDIA and Intel GPUs?

TowerLCD Studio includes sensor discovery and monitoring designed for NVIDIA GeForce and Intel graphics, as well as AMD Radeon GPUs.

NVIDIA and Intel sensor discovery have passed automated tests using simulated hardware readings.

Additional physical hardware testing is required to establish compatibility across different models and configurations.

### Can I monitor AMD GPU temperatures without running LibreHardwareMonitor separately?

Yes, on supported configurations.

TowerLCD Studio includes its own integrated sensor reader based on LibreHardwareMonitorLib.

In integrated mode, users do not need to launch the standalone LibreHardwareMonitor application, enable its web server or manually configure an IP address.

Advanced readings may still require administrator-approved sensor access or optional hardware drivers.

### How is TowerLCD Studio different from Kraken LCD Studio?

TowerLCD Studio builds upon the open-source LCD transport from Kraken LCD Studio, while developing its own broader customization and automation environment.

Its additional functionality includes:

- An extensive customizable preset library
- A built-in dashboard designer
- Integrated multi-vendor hardware monitoring
- Music session integration and album artwork
- Real-time system audio visualization
- Individual game and application profiles
- Time-based and temperature-based profile switching
- Media library and editing tools
- Portable custom presets
- Automatic startup and recovery tools

The original LCD transport and protocol research are credited in the project's licensing and acknowledgement documentation.

### Why does my Thermaltake LCD freeze or show a static image after rebooting?

A frozen LCD can result from software conflicts, startup problems, USB communication failures or hardware issues.

TowerLCD Studio includes automatic startup, LCD reconnection, playback recovery and diagnostic tools intended to improve reliability.

It cannot repair defective hardware or guarantee recovery from every USB or firmware issue.

### Can I use my LCD without TT RGB Plus?

Yes, on the tested LCD configuration.

TowerLCD Studio communicates directly with the LCD through Windows HID. TT RGB Plus is not required for Studio's LCD output.

Avoid running two applications that attempt to control the same LCD simultaneously.

### Can I display Spotify album artwork and song information?

Yes. TowerLCD Studio can obtain track information and album artwork from supported Windows media sessions, including compatible Spotify playback.

You can also configure music-specific presets and real-time audio visualizers.

No Spotify developer account or paid API subscription is required for Studio's local media session integration.

### Can the LCD react to actual music?

Yes. Studio supports local system audio visualization when enabled, including frequency spectrums, waveforms and meters.

Audio visualizers are customizable and can be incorporated into individual presets.

### Can I make my own custom LCD dashboards?

Yes. Studio includes a built-in dashboard designer where you can edit fonts, colors, graphs, widgets, layers, backgrounds and media.

You can save your custom designs as new presets, modify them later and assign them to automatic profiles.

### Can the LCD automatically change when I launch a game?

Yes. Automatic profiles allow you to assign different LCD designs to individual games and applications.

You can also configure profiles for supported music playback, desktop activity, creative applications, streaming playback, temperature conditions and specific times.

### Can I display GIFs alongside CPU and GPU temperatures?

Yes. Studio supports media-focused layouts and customizable hardware monitoring overlays.

You can adjust the position, size, style and transparency of information displayed over your artwork.

### Can I use the LCD vertically?

Yes. Both landscape and portrait LCD orientations are available.

Studio supports separate layout variants for the two orientations.

### Do I need to install Python, FFmpeg or LibreHardwareMonitor manually?

The online installer automatically obtains required missing software dependencies and can reuse compatible installed versions.

An integrated hardware reader is available for supported sensors, so running the standalone LibreHardwareMonitor application or its web server is not normally required.

Advanced hardware readings may require additional permissions or drivers, as explained in the installation documentation.

### Does TowerLCD Studio expose my hardware readings over the network?

The integrated hardware monitoring reader does not start a web server. It operates locally using read-only sensor snapshots.

The optional legacy sensor provider reads data from a separately configured LibreHardwareMonitor server through the local loopback address.

Studio does not manage the network exposure settings of separately installed third-party monitoring applications.

See [PRIVACY.md](PRIVACY.md) for additional information.

### Does TowerLCD Studio need an internet connection?

Internet access may be required during installation to obtain missing dependencies.

Core LCD playback, local media, hardware monitoring and system audio visualization operate locally. Optional features that retrieve online information may require internet access.

### Is TowerLCD Studio free?

Yes. TowerLCD Studio is free and open-source under the GPL-3.0-or-later license.

There are no paid tiers, subscriptions or account requirements for Studio itself.

## About the beta

TowerLCD Studio is currently in its first public beta.

The 0.29 online update passed installation and hardware checks on one PC. The 0.30 candidate passed the maintainer's custom-preset save, reload, preservation and profile assignment checks. This public beta follows that accepted version with release metadata updates.

Clean installations and different computer configurations still need community testing. Compatibility with additional cases using the same LCD accessory is not yet independently verified.

No independent security audit has been performed.

This first beta is intended for community testing. It does not include the separate private standalone EXE or imply permission to redistribute that binary.

[Beta release notes](docs/beta-release-notes.md) list the beta contents and known limitations.

## Community testing

Feedback is especially welcome from owners of:

- Thermaltake Tower 300
- Thermaltake Tower 600
- Thermaltake Tower 250
- Thermaltake Ceres 300
- Thermaltake Ceres 330
- Thermaltake TR100

Testing from users with different AMD, NVIDIA and Intel hardware configurations is also encouraged.

If you own the Thermaltake 3.9-inch LCD Screen Kit, please consider reporting your results, regardless of whether the application works successfully.

Useful compatibility information includes:

- Computer case model
- LCD model and USB identifiers
- Windows version
- CPU and GPU
- LCD detection and playback
- Hardware sensor availability
- Automatic startup behavior
- Recovery after sleep or restart

Community reports will help establish a verified hardware compatibility list and identify differences between LCD revisions and hardware sensor configurations.

## Report an issue or contribute

If something does not work, use the repository's [**Issues**](https://github.com/KaiserWerke/TowerLCD-Studio/issues) tab and choose a bug report or hardware compatibility report.

Include your version, Windows configuration, LCD model, and a concise reproduction. Remove personal information from screenshots and diagnostics.

Use the [security reporting guide](SECURITY.md) for vulnerability reports instead of a public issue.

Contributions, bug reports, documentation improvements, preset designs and compatibility reports are welcome.

If you find Studio useful, consider starring the repository to help other Thermaltake LCD owners discover the project.

[Contributing](CONTRIBUTING.md) · [Privacy](PRIVACY.md) · [Changelog](CHANGELOG.md) · [Device adapter API](docs/device-api.md)

For maintainers, [GitHub release preparation](docs/github-release.md) describes generating and publishing the reviewed source installer ZIP. The private offline builder remains in source for local development only.

## Technology and dependencies

TowerLCD Studio incorporates established open-source technologies for its underlying functionality.

| Technology | Purpose |
| --- | --- |
| Python | Application runtime |
| PySide6 / Qt | Desktop interface |
| Kraken LCD Studio transport | Native LCD communication |
| LibreHardwareMonitorLib | Integrated hardware sensor reading |
| FFmpeg | Media processing |
| Pillow | Dashboard and image rendering |
| NumPy | Numerical processing and audio visualization |
| psutil | System and process monitoring |
| PawnIO | Optional external hardware access driver |

Dependency availability, installation requirements and hardware support vary by configuration.

See [THIRD_PARTY.md](THIRD_PARTY.md) and [dependency versions](docs/dependency-versions.md) for detailed attribution, versions and licensing information.

## License and acknowledgement

TowerLCD Studio is licensed under [GPL-3.0-or-later](LICENSE).

The native LCD transport derives from [Kraken LCD Studio](https://github.com/krakenunbound/kraken-lcd-studio), with retained credit to [ttlcd](https://github.com/bekindpleaserewind/ttlcd) for protocol validation.

Integrated hardware monitoring uses [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) through its library and the Studio sensor reader.

See [CREDITS.md](CREDITS.md), [THIRD_PARTY.md](THIRD_PARTY.md), and [source provenance](docs/source-audit.md).

Studio's original customization, presets, media, monitoring and Windows integration were developed with ChatGPT assistance under the project maintainer's design direction and hardware testing.

This is an unofficial community project and is not affiliated with Thermaltake, Kraken LCD Studio, Spotify, Microsoft or Valve. Product names identify compatibility or integrations only.