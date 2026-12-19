# Source and asset audit — 0.28 candidate

Review performed December 18, 2026, against the supplied Kraken archive and the tested v0.27 TowerLCD source.

## Direct source comparison

- Supplied upstream archive: `kraken-lcd-studio-main.zip`, SHA-256 `a4c4efaf8c1fdf583b0a931364e0109c14bed220426368bc8c6d39d62a3bcb26`.
- Original `thermaltake_lcd.py`: SHA-256 `ecec9e1512da3285717ac5978f2a6da3d0bb028a2cea6b236f1063f8cbd7fbaf`.
- Prior TowerLCD 0.27 transport: SHA-256 `971eaac4594c39313f5c4d3ff537413ff6a0fcfdccb164045d680595054aad3f`.
- Original `LICENSE` matches the TowerLCD license byte for byte. Upstream metadata identifies version 0.3.1 and GPL-3.0-or-later.
- Exact textual comparison: bounded receive queue, custom receive callback, overflow handling. 0.28 adds an attribution and modification-date notice. See [patch](kraken-transport.patch).
- AST comparison of substantive named functions (30 or more AST nodes, ignoring formatting) in the supplied upstream application files against TowerLCD root modules found no additional exact substantive function matches outside the retained transport. This method does not prove that no rewritten, renamed, shorter or conceptually derived code exists. All TowerLCD source is distributed under GPL-3.0-or-later, with original attribution retained.
- No supplied upstream interface screenshot, proprietary firmware, user media, third-party font binaries or external driver installers are in the reviewed source archive.

## Artwork

The original Obsidian geometric icon concept and two geometric instrument state sets were recreated from readable drawing source with the same dimensions and 21 load levels. `build_tools/generate-assets.py --output .` reproduces them using Pillow without external graphic assets. Some edges/shading differ from 0.27. The four associated designs retain their actual layer positions, live sensor bindings and preset names. The landscape, portrait and music documentation previews are native output from the application renderer using synthetic readings, original geometric sample artwork, and fictional track metadata. The exact generator is build_tools/render-doc-preview.py. No third-party screenshots, album art or font binaries are bundled. These images depict LCD frames, not a live Windows GUI or photograph.

The maintainer still needs to approve the contribution/credit statement and confirm publication rights for the source and any future photos. The audit is technical documentation, not a legal opinion.

## Source vs. binary

This archive supplies application source and documented build scripts only. The private Windows builder downloads/resolves packages on the development PC. It is intentionally **not** a clearance for public redistribution of the resulting standalone EXE. Required review includes the exact binary and dependency notices, corresponding source and build configuration, optional drivers, signatures/scans and clean-PC acceptance tests.

Relevant official documentation:
- [GPL v3](https://www.gnu.org/licenses/gpl-3.0.html), particularly sections 5 and 6.
- [FFmpeg licensing and legal considerations](https://ffmpeg.org/legal.html).
- [Qt for Python third-party notices](https://doc.qt.io/qtforpython-6/licenses.html).
- [LibreHardwareMonitor upstream](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor).
- [PyInstaller license exception](https://www.pyinstaller.org/en/stable/license.html).

See [third-party inventory](../THIRD_PARTY.md) and [release gate](../PUBLIC-RELEASE-CHECKLIST.md).
