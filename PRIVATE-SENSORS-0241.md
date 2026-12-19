# TowerLCD Studio 0.24.2 — Private Sensors

The permission hotfix verifies the registered Windows task by its immutable account SID rather than the text of the account name and checks the saved task definition before enabling it. If Windows rejects the task, setup reports the exact principal or permission mismatch.

## Install the source release candidate

1. Extract the full ZIP and save any open work in Studio.
2. Double-click Install.cmd normally (not Run as administrator). Leave Private hardware monitor and automatic startup selected.
3. On the source build, Setup reuses the installed .NET 8 SDK and downloads a pinned, SHA-256 verified Go build archive if not cached. Go is not installed system-wide. A new build PC may also require dependency approvals.
4. Approve the Windows administrator prompt **for your own signed-in administrator account** when Setup installs the protected sensor reader.
5. In Studio, Settings → Setup assistant → Check live readings, confirm CPU and GPU temperatures. Reboot and check that playback and temperatures return without another prompt.

The GUI, playback and startup shortcut run as your normal user. The sensor task uses the highest interactive token of your account, starts on demand, and exits after about 25 seconds without a sensor request. Only this process needs elevation. Its fixed executable path, arguments, DLLs, working directory, task ownership and access permissions are protected by the administrator-approved installer; the launching executable supplies a minimal environment to the sensor reader. Task input is limited to a local event that renews the reading lease. It publishes read-only sampled data to a protected local file, not HTTP. This package uses LibreHardwareMonitorLib, not the standalone LibreHardwareMonitor program.

This is a private source test build. The Windows-only SDK, launcher, task permissions, UAC and physical hardware path must be checked on the target PC. Installer intentionally refuses unexpected directory/task permissions rather than making them writable. A standard non-admin account cannot use another account's elevation credentials to enable this mode. If a system blocks the task, do not weaken Windows security settings.

Updates that replace the protected reader and uninstall require Windows approval again; routine startups do not. Unavailable CPU/GPU thermal values are omitted, not replaced with 0°C. A supported desktop CPU's normal package readings must be positive; GPU load, CPU load, fans and individual core power can legitimately read zero. The LCD transport and presets are unchanged.

Use Build-Release.cmd on a Windows build PC for the offline installer; that package includes all compiled dependencies and does not need Python/.NET/Go/FFmpeg setup on the end user's PC. Public distribution still requires dependency license review and Windows testing. Existing settings, personal media and program backups are preserved.
