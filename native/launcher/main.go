// Windows native launch guard. Only fixed protected sibling executable and argument.
// Build standard library only, no third-party dependencies. No network, shell or user input.
package main

import (
 "os"
 "os/exec"
 "path/filepath"
 "syscall"
 "unsafe"
)

func systemDirectory(proc string) string {
 // Go's Windows syscall loads this known system DLL. No PATH lookup.
 k := syscall.NewLazyDLL("kernel32.dll")
 f := k.NewProc(proc)
 b := make([]uint16, 32768)
 n, _, _ := f.Call(uintptr(unsafe.Pointer(&b[0])), uintptr(len(b)))
 if n == 0 || n >= uintptr(len(b)) { os.Exit(3) }
 return syscall.UTF16ToString(b[:n])
}

func main() {
 if len(os.Args) != 2 || os.Args[1] != "--bridge" { os.Exit(2) }
 self, err := os.Executable()
 if err != nil { os.Exit(3) }
 dir := filepath.Dir(self)
 exe := filepath.Join(dir, "TowerLCD.Sensors.exe")
 windows := systemDirectory("GetWindowsDirectoryW")
 sysdir := systemDirectory("GetSystemDirectoryW")
 tmp := filepath.Join(dir, "temp")
 if err := os.MkdirAll(tmp, 0700); err != nil { os.Exit(4) }
 cmd := exec.Command(exe, "--bridge")
 cmd.Dir = dir
 // Explicit allowlist; never inherit user-controlled CLR profiler/startup hooks,
 // DLL search PATH, DOTNET_ROOT, TEMP or other runtime injection variables.
 cmd.Env = []string{"SystemRoot="+windows, "WINDIR="+windows, "SystemDrive="+filepath.VolumeName(windows),
  "PATH="+sysdir, "TEMP="+tmp, "TMP="+tmp, "DOTNET_CLI_TELEMETRY_OPTOUT=1", "DOTNET_EnableDiagnostics=0"}
 cmd.SysProcAttr = &syscall.SysProcAttr{HideWindow:true, CreationFlags:0x08000000}
 if err := cmd.Run(); err != nil { os.Exit(5) }
}
