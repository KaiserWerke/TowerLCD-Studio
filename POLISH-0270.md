# TowerLCD Studio 0.27.0 — Polish

Private development build. The v0.26 Assurance hardware and recovery tests all passed on the development PC. This update is intentionally focused on the Studio workspace, not another feature expansion. The native Thermaltake Tower 300 panel remains the only supported physical LCD.

## Update
1. Save your designs. Extract the entire new source ZIP.
2. Double-click **Build-Release.cmd normally** (not as administrator). It uses the existing Windows build environment and runs catalog and offscreen Qt regression checks before compiling the standalone installer.
3. In Downloads, open the newest `TowerLCD-Studio-v0.27.0-Private-Build-…` folder and run **TowerLCDSetup.exe normally**. Approve the sensor permission prompt if needed.
4. Do not uninstall your previous version. Existing settings, assets, presets, profiles and recovery backups are retained. Building the installer does not replace the installed program.

## Workspace changes
- Continuous preset gallery: cards are built progressively; sample previews are rendered on demand by a bounded background worker. Sample thumbnails do not send frames to the LCD. Leaving the gallery cancels queued preview work.
- Search names, tags, style, collections and layout type together. Filter by layout type or style, and sort by name, favorites, recent or frequent application. All presets still contains every design; archived variants are clearly marked. No pagination.
- Designer: search layer names or widget types using Find layer / Next. This selects the next match without hiding or reordering the layer stack. Search selected-layer properties independently; clearing the query restores all controls. Grouping, advanced tools, layout files, styles and export remain available.
- Light, Dark and Follow Windows themes, with improved focus indicators, section headings and accessible names. The original layout and display previews are retained.
- The bottom status distinguishes the locally backed-up design draft from applied settings. Profiles may override the manual display. F1 opens a workspace guide; Ctrl+F searches the current Presets or Designer page.
- Setup assistant shows progress by step; telemetry avoids redundant table text updates.

## Acceptance checklist
- [ ] Install over Assurance and reboot without manual fixes.
- [ ] All presets still contains all 345 built-ins plus saved custom presets. Scroll from top to bottom without a Next or Back page.
- [ ] Search, filter and sort by name, category, tag, favorite and layout mode. Clear filters. Try portrait and landscape.
- [ ] Scroll quickly and change collections; samples should resolve without stale or mismatched previews. Test switching away from the gallery and minimizing/restoring.
- [ ] Try on LCD for five seconds; previous display resumes. Customize and Apply remain distinct.
- [ ] Designer: find a layer by name/type, search Opacity and Font size, clear the search, edit multiple layers, undo, group, import/export.
- [ ] Verify draft status when editing and after Apply, while automatic profiles are enabled and disabled.
- [ ] Verify Dark, Light, Follow Windows and 100–125% scale on your 1440p monitor; check menus and keyboard focus.
- [ ] F1, Ctrl+F, Ctrl+K and F11 work.
- [ ] Verify CPU/GPU monitoring, Spotify, audio visualization, profile switching, GIFs, startup and LCD reconnection still work.
- [ ] Check CPU/RAM usage during gaming and while scrolling the gallery.

The standalone installer remains unsigned and private. Public distribution is not yet approved; see PUBLIC-RELEASE-CHECKLIST.md. The next phase is open-source release preparation.
