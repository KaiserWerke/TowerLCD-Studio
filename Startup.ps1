param(
 [Parameter(Mandatory=$true)][string]$Root,
 [Parameter(Mandatory=$true)][string]$PythonExe,
 [string]$AppExe,
 [switch]$Repair,
 [switch]$Desktop,
 [switch]$NoDesktop,
 [switch]$StartMenu,
 [switch]$NoStartup,
 [switch]$Remove
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
try {
 $app = Join-Path $Root 'app'
 $script = Join-Path $app 'tower.py'
 $pythonw = if ($AppExe) { $AppExe } else { Join-Path (Split-Path -Parent $PythonExe) 'pythonw.exe' }
 if (-not $Remove -and -not (Test-Path -LiteralPath $pythonw -PathType Leaf)) { throw "Python windowless runtime missing: $pythonw" }
 if (-not $AppExe -and -not (Test-Path -LiteralPath $script -PathType Leaf)) { throw "Installed TowerLCD script missing: $script" }
 $wsh = New-Object -ComObject WScript.Shell
 $folder = $wsh.SpecialFolders.Item('Startup')
 if (-not $folder -or -not (Test-Path -LiteralPath $folder -PathType Container)) { throw 'Windows Startup folder is unavailable.' }
 $path = Join-Path $folder 'Tower LCD.lnk'
 $desk = Join-Path ($wsh.SpecialFolders.Item('Desktop')) 'TowerLCD Studio.lnk'
 $menu = Join-Path ($wsh.SpecialFolders.Item('Programs')) 'TowerLCD Studio.lnk'
 $legacyEngine = '"' + $script + '" --engine'
 $legacyStudio = '"' + $script + '"'
 $argsEngine = if ($AppExe) { '--engine' } else { $legacyEngine }
 $argsStudio = if ($AppExe) { '' } else { $legacyStudio }
 function Is-Owned([string]$link,[string]$expected) {
   if (-not (Test-Path -LiteralPath $link -PathType Leaf)) { return $false }
   $old = $wsh.CreateShortcut($link)
   $isEngine = $expected -eq $argsEngine
   $oldArgs = if ($isEngine) { $legacyEngine } else { $legacyStudio }
   $newArgs = if ($isEngine) { '--engine' } else { '' }
   $ownedPython = ($old.Arguments -ceq $oldArgs) -and ([IO.Path]::GetFileName($old.TargetPath) -in @('python.exe','pythonw.exe','py.exe','pyw.exe'))
   $ownedExe = ($old.TargetPath -ieq (Join-Path $app 'TowerLCDStudio.exe')) -and ($old.Arguments -ceq $newArgs)
   return ($ownedPython -or $ownedExe)
 }
 function Remove-Owned([string]$link,[string]$expected) {
   if (Is-Owned $link $expected) { Remove-Item -LiteralPath $link -Force }
 }
 function Save-Link([string]$link,[string]$arguments) {
   if ((Test-Path -LiteralPath $link -PathType Leaf) -and -not (Is-Owned $link $arguments)) {
     throw "An unrelated shortcut already exists: $link. It was not changed."
   }
   $s = $wsh.CreateShortcut($link)
   $s.TargetPath = $pythonw
   $s.Arguments = $arguments
   $s.WorkingDirectory = $app
   $s.IconLocation = (Join-Path $app 'TowerLCD.ico')+',0'
   $s.Save()
 }
 if ($Remove) {
   Remove-Owned $path $argsEngine
   Remove-Owned $desk $argsStudio
   Remove-Owned $menu $argsStudio
   [ordered]@{ok=$true;state='Owned shortcuts removed';disabled=$false} | ConvertTo-Json -Compress
   exit 0
 }
 if ($Repair -and -not $NoStartup) { Save-Link $path $argsEngine }
 if ($NoStartup) { Remove-Owned $path $argsEngine }
 if ($Desktop) { Save-Link $desk $argsStudio }
 if ($NoDesktop) { Remove-Owned $desk $argsStudio }
 if ($StartMenu) { Save-Link $menu $argsStudio }
 $valid = $false
 if (Test-Path -LiteralPath $path -PathType Leaf) {
   $s = $wsh.CreateShortcut($path)
   $valid = ($s.TargetPath -ieq $pythonw) -and ($s.Arguments -ceq $argsEngine) -and ($s.WorkingDirectory -ieq $app)
 }
 # Respect user-disabled startup. Read the Windows state only.
 $disabled = $false
 foreach ($key in @('HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder','HKLM:\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder')) {
   $v = Get-ItemProperty -LiteralPath $key -Name 'Tower LCD.lnk' -ErrorAction SilentlyContinue
   if ($v -and $v.'Tower LCD.lnk' -and ($v.'Tower LCD.lnk'[0] -in @(3,7))) { $disabled = $true }
 }
 $state = if ($NoStartup) {'Automatic startup disabled in Setup'} elseif (-not $valid) {'Shortcut missing or outdated'} elseif ($disabled) {'Shortcut valid; disabled in Windows Startup apps'} else {'Shortcut valid; configured for sign-in'}
 [ordered]@{ok=($valid -or [bool]$NoStartup);state=$state;disabled=$disabled;path=$path;target=$pythonw;repair=[bool]$Repair} | ConvertTo-Json -Compress
 if ($Repair -and -not $valid -and -not $NoStartup) { exit 1 }
} catch {
 [ordered]@{ok=$false;state=$_.Exception.Message;disabled=$false} | ConvertTo-Json -Compress
 exit 1
}
