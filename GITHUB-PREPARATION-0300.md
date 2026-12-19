# TowerLCD Studio 0.30.0 — GitHub Preparation

This final preparation candidate follows the maintainer's successful 0.29 online installation. It improves release documentation, rendered examples and public package construction, and adds a direct Save as new preset action. The display engine, sensor bridge, setup transactions and existing preset definitions remain unchanged.

## Review

- [README.md](README.md): public-facing overview, installation and native LCD previews.
- [docs/beta-release-notes.md](docs/beta-release-notes.md): proposed first-beta description and limitations.
- [docs/github-release.md](docs/github-release.md): repository setup, source package build, checksums and pre-release publishing procedure.
- [PUBLIC-RELEASE-CHECKLIST.md](PUBLIC-RELEASE-CHECKLIST.md): source-channel readiness and separate offline binary review.

To validate on your working system, save your design, extract the entire ZIP and double-click Install.cmd normally. The previous settings and media stay in place. No separate offline build is needed.

### Final candidate acceptance

- [ ] Check the new version in About & licenses.
- [ ] Open a previously saved preset, test physical playback and CPU/GPU readings.
- [ ] Customize a built-in preset and save it under a unique name. Open My presets, reopen the copy, and confirm the edits persist after reopening Studio. Check that saving alone did not change the LCD.
- [ ] Check startup after restarting Windows.
- [ ] Review the README and approve the public project credit/handle and contributions.
- [ ] Confirm the official repository name and publication choice.

No additional computer is required for this round. The first public beta will disclose the limited hardware testing, and community compatibility reports can help expand validation. The public release remains a source installer with dependencies obtained on the end user's computer; the private offline installer remains separate.

The complete ZIP is ready to become the repository's source tree and also serves as the small online installer. It contains only manifest-verified source, documentation and reviewed original art, plus the required installer and build scripts. It contains no personal media or compiled dependency payloads.
