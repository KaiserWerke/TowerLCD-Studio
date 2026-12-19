// TowerLCD local, read-only telemetry adapter. No listeners, no remote commands.
// Hardware library: LibreHardwareMonitorLib (MPL-2.0; see THIRD_PARTY.md).
using LibreHardwareMonitor.Hardware;
using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Security.Principal;

bool bridge = args.Length == 1 && args[0] == "--bridge";
if (!bridge) { Console.InputEncoding = new UTF8Encoding(false); Console.OutputEncoding = new UTF8Encoding(false); }
CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
CultureInfo.CurrentUICulture = CultureInfo.InvariantCulture;
bool elevated = false;
if (OperatingSystem.IsWindows()) {
    using var identity = WindowsIdentity.GetCurrent();
    elevated = new WindowsPrincipal(identity).IsInRole(WindowsBuiltInRole.Administrator);
}
var computer = new Computer {
    IsCpuEnabled=true, IsGpuEnabled=true, IsMemoryEnabled=true,
    IsMotherboardEnabled=true, IsControllerEnabled=false, IsStorageEnabled=true,
    IsNetworkEnabled=true
};
if (args.Length != 0 && !bridge) { Environment.ExitCode=2; return; }
string snapshot = Path.Combine(AppContext.BaseDirectory,"snapshot.json");
void Publish(object value) {
    string line=JsonSerializer.Serialize(value);
    if(!bridge) { Console.WriteLine(line); return; }
    // Only the protected installed directory is writable; no user supplied path.
    byte[] bytes = new UTF8Encoding(false).GetBytes(line);
    for(int attempt=0;;attempt++) {
        try {
            using var stream = new FileStream(snapshot,FileMode.Open,FileAccess.Write,FileShare.Read);
            stream.SetLength(0);stream.Write(bytes);stream.Flush();return;
        } catch(IOException) when(attempt<3) { Thread.Sleep(40); }
    }
}
object Sample() {
    var children=new List<object>();var warnings=new List<string>();
    foreach(var hw in computer.Hardware) {
        try { children.Add(ReadHardware(hw)); }
        catch(Exception e) { warnings.Add(hw.Name+": "+e.GetType().Name); }
    }
    return new {ok=true,protocol=1,elevated,updated=DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()/1000.0,warnings,
        tree=new {Text="Computer",Children=children}};
}
try {
    if(bridge && !elevated) throw new InvalidOperationException("Protected sensor task is not elevated");
    using var lease = bridge ? new SensorLease() : null;
    computer.Open();
    if(bridge) {
        while(lease!.Needed()) {
            Publish(Sample());
            Thread.Sleep(1000);
        }
        // A stopped lease cannot leave readings that look current.
        Publish(new {ok=false,protocol=1,elevated,updated=DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()/1000.0,error="Sensor lease idle"});
    } else {
        string? command;
        while ((command=Console.ReadLine()) != null) {
            if(command=="close")break;
            if(command!="sample"){Publish(new {ok=false,error="Unknown request"});continue;}
            Publish(Sample());
        }
    }
}
catch(Exception e) {
    try{Publish(new {ok=false,protocol=1,elevated,updated=DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()/1000.0,error=e.GetType().Name+": "+e.Message});}catch{}
    Environment.ExitCode=1;
}
finally { try { computer.Close(); } catch {} }

static object ReadHardware(IHardware hw) {
    hw.Update();
    var children = new List<object>();
    foreach(var sensor in hw.Sensors) {
        if(sensor.Value is not float value || !float.IsFinite(value)) continue;
        var unit = sensor.SensorType.ToString() switch {
            "Temperature" => "°C", "Load" or "Control" or "Level" => "%",
            "Clock" or "Frequency" => "MHz", "Fan" => "RPM",
            "Power" => "W", "Voltage" => "V", "Current" => "A",
            "Data" => "GB", "SmallData" => "MB", "Throughput" => "KB/s",
            "Energy" => "mWh", "TimeSpan" => "s", _ => ""
        };
        // LHM throughput sensors use bytes/second; convert to the app's KB/s.
        if (sensor.SensorType.ToString()=="Throughput") value/=1024f;
        children.Add(new { Text=sensor.Name, SensorId=sensor.Identifier.ToString(),
            Value=value.ToString("0.######",CultureInfo.InvariantCulture)+(unit==""?"":" "+unit),
            Children=Array.Empty<object>() });
    }
    foreach(var sub in hw.SubHardware) {
        try { children.Add(ReadHardware(sub)); } catch {}
    }
    return new { Text=hw.Name, HardwareId=hw.Identifier.ToString(), Children=children };
}
