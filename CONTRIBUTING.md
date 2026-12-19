# Contributing

Thank you for helping improve TowerLCD Studio.

## Develop locally

Use an isolated Python 3.12 x64 environment on Windows. Follow the [installation guide](docs/installation.md) and start in virtual mode. Keep the transport boundary documented in [device API](docs/device-api.md). Use `py -3.12 -m pip install -r requirements.txt` for a developer environment; optional music/audio packages are in `requirements-optional.txt`. Run `py -3.12 tower.py` only when dependencies and a test workspace are configured.

Run relevant standalone scripts from the project root, e.g.:
```
py -3.12 tests/test_open_source.py
py -3.12 tests/test_polish.py
py -3.12 tests/test_core_engine.py
py -3.12 tests/test_device_switch.py
py -3.12 tests/test_protected_sensors.py
py -3.12 tests/test_release_archive.py
```

Use a disposable workspace for tests; never commit personal configurations or imported art. The Windows Qt preflight is `tests/test_polish_ui.py`. It exercises simulated gallery/Designer behavior without opening HID. Real USB changes require hardware testing, reconnect, sleep/wake and prior settings preservation; do not test them on another user's hardware.

Submit focused changes with reproduction steps, expected outcome, tests, and limitations. Include a clear source/license attribution for incorporated code and graphics, and contribute only work you have permission to distribute under the project's GPL-3.0-or-later terms. No transfer of copyright is requested by this contribution guide. Use the security reporting guidance for vulnerabilities.

Do not edit the release manifest to conceal changed files. For legitimate source development, regenerate it with `py -3.12 -c "import json,install_runtime as i; from pathlib import Path; Path('package-manifest.json').write_text(json.dumps(i.make_manifest(Path('.')),indent=2)+'\\n',encoding='utf-8')"` before packaging. Run `py -3.12 release_audit.py` to review the staged source.
