# Per-user bootstrap. No driver changes, privilege escalation, or security-policy changes.
param([switch]$Uninstall,[switch]$Build)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
function Say([string]$message, [string]$title='TowerLCD Studio Setup') {
    [void][System.Windows.Forms.MessageBox]::Show($message,$title,'OK','Information')
}
$root = Join-Path $env:LOCALAPPDATA 'TowerLCD'
function Find-Python {
    $probe = 'import sys,tkinter; assert sys.version_info[:2]==(3,12) and sys.maxsize>2**32; print(sys.executable)'
    $candidates = @()
    $managed = Join-Path $root 'runtime\Scripts\python.exe'
    $candidates += $managed
    $state = Join-Path $root 'install-state.json'
    if (Test-Path -LiteralPath $state) {
        try { $saved = Get-Content -LiteralPath $state -Raw | ConvertFrom-Json
              if ($saved.python -and [IO.Path]::GetFileName($saved.python) -ieq 'python.exe') { $candidates += [string]$saved.python } } catch {}
    }
    $candidates += (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe')
    $candidates += (Join-Path $env:LOCALAPPDATA 'Python\pythoncore-3.12-64\python.exe')
    foreach ($base in @($env:ProgramFiles, "${env:ProgramFiles(x86)}")) {
        if ($base) { $candidates += (Join-Path $base 'Python312\python.exe') }
    }
    $launcher = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($launcher) {
        try {
            $out = & $launcher.Source -3.12 -c $probe 2>$null
            if ($LASTEXITCODE -eq 0 -and $out) { $candidates += [string]($out | Select-Object -Last 1) }
        } catch {}
    }
    $direct = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($direct -and $direct.Source -notlike '*\Microsoft\WindowsApps\*') { $candidates += $direct.Source }
    foreach ($candidate in ($candidates | Select-Object -Unique)) {
        if (-not $candidate -or -not (Test-Path -LiteralPath $candidate -PathType Leaf)) { continue }
        try {
            $out = & $candidate -c $probe 2>$null
            if ($LASTEXITCODE -eq 0 -and $out) { return [string]($out | Select-Object -Last 1) }
        } catch {}
    }
    return $null
}
try {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($id)
    if ($principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        Say 'Close this elevated window and double-click Install.cmd (or Uninstall.cmd) normally. TowerLCD installs for your Windows account. Setup requests any needed advanced sensor permissions separately.'
        exit 1
    }
    if (-not [Environment]::Is64BitOperatingSystem) { throw 'TowerLCD Studio requires 64-bit Windows.' }
    $python = Find-Python
    if (-not $python) {
        if ($Uninstall) { throw 'Python 3.12 is missing. Reinstall or repair TowerLCD with Install.cmd before uninstalling safely.' }
        $reply = [System.Windows.Forms.MessageBox]::Show("TowerLCD needs the 64-bit Python 3.12 runtime. Setup can install it for your Windows account through Microsoft Windows Package Manager (WinGet). Internet access is required. Continue and accept the package/source agreements?","TowerLCD Studio - prerequisites",'YesNo','Question')
        if ($reply -ne 'Yes') { exit 0 }
        $winget = Get-Command winget.exe -ErrorAction SilentlyContinue
        if (-not $winget) { throw 'Windows Package Manager (App Installer) is unavailable. Install or update App Installer from Microsoft Store, or install 64-bit Python 3.12 from python.org, then reopen Setup.' }
        Write-Host 'Installing Python 3.12 for this user. Please wait...'
        & $winget.Source install --id Python.Python.3.12 --exact --source winget --scope user --architecture x64 --accept-package-agreements --accept-source-agreements --disable-interactivity
        $python = Find-Python
        if (-not $python) { throw 'Python could not be verified. Check the WinGet message in this window. You may need to close and reopen Setup after installation.' }
    }
    if ($Build) {
        $reply = [System.Windows.Forms.MessageBox]::Show('Build a private offline Windows x64 installer? This is a one-time development step that downloads build libraries, may install Microsoft .NET 8 SDK and FFmpeg through WinGet, and creates an unsigned single-file test installer and audit folder in Downloads. Internet access and several GB of free disk space are required. Continue?','TowerLCD release build','YesNo','Question')
        if ($reply -ne 'Yes') { exit 0 }
        & $python (Join-Path $PSScriptRoot 'build_release.py')
        exit $LASTEXITCODE
    }
    $script = Join-Path $PSScriptRoot 'installer.py'
    $argsList = @($script)
    if ($Uninstall) { $argsList += '--uninstall' }
    & $python @argsList
    exit $LASTEXITCODE
} catch {
    Write-Host $_.Exception.Message
    Say $_.Exception.Message 'TowerLCD setup could not continue'
    exit 1
}
