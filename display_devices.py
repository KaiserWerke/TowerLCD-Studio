"""Device boundary for the playback engine. No HID imports in virtual mode."""
from dataclasses import dataclass
import re,time
from display_geometry import valid_size,DEFAULT_SIZE
from pathlib import Path
from sentinel_runtime import atomic_json, read_json

PHYSICAL='physical'
VIRTUAL='virtual'

@dataclass(frozen=True)
class DeviceSpec:
    id: str
    label: str
    width: int=480
    height: int=128
    transport: str='HID'

DEVICES={
    PHYSICAL:DeviceSpec('thermaltake-264a-233d','Thermaltake 3.9-inch LCD'),
    VIRTUAL:DeviceSpec('virtual-480x128','Virtual LCD',transport='Memory'),
    'virtual-320x320':DeviceSpec('virtual-320x320','Square LCD',320,320,'Memory'),
    'virtual-480x480':DeviceSpec('virtual-480x480','Square LCD',480,480,'Memory'),
    'virtual-640x480':DeviceSpec('virtual-640x480','4:3 LCD',640,480,'Memory'),
    'virtual-800x480':DeviceSpec('virtual-800x480','Wide LCD',800,480,'Memory'),
    'virtual-1024x600':DeviceSpec('virtual-1024x600','Wide LCD',1024,600,'Memory'),
    'virtual-1280x720':DeviceSpec('virtual-1280x720','HD LCD',1280,720,'Memory'),
    'virtual-800x200':DeviceSpec('virtual-800x200','Ultra-wide LCD',800,200,'Memory'),
    'virtual-480x800':DeviceSpec('virtual-480x800','Tall LCD',480,800,'Memory'),
}

def is_virtual(target):
    return isinstance(target,str) and device_spec(target) is not None and target!=PHYSICAL

def device_spec(target):
    if not isinstance(target,str):return None
    if target in DEVICES:return DEVICES[target]
    match=re.fullmatch(r'virtual-(\d{2,4})x(\d{2,4})',target)
    if match:
        size=tuple(map(int,match.groups()))
        if valid_size(size) and target==f'virtual-{size[0]}x{size[1]}':return DeviceSpec(target,'Custom LCD',*size,'Memory')
    return None

def virtual_target(width,height):
    if not valid_size((width,height)):raise ValueError('Use 64–1920 pixels per side and at most 1,048,576 total pixels.')
    return VIRTUAL if (width,height)==DEFAULT_SIZE else f'virtual-{width}x{height}'

def target_size(target):
    spec=device_spec(target)
    if spec is None:raise ValueError('Unknown display output')
    return (spec.width,spec.height)

def target_label(target):
    spec=device_spec(target)
    return f'{spec.label} · {spec.width} × {spec.height}' if spec else 'Unknown output'

def output_scene(c,target):
    """Apply the output's native dimensions after resolving an activity scene."""
    from display_orientation import projected
    return projected({**c,'display_size':list(target_size(target))})

def target_from(data):
    # An absent config preserves the old physical default. Invalid explicit
    # modes fail closed to virtual rather than opening hardware unexpectedly.
    value=data.get('output',PHYSICAL) if isinstance(data,dict) else VIRTUAL
    return value if device_spec(value) is not None else VIRTUAL

def read_target(root):
    path=Path(root)/'device-output.json'
    return target_from(read_json(path,None) or {'output':VIRTUAL}) if path.exists() else PHYSICAL

def write_target(root,target):
    if device_spec(target) is None:raise ValueError('Unknown display output')
    atomic_json(Path(root)/'device-output.json',{'output':target})

class VirtualLCD:
    output_target=VIRTUAL
    def __init__(self,target=VIRTUAL):
        self.output_target=target;self.size=target_size(target);self.opened=False;self.last_frame=None
    def __enter__(self):
        self.opened=True;return self
    def __exit__(self,*_):
        self.opened=False;self.last_frame=None
    def heartbeat(self):
        if not self.opened:raise RuntimeError('Virtual LCD is closed')
    def send_jpeg(self,jpeg,log_frame=False):
        self.heartbeat()
        if not isinstance(jpeg,bytes) or not (jpeg.startswith(b'\xff\xd8') and jpeg.endswith(b'\xff\xd9')):
            raise ValueError('Virtual LCD requires a complete JPEG frame')
        from PIL import Image
        import io
        with Image.open(io.BytesIO(jpeg)) as im:
            if im.size!=self.size:raise ValueError(f'JPEG dimensions {im.size} do not match virtual display {self.size}')
        self.last_frame=jpeg

class PhysicalLCD:
    output_target=PHYSICAL
    def __init__(self):
        from thermaltake_lcd import ThermaltakeLcd
        self.driver=ThermaltakeLcd()
    def __enter__(self):
        self.driver.__enter__();self.last_heartbeat=time.monotonic();self.validated=None;return self
    def __exit__(self,*args):
        return self.driver.__exit__(*args)
    def send_jpeg(self,payload,log_frame=False):
        # Guard the protocol boundary against accidentally sending another
        # virtual workspace's dimensions. Header-only validation, not decoding.
        if payload is not self.validated:
            from PIL import Image
            import io
            with Image.open(io.BytesIO(payload)) as im:
                if im.format!='JPEG' or im.size!=(480,128):
                    raise ValueError("The Tower 300 LCD accepts native 480 × 128 JPEG frames only.")
            self.validated=payload
        return self.driver.send_jpeg(payload,log_frame=log_frame)
    def heartbeat(self):
        self.driver.command.send(self.driver._padded((0x82,1,0,0x80),440));self.last_heartbeat=time.monotonic()

def make_device(target):
    if is_virtual(target):return VirtualLCD(target)
    if target==PHYSICAL:return PhysicalLCD()
    raise ValueError('Unsupported display output')

def heartbeat(lcd):
    # Compatibility for transport test doubles.
    fn=getattr(lcd,'heartbeat',None)
    if callable(fn):return fn()
    return lcd.command.send(lcd._padded((0x82,1,0,0x80),440))

def delivered(health,lcd):
    if is_virtual(getattr(lcd,'output_target',PHYSICAL)):health.virtual_frame()
    else:health.ack()

def detect_physical():
    """Read-only Windows HID interface enumeration; never open a device."""
    try:
        from thermaltake_lcd import ThermaltakeLcd
        paths=ThermaltakeLcd.interface_paths()
        interfaces={i for i in (0,1) if any(f'&mi_{i:02d}' in p.lower() for p in paths)}
        if len(interfaces)==2:return ('Detected','Both HID interfaces found. Detection does not guarantee exclusive access or visible output.')
        if paths:return ('Incomplete detection','Only part of the expected LCD interface pair is visible to Windows.')
        return ('Not detected','Windows does not expose VID 264A / PID 233D. Check the LCD USB connection and Device Manager.')
    except Exception as exc:
        return ('Detection unavailable',str(exc)[:250])
