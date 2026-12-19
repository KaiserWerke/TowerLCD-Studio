# One-time UAC-approved install/removal of the dedicated sensor reader only.
# The scheduled action never points to a user-writable location.
param(
 [Parameter(Mandatory=$true)][ValidateSet('Install','Remove')][string]$Action,
 [Parameter(Mandatory=$true)][string]$ExpectedSid,
 [string]$SensorSource
)
$ErrorActionPreference='Stop'
function Assert-RealDir([string]$Path) {
 $item=Get-Item -LiteralPath $Path -Force
 if (-not $item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "Unexpected directory or reparse point: $Path" }
}
function Set-ProtectedDirectory([string]$Path,[string]$Reader) {
 Assert-RealDir $Path
 $acl=[Security.AccessControl.DirectorySecurity]::new()
 $acl.SetAccessRuleProtection($true,$false)
 $admin=[Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')
 $acl.SetOwner($admin)
 foreach ($sid in @('S-1-5-18','S-1-5-32-544',$Reader)) {
  $rights=if ($sid -eq $Reader) {'ReadAndExecute'} else {'FullControl'}
  $rule=[Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]::new($sid),$rights,'ContainerInherit,ObjectInherit','None','Allow')
  $acl.AddAccessRule($rule)
 }
 Set-Acl -LiteralPath $Path -AclObject $acl
}
function Set-ProtectedFile([string]$Path,[string]$Reader) {
 $item=Get-Item -LiteralPath $Path -Force
 if($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {throw "Unexpected file: $Path"}
 $acl=[Security.AccessControl.FileSecurity]::new()
 $acl.SetAccessRuleProtection($true,$false)
 $acl.SetOwner([Security.Principal.SecurityIdentifier]::new('S-1-5-32-544'))
 foreach($sid in @('S-1-5-18','S-1-5-32-544',$Reader)) {
  $rights=if($sid -eq $Reader) {'ReadAndExecute'} else {'FullControl'}
  $rule=[Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]::new($sid),$rights,'Allow')
  $acl.AddAccessRule($rule)
 }
 Set-Acl -LiteralPath $Path -AclObject $acl
}
# Windows PowerShell 5.1 can marshal a null string argument as an empty
# path. Always pass a real destination-backup filename to File.Replace.
# Keep the previous protected pointer available until the upgrade commits.
function Publish-SensorPointer([string]$Staged,[string]$Pointer,[string]$Backup) {
 if([string]::IsNullOrWhiteSpace($Backup) -or (Test-Path -LiteralPath $Backup)) {throw 'Invalid sensor pointer backup path.'}
 if(Test-Path -LiteralPath $Pointer) {
  $item=Get-Item -LiteralPath $Pointer -Force
  if($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {throw 'Unexpected existing sensor pointer.'}
  [IO.File]::Replace($Staged,$Pointer,$Backup)
 } else {
  [IO.File]::Move($Staged,$Pointer)
 }
}
function Restore-SensorPointer([string]$Pointer,[string]$Backup,[bool]$Published) {
 if(Test-Path -LiteralPath $Backup) {
  if(Test-Path -LiteralPath $Pointer) {
   $discard=Join-Path (Split-Path -Parent $Pointer) ('active-rollback-'+[Guid]::NewGuid().ToString('N')+'.json')
   [IO.File]::Replace($Backup,$Pointer,$discard)
   Remove-Item -LiteralPath $discard -Force -ErrorAction SilentlyContinue
  } else {
   [IO.File]::Move($Backup,$Pointer)
  }
 } elseif($Published -and (Test-Path -LiteralPath $Pointer)) {
  Remove-Item -LiteralPath $Pointer -Force
 }
}
function Assert-ProtectedDirectory([string]$Path,[string]$Reader) {
 Assert-RealDir $Path
 $acl=Get-Acl -LiteralPath $Path
 $owner=$acl.GetOwner([Security.Principal.SecurityIdentifier]).Value
 if ($owner -notin @('S-1-5-18','S-1-5-32-544')) {throw "Directory not owned by administrators: $Path"}
 if (-not $acl.AreAccessRulesProtected) { throw "Directory permissions not protected: $Path" }
 $r=$acl.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])
 foreach ($ace in $r) {
  if ($ace.AccessControlType -ne 'Allow') { continue }
  $sid=$ace.IdentityReference.Value
  if ($sid -in @('S-1-5-18','S-1-5-32-544')) { continue }
  if ($sid -ne $Reader -or ([int]$ace.FileSystemRights -band 0x000D0156)) { throw "Unsafe directory permissions: $Path" }
 }
}
function Get-RegularTree([string]$Base) {
 Assert-RealDir $Base
 $todo=New-Object 'System.Collections.Generic.Queue[string]'
 $todo.Enqueue($Base)
 while($todo.Count -gt 0) {
  $current=$todo.Dequeue()
  foreach($p in (Get-ChildItem -LiteralPath $current -Force)) {
   if($p.Attributes -band [IO.FileAttributes]::ReparsePoint) {throw "Reparse point refused: $($p.FullName)"}
   if($p.PSIsContainer) {$todo.Enqueue($p.FullName)}
   else {$p}
  }
 }
}
function Get-Task([object]$Folder,[string]$Name) {
 try { return $Folder.GetTask($Name) }
 catch {
  if (($_.Exception.HResult -band 0xffff) -eq 2 -or ($_.Exception.InnerException -and ($_.Exception.InnerException.HResult -band 0xffff) -eq 2)) {return $null}
  throw
 }
}
# Windows may serialize the same account as a short name, DOMAIN\name, a
# Microsoft-account name, or its SID. Compare the canonical security identity.
function Resolve-AccountSid([string]$Name) {
 if ([string]::IsNullOrWhiteSpace($Name)) {throw 'Task has no user account.'}
 try {
  if($Name -match '^S-1-[0-9-]+$') {
   return [Security.Principal.SecurityIdentifier]::new($Name).Value
  }
  $account=[Security.Principal.NTAccount]::new($Name)
  return $account.Translate([Security.Principal.SecurityIdentifier]).Value
 } catch {
  throw "Windows could not resolve the task account '$Name' to a security identifier."
 }
}
function Assert-OwnedTask([object]$Task,[string]$UserDir,[string]$Sid) {
 # Read the persisted task definition from the scheduler, not transient
 # nested COM properties returned by RegisterTaskDefinition.
 [xml]$xml=$Task.Xml
 $ns=[Xml.XmlNamespaceManager]::new($xml.NameTable)
 $ns.AddNamespace('t','http://schemas.microsoft.com/windows/2004/02/mit/task')
 $principals=$xml.SelectNodes('/t:Task/t:Principals/t:Principal',$ns)
 if($principals.Count -ne 1){throw 'Sensor task must have exactly one principal.'}
 $p=$principals.Item(0)
 $user=$p.SelectSingleNode('t:UserId',$ns)
 $level=$p.SelectSingleNode('t:RunLevel',$ns)
 $logon=$p.SelectSingleNode('t:LogonType',$ns)
 if(-not $user -or -not $level -or -not $logon -or $p.SelectSingleNode('t:GroupId',$ns)) {
  throw 'Sensor task is missing its individual account, run level, or logon type.'
 }
 $actualSid=Resolve-AccountSid $user.InnerText
 if($actualSid -ne $Sid) {throw 'Sensor task belongs to a different Windows account.'}
 if($level.InnerText -ne 'HighestAvailable') {throw "Sensor task has unexpected run level: $($level.InnerText)."}
 if($logon.InnerText -ne 'InteractiveToken') {throw "Sensor task has unexpected logon mode: $($logon.InnerText)."}
 $actions=$xml.SelectNodes('/t:Task/t:Actions/*',$ns)
 if($actions.Count -ne 1 -or $actions.Item(0).LocalName -ne 'Exec'){throw 'Sensor task must have exactly one executable action.'}
 $a=$actions.Item(0)
 $cmd=$a.SelectSingleNode('t:Command',$ns)
 $argNode=$a.SelectSingleNode('t:Arguments',$ns)
 $work=$a.SelectSingleNode('t:WorkingDirectory',$ns)
 if(-not $cmd -or -not $argNode -or -not $work) {throw 'Sensor task action is incomplete.'}
 $path=[IO.Path]::GetFullPath($cmd.InnerText)
 $parent=[IO.Path]::GetDirectoryName($path)
 if(-not $path.StartsWith($UserDir+'\',[StringComparison]::OrdinalIgnoreCase) -or
    [IO.Path]::GetDirectoryName($parent) -ine $UserDir -or
    [IO.Path]::GetFileName($parent) -notmatch '^v\d{4}-[0-9a-f]{32}$' -or
    [IO.Path]::GetFileName($path) -ne 'TowerLCD.BridgeLauncher.exe' -or
    $argNode.InnerText -cne '--bridge' -or
    [IO.Path]::GetFullPath($work.InnerText) -ine $parent) {throw 'Refusing an unrelated or unsafe sensor task action.'}
 if($xml.SelectNodes('/t:Task/t:Triggers/*',$ns).Count -ne 0) {throw 'Unexpected trigger on on-demand sensor task.'}
 Assert-ProtectedDirectory $parent $Sid
}
function Assert-TaskPermissions([object]$Task,[string]$Sid) {
 $sd=[Security.AccessControl.RawSecurityDescriptor]::new($Task.GetSecurityDescriptor(7))
 if ($sd.Owner.Value -notin @('S-1-5-18','S-1-5-32-544')) {throw 'Task owner is not protected.'}
 if (-not ($sd.ControlFlags -band [Security.AccessControl.ControlFlags]::DiscretionaryAclProtected)) {throw 'Task permissions are not protected.'}
 $readExec=$false
 foreach($ace in $sd.DiscretionaryAcl) {
  if ($ace -isnot [Security.AccessControl.CommonAce] -or $ace.AceQualifier -ne [Security.AccessControl.AceQualifier]::AccessAllowed) {throw 'Unexpected task permissions.'}
  $who=$ace.SecurityIdentifier.Value
  if($who -in @('S-1-5-18','S-1-5-32-544')) {continue}
  if($who -ne $Sid -or ($ace.AccessMask -band 0x500D0156)) {throw 'Task permits unexpected write access.'}
  if(($ace.AccessMask -band 0x21) -eq 0x21) {$readExec=$true}
 }
 if(-not $readExec) {throw 'Standard Studio token cannot read/run task.'}
}
try {
 $id=[Security.Principal.WindowsIdentity]::GetCurrent()
 $principal=[Security.Principal.WindowsPrincipal]::new($id)
 if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {throw 'Administrator approval was not granted.'}
 $sid=$id.User.Value
 if ($sid -ne $ExpectedSid -or $sid -notmatch '^S-1-5-[0-9-]+$') {throw 'Approve with the same administrator account that uses Studio; different credentials cannot register this task.'}
 $programFiles=[Environment]::GetFolderPath([Environment+SpecialFolder]::ProgramFiles)
 Assert-RealDir $programFiles
 $base=Join-Path $programFiles 'TowerLCD Studio Sensors'
 $userDir=Join-Path $base $sid
 $name='TowerLCD Studio Sensors '+$sid
 $scheduler=New-Object -ComObject 'Schedule.Service';$scheduler.Connect()
 $folder=$scheduler.GetFolder('\')
 $old=Get-Task $folder $name
 if($old) {
  Assert-ProtectedDirectory $base 'S-1-5-32-545'
  Assert-ProtectedDirectory $userDir $sid
  Assert-OwnedTask $old $userDir $sid
  Assert-TaskPermissions $old $sid
 }
 if($Action -eq 'Remove') {
  if($old) {try {$old.Stop(0)} catch {}; $folder.DeleteTask($name,0)}
  if(Test-Path -LiteralPath $userDir) {
   Assert-ProtectedDirectory $base 'S-1-5-32-545'
   Assert-ProtectedDirectory $userDir $sid
   $null=@(Get-RegularTree $userDir)
   # The running helper closes after loss of its lease. Wait for file handles.
   for($i=0;$i -lt 35 -and (Test-Path -LiteralPath $userDir);$i++) {
    try {Remove-Item -LiteralPath $userDir -Recurse -Force -ErrorAction Stop} catch {Start-Sleep -Seconds 1}
   }
   if(Test-Path -LiteralPath $userDir) {throw 'Task removed, but some protected files are still in use. Retry uninstall after restarting Windows.'}
  }
  exit 0
 }
 if(-not $SensorSource) {throw 'No sensor package supplied.'}
 Assert-RealDir $SensorSource
 $manifest=Get-Content -LiteralPath (Join-Path $SensorSource 'bridge-manifest.json') -Raw | ConvertFrom-Json
 $files=@(Get-RegularTree $SensorSource | Where-Object {$_.Name -ne 'bridge-manifest.json'})
 if($files.Count -ne @($manifest.files.PSObject.Properties).Count) {throw 'Incomplete sensor package.'}
 foreach($p in $files) {
  $relative=$p.FullName.Substring($SensorSource.TrimEnd('\').Length+1).Replace('\','/')
  $claim=$manifest.files.PSObject.Properties[$relative]
  if(-not $claim -or (Get-FileHash -LiteralPath $p.FullName -Algorithm SHA256).Hash -ine [string]$claim.Value) {throw "Sensor package verification failed: $relative"}
 }
 foreach($must in @('TowerLCD.BridgeLauncher.exe','TowerLCD.Sensors.exe','LibreHardwareMonitorLib.dll')) {
  if(-not $manifest.files.PSObject.Properties[$must]) {throw "Sensor package missing $must"}
 }
 if(-not (Test-Path -LiteralPath $base)) {New-Item -ItemType Directory -Path $base | Out-Null;Set-ProtectedDirectory $base 'S-1-5-32-545'}
 Assert-ProtectedDirectory $base 'S-1-5-32-545'
 if(-not (Test-Path -LiteralPath $userDir)) {New-Item -ItemType Directory -Path $userDir | Out-Null;Set-ProtectedDirectory $userDir $sid}
 Assert-ProtectedDirectory $userDir $sid
 $versionDir='v0280-'+[Guid]::NewGuid().ToString('N')
 $dest=Join-Path $userDir $versionDir
 New-Item -ItemType Directory -Path $dest | Out-Null
 # Explicit owner/DACL on the version root; children inherit only administrator write.
 Set-ProtectedDirectory $dest $sid
 Assert-ProtectedDirectory $dest $sid
 $registered=$false;$oldXml=$null;$oldSddl=$null
 $pointerPublished=$false
 $pointer=Join-Path $userDir 'active.json'
 $temp=Join-Path $userDir ('active-'+[Guid]::NewGuid().ToString('N')+'.json')
 $pointerBackup=Join-Path $userDir ('active-previous-'+[Guid]::NewGuid().ToString('N')+'.json')
 if($old) {$oldXml=$old.Xml;$oldSddl=$old.GetSecurityDescriptor(7)}
 try {
  foreach($p in $files) {
   $relative=$p.FullName.Substring($SensorSource.TrimEnd('\').Length+1).Replace('\','/')
   if($relative -in @('snapshot.json','active.json','temp') -or $relative.StartsWith('temp/',[StringComparison]::OrdinalIgnoreCase)){throw 'Reserved sensor package path.'}
   $target=Join-Path $dest $relative
   $parent=Split-Path -Parent $target
   if(-not (Test-Path -LiteralPath $parent)) {New-Item -ItemType Directory -Path $parent -Force | Out-Null}
   Copy-Item -LiteralPath $p.FullName -Destination $target
   Set-ProtectedFile $target $sid
   if((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ine [string]$manifest.files.PSObject.Properties[$relative].Value) {throw 'Copied sensor binary hash mismatch.'}
  }
  # Set explicit owner on EACH item. Inheritance alone cannot prevent the
  # creating administrator's normal token from gaining owner WRITE_DAC.
  foreach($dir in (Get-ChildItem -LiteralPath $dest -Directory -Recurse -Force)) {
   Set-ProtectedDirectory $dir.FullName $sid
  }
  foreach($file in (Get-RegularTree $dest)) {
   Set-ProtectedFile $file.FullName $sid
   $relative=$file.FullName.Substring($dest.Length+1).Replace('\','/')
   if((Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash -ine [string]$manifest.files.PSObject.Properties[$relative].Value) {throw 'Protected sensor binary hash mismatch.'}
  }
  $runtimeTemp=Join-Path $dest 'temp'
  New-Item -ItemType Directory -Path $runtimeTemp | Out-Null
  Set-ProtectedDirectory $runtimeTemp $sid
  $snapshot=Join-Path $dest 'snapshot.json'
  [IO.File]::WriteAllText($snapshot,'{}')
  Set-ProtectedFile $snapshot $sid
  $definition=$scheduler.NewTask(0)
  $definition.RegistrationInfo.Description='TowerLCD Studio private read-only hardware sensor reader. Runs on demand while Studio needs readings.'
  $definition.Principal.UserId=$sid
  $definition.Principal.LogonType=3 # Interactive token, same signed-in admin user.
  $definition.Principal.RunLevel=1
  $definition.Settings.Enabled=$false # Do not permit execution until persisted task and permissions are verified.
  $definition.Settings.AllowDemandStart=$true
  $definition.Settings.MultipleInstances=2 # Ignore new requests while active.
  $definition.Settings.ExecutionTimeLimit='PT0S'
  $definition.Settings.DisallowStartIfOnBatteries=$false
  $definition.Settings.StopIfGoingOnBatteries=$false
  $definition.Settings.Hidden=$false
  $exec=$definition.Actions.Create(0)
  $exec.Path=Join-Path $dest 'TowerLCD.BridgeLauncher.exe'
  $exec.Arguments='--bridge'
  $exec.WorkingDirectory=$dest
  # User has only file read/execute. No modification, deletion or ownership.
  $sddl="O:BAG:BAD:P(A;;FA;;;SY)(A;;FA;;;BA)(A;;FRFX;;;$sid)"
  if($old) {
   $oldExe=Join-Path (Split-Path -Parent ([string]$old.Definition.Actions.Item(1).Path)) 'TowerLCD.Sensors.exe'
   try {$old.Stop(0)} catch {}
   for($wait=0;$wait -lt 32;$wait++) {
    $running=@(Get-CimInstance Win32_Process -Filter "Name='TowerLCD.Sensors.exe'" | Where-Object {$_.ExecutablePath -ieq $oldExe})
    if($running.Count -eq 0){break}
    Start-Sleep -Seconds 1
   }
   if($running.Count -gt 0) {throw 'The previous protected reader has not stopped. Restart Windows and retry.'}
  }
  $null=$folder.RegisterTaskDefinition($name,$definition,54,$sid,$null,3,$sddl)
  $registered=$true
  $task=$folder.GetTask($name)
  Assert-OwnedTask $task $userDir $sid
  Assert-TaskPermissions $task $sid
  if($task.Enabled) {throw 'Sensor task became enabled before permission verification.'}
  $task.Enabled=$true
  $task=$folder.GetTask($name)
  Assert-OwnedTask $task $userDir $sid
  Assert-TaskPermissions $task $sid
  if(-not $task.Enabled) {throw 'Windows did not enable the verified sensor task.'}
  # The normal-token app reads this protected pointer. It is never used as an elevated command.
  @{version='0.28.0';directory=$versionDir;task=$name;sid=$sid} | ConvertTo-Json -Compress | Set-Content -LiteralPath $temp -Encoding ASCII
  Set-ProtectedFile $temp $sid
  Publish-SensorPointer $temp $pointer $pointerBackup
  $pointerPublished=$true
  Set-ProtectedFile $pointer $sid
 } catch {
  $failure=$_
  $rollbackErrors=@()
  try {Restore-SensorPointer $pointer $pointerBackup $pointerPublished} catch {$rollbackErrors+=('pointer: '+$_.Exception.Message)}
  if($registered) {
   try {if($oldXml) {$null=$folder.RegisterTask($name,$oldXml,54,$sid,$null,3,$oldSddl)} else {$folder.DeleteTask($name,0)}} catch {$rollbackErrors+=('task: '+$_.Exception.Message)}
  }
  # Never remove a verified executable if a rollback failed and the
  # scheduler might still reference its directory.
  if($rollbackErrors.Count -eq 0) {
   try {Remove-Item -LiteralPath $dest -Recurse -Force} catch {}
   if(Test-Path -LiteralPath $temp) {try {Remove-Item -LiteralPath $temp -Force} catch {}}
   throw $failure
  }
  throw ('Sensor update failed: '+$failure.Exception.Message+'. Rollback needs attention: '+($rollbackErrors -join '; '))
 }
 exit 0
} catch {
 Add-Type -AssemblyName System.Windows.Forms
 [void][System.Windows.Forms.MessageBox]::Show($_.Exception.Message,'TowerLCD sensor permission setup','OK','Error')
 exit 1
}
