# Dependency sources for the online installation

Version baseline: the maintainer's 0.28.0 standalone build inventory, December 18, 2026. These are the tested package versions used for new Python installs in the 0.29 source installer. The installer does not replace a compatible functioning runtime simply to enforce version equality.

| Dependency | Version / selection | Where setup obtains it |
| --- | --- | --- |
| Python | 3.12 x64, 3.12.10 recorded in 0.28 | Microsoft WinGet, Python.Python.3.12, or existing valid Python |
| Pillow | 13.0.0 | [PyPI](https://pypi.org/project/Pillow/) |
| pywinusb | 0.4.2 | [PyPI](https://pypi.org/project/pywinusb/) |
| psutil | 7.2.2 | [PyPI](https://pypi.org/project/psutil/) |
| PySide6 Essentials and Shiboken6 | 6.12.1 | [PyPI](https://pypi.org/project/PySide6-Essentials/) |
| tzdata | 2026.6 | [PyPI](https://pypi.org/project/tzdata/) |
| NumPy | 2.5.5 | [PyPI](https://pypi.org/project/numpy/) |
| PyAudioWPatch | 0.2.12.9 | [PyPI](https://pypi.org/project/PyAudioWPatch/) |
| WinRT runtime | 4.2.1 | [PyPI](https://pypi.org/project/winrt-runtime/) |
| Five WinRT projections | 4!10.0.28000.3231 | [PyWinRT](https://github.com/pywinrt/pywinrt), via PyPI |
| FFmpeg / FFprobe | Existing verified pair or WinGet Gyan.FFmpeg; 9.1 full recorded in 0.28 | [Gyan builds](https://www.gyan.dev/ffmpeg/builds/), via WinGet |
| LibreHardwareMonitorLib | 0.9.6, unchanged protected reader | [NuGet](https://www.nuget.org/packages/LibreHardwareMonitorLib/0.9.6) |
| .NET SDK | 8.x, 8.0.428 recorded in 0.28 | Microsoft WinGet, Microsoft.DotNet.SDK.8, or existing SDK |
| Go | 1.26.4, checksum fixed in native_launcher_build.py | [Go downloads](https://go.dev/dl/), verified official archive |
| PawnIO | User-selected optional driver for some hardware | [Official site](https://pawnio.eu/), never automatically installed |

Direct Python dependencies are pinned for new installs. The source package does not include a complete hash lock for every Python wheel and transitive dependency. WinGet resolves its current package manifests and performs its normal installer hash validation. The optional .NET helper is built locally from the included native source and packages restored through the NuGet source. Exact resolved runtime versions may differ from the private build inventory. Installed packages retain their original license files and metadata. See the actual provider's notices for the retrieved version, and [THIRD_PARTY.md](../THIRD_PARTY.md) for the full inventory and license references.

The public-source package neither mirrors downloaded dependencies nor includes a prebuilt runtime. Any future public offline bundle requires its own exact notices, corresponding source and redistribution review. This distinction is a packaging decision and does not certify legal compliance. No Windows package signature or hash check is intentionally disabled.

## Verification

The first-party file manifest is checked during setup. It detects corruption but is not a digital signature or publisher identity. Obtain release files and their published SHA-256 checksum from the official project repository when available. The application does not download an arbitrary executable from the project server or run third-party installers as administrator without their normal permission flow.
