// Local event needed only to signal continued demand. It conveys no commands or data.
using System.Runtime.InteropServices;
using System.Security.Principal;
using System.Diagnostics;

internal sealed class SensorLease : IDisposable {
    private IntPtr handle;
    private readonly Stopwatch sinceSignal = Stopwatch.StartNew();
    [StructLayout(LayoutKind.Sequential)]
    private struct SecurityAttributes { public int Length; public IntPtr Descriptor; public int Inherit; }
    [DllImport("advapi32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    private static extern bool ConvertStringSecurityDescriptorToSecurityDescriptorW(string sddl, uint revision, out IntPtr sd, out uint size);
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    private static extern IntPtr CreateEventW(ref SecurityAttributes sa, bool manualReset, bool initialState, string name);
    [DllImport("kernel32.dll")] private static extern IntPtr LocalFree(IntPtr p);
    [DllImport("kernel32.dll", SetLastError=true)] private static extern uint WaitForSingleObject(IntPtr h, uint ms);
    [DllImport("kernel32.dll")] private static extern bool CloseHandle(IntPtr h);
    public SensorLease() {
        using var identity=WindowsIdentity.GetCurrent();
        string sid=identity.User?.Value ?? throw new InvalidOperationException("User SID unavailable");
        // Same user can only signal this local kernel event. Medium integrity label
        // permits the standard-token Studio to SetEvent. Nothing is executed on signal.
        string sddl=$"D:P(A;;GA;;;SY)(A;;GA;;;BA)(A;;0x00100002;;;{sid})S:(ML;;NW;;;ME)";
        if(!ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl,1,out IntPtr sd,out _))
            throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
        try {
            var sa=new SecurityAttributes{Length=Marshal.SizeOf<SecurityAttributes>(),Descriptor=sd,Inherit=0};
            handle=CreateEventW(ref sa,false,false,"Local\\TowerLCD.SensorLease."+sid);
            if(handle==IntPtr.Zero)throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
        } finally { LocalFree(sd); }
    }
    public bool Needed() {
        uint result=WaitForSingleObject(handle,0);
        if(result==0)sinceSignal.Restart();
        else if(result!=258)throw new InvalidOperationException("Sensor demand event unavailable");
        return sinceSignal.Elapsed.TotalSeconds<25;
    }
    public void Dispose() { if(handle!=IntPtr.Zero){CloseHandle(handle);handle=IntPtr.Zero;} }
}
