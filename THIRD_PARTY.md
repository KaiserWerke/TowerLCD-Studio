# Third-party components and redistribution review

TowerLCD is GPL-3.0-or-later due to its retained and modified Kraken LCD Studio source. The original GPL text and transport attribution are included. This inventory separates **the source ZIP** (no third-party Windows binary payload) from **the private standalone installer** (many packaged dependencies). Listing licenses here is not the same as fulfilling corresponding-source, notices or other distribution obligations for a particular binary.

| Component | Function | License/source reference | Current packaging |
| --- | --- | --- | --- |
| Kraken LCD Studio 0.3.1 | Native Thermaltake HID source | GPL-3.0-or-later; [credits](CREDITS.md) | Modified controller, original license and patch included |
| ttlcd | Upstream protocol-validation credit | GPL-3.0; [upstream](https://github.com/bekindpleaserewind/ttlcd) | Attribution only |
| Python 3.12 | Application runtime | [Python license](https://docs.python.org/3/license.html) | Resolved runtime; bundled in standalone |
| Pillow | Image processing | [Pillow license](https://github.com/python-pillow/Pillow/blob/main/LICENSE) | Resolved pip dependency |
| pywinusb | Native Windows HID | [Upstream](https://github.com/rene-aguirre/pywinusb) | Resolved pip dependency |
| psutil | System/process information | [Upstream](https://github.com/giampaolo/psutil) | Resolved pip dependency |
| Qt/PySide6 Essentials/Shiboken | Graphical interface | LGPLv3/GPLv3 options; [Qt for Python license notices](https://doc.qt.io/qtforpython-6/licenses.html), additional Qt libraries have their own terms | Resolved pip wheels and Qt DLLs in standalone |
| tzdata | Time-zone database | [Upstream](https://github.com/python/tzdata) | Resolved pip dependency |
| PyWinRT packages | Windows local media sessions | [Upstream](https://github.com/pywinrt/pywinrt) | Optional in source setup; bundled in standalone |
| NumPy | Audio signal analysis | [NumPy license](https://numpy.org/doc/stable/license.html) | Optional source dependency; standalone bundles compiled libraries |
| PyAudioWPatch | WASAPI loopback | [Upstream](https://github.com/s0d3s/PyAudioWPatch) and included PortAudio notices | Optional source dependency; standalone bundles native audio components |
| FFmpeg and FFprobe | Media decode/optimization | [Official license and legal guidance](https://ffmpeg.org/legal.html), build-specific LGPL/GPL and other component terms | External tools in source setup; exact executables copied into private standalone |
| LibreHardwareMonitorLib 0.9.6 | Protected sensor reading | MPL-2.0 and third-party notices; [upstream](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) | NuGet dependency, native and managed libraries bundled in standalone/locally built reader |
| .NET 8 self-contained runtime | Reader runtime | [Upstream](https://github.com/dotnet/runtime) and transitive notices | Private sensor reader |
| Go toolchain | Build native protected launcher | [Go license](https://go.dev/LICENSE) | Build tool only; compiled launcher includes Go runtime, notice included |
| PyInstaller 6.22.3 | Private standalone packaging | [PyInstaller license and bootloader exception](https://www.pyinstaller.org/en/stable/license.html) | Build tool; bundled bootloader does not waive dependency obligations |
| PawnIO | Optional external hardware driver | [Official source](https://github.com/namazso/PawnIO) | Not installed or bundled as a standalone driver by TowerLCD; review any embedded modules delivered via the precise LibreHardwareMonitor package |
| Windows system fonts | Display typography | Provided by the user's OS | Not bundled/exported as font binaries. Imported custom fonts may be shared only with permission. |
| PresentMon and Fan Control | Optional external utilities | [PresentMon](https://github.com/GameTechDev/PresentMon), [Fan Control](https://getfancontrol.com/) | External only, not included |
| Open-Meteo | Optional weather | [Provider](https://open-meteo.com/) | External request when user enables weather |

The source archive includes only the original geometric TowerLCD logo and two instrument image-state sets, with drawing source, and an illustrative app-rendered sample. No system font files, third-party media, personal images, album covers or game screenshots are shipped.

## Online distribution

The proposed public beta ships first-party source, the credited GPL transport, original artwork, tests, documentation and setup scripts. The setup downloads missing dependency packages directly from their providers, including PyPI, Microsoft WinGet, NuGet and Go. It builds the optional protected sensor helper on the user's machine. Existing compatible dependencies can be reused. No third-party executable is included in this source archive. The version baseline and provider links are recorded in [dependency sources](docs/dependency-versions.md). Preserve the original notices belonging to each installed component. This documents the source channel; it does not certify redistribution rights for a future offline installer.

## Exact-build evidence required

`Build-Release.cmd` creates local, private evidence including pip freeze, Python runtime identity, gathered wheel notices, NuGet package lock/hashes and notices, Go toolchain identity/license, FFmpeg/FFprobe version, license, build flags and SHA-256, and a file-level frozen payload inventory. That evidence is tied to the private binary/source hashes. Some inventories and logs may contain local paths; review before sharing.

1. **FFmpeg:** avoid redistributing arbitrary local builds simply because FFmpeg is open source. Audit the exact executables and compiled-in libraries, nonfree flags, notices, applicable corresponding source and build instructions. A compliant build with matching source is needed, or keep FFmpeg a separately acquired dependency.
2. **Qt and combined runtime:** review every wheel's exact licenses, compiled libraries, Qt third-party terms, and matching source where required. Verify actual PyInstaller contents, not only requirements.
3. **Sensor helper:** verify the exact NuGet dependency closure, .NET runtime notices, bundled firmware/driver modules (if any), source for applicable MPL/GPL components, and native launcher licenses. PawnIO remains optional and external.
4. **Release:** verify source archive, checksums, dependency/license bundle, clean-machine install, signatures/scan results and approved distribution path.

Until this review is complete, the standalone output remains a **private test build**; source-only distribution is a separate option after maintainer approval. Do not use this table as a legal certification.
