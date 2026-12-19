# Real Windows PowerShell 5.1 regression test. No admin, scheduler, hardware,
# or installed application changes: exercise the exact production functions
# on ordinary files in an isolated temporary directory.
param([Parameter(Mandatory=$true)][string]$BridgeScript)
$ErrorActionPreference='Stop'
$tokens=$null;$errors=$null
$ast=[System.Management.Automation.Language.Parser]::ParseFile($BridgeScript,[ref]$tokens,[ref]$errors)
if($errors.Count -ne 0) {throw ("SensorBridge.ps1 parse failure: "+($errors -join '; '))}
foreach($name in @('Publish-SensorPointer','Restore-SensorPointer')) {
 $nodes=@($ast.FindAll({param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq $name},$true))
 if($nodes.Count -ne 1) {throw "Missing or duplicate pointer helper: $name"}
 . ([ScriptBlock]::Create($nodes[0].Extent.Text))
}
$root=Join-Path ([IO.Path]::GetTempPath()) ('TowerLCD-pointer-test-'+[Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $root | Out-Null
try {
 $pointer=Join-Path $root 'active.json'
 $staged=Join-Path $root 'staged.json'
 $backup=Join-Path $root 'previous.json'
 [IO.File]::WriteAllText($staged,'first')
 Publish-SensorPointer $staged $pointer $backup
 if([IO.File]::ReadAllText($pointer) -cne 'first' -or (Test-Path -LiteralPath $backup)) {throw 'First publication failed.'}
 [IO.File]::WriteAllText($staged,'second')
 Publish-SensorPointer $staged $pointer $backup
 if([IO.File]::ReadAllText($pointer) -cne 'second' -or [IO.File]::ReadAllText($backup) -cne 'first') {throw 'Replacement/backup failed.'}
 Restore-SensorPointer $pointer $backup $true
 if([IO.File]::ReadAllText($pointer) -cne 'first' -or (Test-Path -LiteralPath $backup)) {throw 'Rollback did not restore previous pointer.'}
 # A partially replaced pointer can also have a backup with no active file.
 [IO.File]::Move($pointer,$backup)
 Restore-SensorPointer $pointer $backup $false
 if([IO.File]::ReadAllText($pointer) -cne 'first') {throw 'Missing-pointer recovery failed.'}
 Remove-Item -LiteralPath $pointer
 [IO.File]::WriteAllText($staged,'new')
 Publish-SensorPointer $staged $pointer $backup
 Restore-SensorPointer $pointer $backup $true
 if(Test-Path -LiteralPath $pointer) {throw 'First-install rollback failed.'}
 Write-Output 'Windows pointer regression: first install, upgrade, backup, rollback, recovery passed.'
} finally {Remove-Item -LiteralPath $root -Recurse -Force}
