"""Launch Studio roles identically from Python source or a native one-folder bundle."""
import sys
from pathlib import Path
def frozen():return bool(getattr(sys,'frozen',False))
def app_command(script,*args):
    return [sys.executable,*args] if frozen() else [sys.executable,str(Path(script).resolve()),*args]
def entrypoint(script):
    return str(Path(sys.executable).resolve()) if frozen() else str(Path(script).resolve())
