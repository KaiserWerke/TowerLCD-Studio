"""Launch non-bundled Windows utilities without a frozen app's DLL search path.

PyInstaller sets SetDllDirectoryW to its extracted runtime folder. External
PowerShell, FFmpeg and sensor processes must not inherit that altered search
path. The normal source runtime uses subprocess unchanged.
"""
from __future__ import annotations
import os,sys,subprocess,threading,ctypes
from pathlib import Path
from contextlib import contextmanager
_lock=threading.RLock()

def frozen_windows():
    return os.name=='nt' and bool(getattr(sys,'frozen',False))

def environment(original=None):
    env=dict(os.environ if original is None else original)
    if not frozen_windows():return env
    root=Path(sys._MEIPASS).resolve()
    parts=[]
    for part in env.get('PATH','').split(os.pathsep):
        if not part:continue
        try:
            if Path(part.strip('"')).resolve().is_relative_to(root):continue
        except OSError:pass
        parts.append(part)
    env['PATH']=os.pathsep.join(parts)
    # A newly launched independent frozen executable must initialize its own
    # bootloader environment, not reuse this installer's temporary folder.
    env['PYINSTALLER_RESET_ENVIRONMENT']='1'
    return env

@contextmanager
def external_dll_search():
    if not frozen_windows():
        yield;return
    with _lock:
        k=ctypes.WinDLL('kernel32',use_last_error=True)
        k.GetDllDirectoryW.argtypes=[ctypes.c_uint32,ctypes.c_wchar_p];k.GetDllDirectoryW.restype=ctypes.c_uint32
        k.SetDllDirectoryW.argtypes=[ctypes.c_wchar_p];k.SetDllDirectoryW.restype=ctypes.c_int
        buf=ctypes.create_unicode_buffer(32768)
        n=k.GetDllDirectoryW(len(buf),buf)
        if n>=len(buf):raise OSError('DLL search directory too long')
        previous=buf.value if n else None
        if not k.SetDllDirectoryW(None):raise ctypes.WinError(ctypes.get_last_error())
        try:yield
        finally:
            if not k.SetDllDirectoryW(previous):raise ctypes.WinError(ctypes.get_last_error())

def popen(*args,**kwargs):
    if not frozen_windows():return subprocess.Popen(*args,**kwargs)
    kwargs['env']=environment(kwargs.get('env'))
    with external_dll_search():return subprocess.Popen(*args,**kwargs)

def run(*args,**kwargs):
    if not frozen_windows():return subprocess.run(*args,**kwargs)
    kwargs['env']=environment(kwargs.get('env'))
    with external_dll_search():return subprocess.run(*args,**kwargs)

def check_output(*args,**kwargs):
    if not frozen_windows():return subprocess.check_output(*args,**kwargs)
    kwargs['env']=environment(kwargs.get('env'))
    with external_dll_search():return subprocess.check_output(*args,**kwargs)
