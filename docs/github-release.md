# Preparing the initial GitHub public beta

This guide is for the maintainer. Normal users need only the named Online-Setup.zip and Install.cmd.

## 1. Prepare the repository

Repository: **[KaiserWerke/TowerLCD-Studio](https://github.com/KaiserWerke/TowerLCD-Studio)** (created private by the maintainer). Suggested description: "A free, open-source Windows customization studio for the Thermaltake Tower 300 LCD." Suggested topics: thermaltake, tower300, lcd, hardware-monitoring, windows, python, pyside6, desktop-application.

Use the extracted TowerLCD directory as the repository root. It already contains README.md, LICENSE, the source manifest, original artwork, tests, build scripts and the .github community files. Do not replace them with automatically generated files of the same name. Do not use your installed application-data folder as the source repository.

CREDITS.md now credits KaiserWerke. Before public distribution, the maintainer must confirm rights to the included contributions. Keep the Kraken LCD Studio and ttlcd attributions and the original GPL license unchanged. Do not include your real name if you prefer to use your public handle.

Create the initial repository as private while reviewing the files. Using GitHub Desktop or Git, initialize from the extracted source directory and commit all the reviewed files, including .github, .gitattributes and .gitignore. Review the commit contents before pushing. The manifest's .gitattributes preserves exact file bytes. [GitHub Desktop instructions](https://docs.github.com/en/desktop/adding-and-cloning-repositories/adding-an-existing-project-to-github-using-github-desktop).

If you already have Git installed, this is the local-only preparation:

```
git init -b main
git add --all
git status --short
```

Review the list and commit using your configured Git identity. Publish the reviewed repository using GitHub Desktop or your own GitHub account. Never paste a password, access token or private key into a source file.

## 2. Run the checks

GitHub Actions includes portable source/engine tests and Windows Qt preview tests. Use Actions → Source checks → Run workflow to request a source candidate build after both jobs pass. No automatic publication or physical USB access occurs. The source candidate ZIP and SHA-256 file appear as workflow artifacts.

The same packaging operation is available offline from the reviewed repository root:

```
py -3.12 public_release.py
```

It creates the named Online-Setup.zip and its .sha256.txt file in release-output. It verifies the reviewed source manifest and re-verifies the resulting archive, excludes untracked personal files, and refuses to overwrite a different archive of the same version. File entries have stable order and timestamps; repeated packaging from the same source with the same compression implementation is byte-identical. The normal online installer does not require this command.

If source files were deliberately modified, refresh the manifest before packing using the command in CONTRIBUTING.md, review the diff, and rerun the checks.

## 3. Prepare the first public pre-release

Review the prepared v1.0.0-beta.1 release notes and exact online source assets. Use the matching pre-release tag **v1.0.0-beta.1**. Create the release from the matching source commit, use the proposed notes in beta-release-notes.md as a starting point, and attach the named Online-Setup.zip plus its generated checksum file. Mark it as a pre-release so the testing status is clear. Do not attach the separate TowerLCDSetup.exe built privately on the development PC.

Keep the release as a draft while verifying that the assets download and open correctly. Approve public visibility, enable Issues and private vulnerability reporting where available, and then publish the pre-release when ready. [GitHub release instructions](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository).

## 4. Validate as a user

Download the named release asset from GitHub into a fresh folder and extract all files. Confirm that Install.cmd opens normally and that existing configuration is retained on upgrades. A fresh Windows account or disposable Windows environment is useful, but the beta can begin with documented limits when additional physical hardware is unavailable. Invite early Tower 300 owners to use the compatibility report.

Use the supplied checksum to compare a downloaded file with the build artifact. A matching checksum detects corruption or a different file; it does not prove publisher identity. On Windows PowerShell, from the downloaded ZIP's directory:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath (Get-ChildItem -File -Filter '*-Online-Setup.zip' | Select-Object -First 1).FullName
```

Compare the displayed hash with the checksum corresponding to that exact archive.

## 5. Keep distributions separate

The public beta should use the small online source installer. It obtains third-party runtime components separately on the user's PC with the documented provider routes. Continue reviewing source rights, license notices and dependency updates. A public offline single-EXE installer would require the separate exact binary redistribution and corresponding-source review described in THIRD_PARTY.md, plus clean-machine validation.

The repository has been created privately by the maintainer. No release has been uploaded or published by this package.
