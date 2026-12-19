# TowerLCD Studio v0.28.0 — Open Source

This update prepares the **source project and documentation** for a free GitHub release. The v0.27 workspace and hardware features passed on the development PC. No publication has occurred.

## Update your private installation
1. Save designs and extract the full ZIP into a fresh folder.
2. Double-click `Build-Release.cmd` normally. The builder reuses the previous build environment and runs portable security/source and Qt preflight checks.
3. Run the newly created `TowerLCDSetup.exe` from the latest 0.28 private build folder in Downloads. Do not uninstall first. Approve the optional sensor update if requested.
4. Keep the entire output directory private for now, including the installer, inventory and logs. The actual binary is not cleared for public distribution.

Source users can instead use `Install.cmd` normally; it may need internet for separately distributed dependencies.

## What changed
- Exact upstream controller attribution, GPL license, modification patch and technical source comparison.
- Reproducible Obsidian, crystal and tube illustrations with drawing source; no change to preset coordinates or sensor bindings. Small shading/edge differences may be visible in four presets and the icon.
- Portable package safety: only contained, verified assets and reviewed built-in paths are accepted; no absolute or network paths from shared manifests. Exported custom fonts use names by default; users may opt in to include font files they have rights to share. Local JSON remains trusted-only.
- About & licenses in Settings, a documented privacy/security model, GitHub issue templates, contributor guide and non-publishing test workflow.
- The private builder records exact hashes of the collected runtime payload as additional evidence. `release_audit.py` verifies the source tree/archive and creates a local technical readiness report; it never publishes anything.

## Checklist on your PC
- [ ] Build completes and its preflight runs successfully.
- [ ] Upgrade preserves current work and automatic startup.
- [ ] Settings → About & licenses opens; notices can be accessed.
- [ ] Prism, Vacuum and Obsidian artwork look right.
- [ ] Export/import a normal portable design; source media still exists.
- [ ] Export a custom font by name, or explicitly include a font you have rights to share.
- [ ] Playback, CPU/GPU sensors, music, profiles, safe mode and audition remain normal.

## Before GitHub
The maintainer chooses a public name/handle, confirms rights to contributions, and supplies optional real screenshots/photos. Keep personal data out of the repository. Initialize the repository using the contents of the extracted TowerLCD folder, not an extra enclosing directory. Preserve file bytes with the supplied .gitattributes. Review the exact binary inventory and corresponding source obligations, test the standalone package on a clean Windows machine, and verify the intended GitHub release files. A source-only publication can be considered separately from the much larger standalone executable. Wait for the maintainer's express approval before any public action.

See [source audit](docs/source-audit.md), [third-party audit](THIRD_PARTY.md) and [release gate](PUBLIC-RELEASE-CHECKLIST.md).
