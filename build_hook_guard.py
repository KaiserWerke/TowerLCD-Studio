"""Scope unrelated PyInstaller hook name collisions to verified, local modules."""
from pathlib import Path
import sys
from install_runtime import SetupError

def prepare_project_hooks(source,venv,output):
    source=Path(source).resolve();site=Path(venv)/'Lib'/'site-packages';output=Path(output)
    modules={p.stem:p.resolve() for p in source.glob('*.py') if p.is_file() and not p.is_symlink()}
    # Accidentally shadowing a standard-library module needs a real source rename.
    shadowed=set(modules)&sys.stdlib_module_names
    if shadowed:raise SetupError('Rename conflicting internal modules before building: '+', '.join(sorted(shadowed)))
    roots=[site/'PyInstaller'/'hooks',site/'_pyinstaller_hooks_contrib'/'stdhooks']
    hits={}
    for root in roots:
        if not root.is_dir():continue
        for name,path in modules.items():
            for special in ('pre_find_module_path','pre_safe_import_module'):
                if (root/special/('hook-'+name+'.py')).is_file():
                    raise SetupError('Internal module conflicts with a special PyInstaller hook: '+name)
            if (root/('hook-'+name+'.py')).is_file():hits[name]=path
    output.mkdir(parents=True,exist_ok=True)
    for name,path in sorted(hits.items()):
        # PyInstaller gives command-line hooks precedence. The no-op applies
        # ONLY when Analysis resolved the exact verified first-party file.
        # Never remove global hook files or disable actual dependency hooks.
        script=f'''from pathlib import Path

def hook(hook_api):
    expected = Path({str(path)!r}).resolve()
    actual = Path(hook_api.__file__).resolve()
    if actual != expected:
        raise RuntimeError("Project hook refused a non-TowerLCD module: "+str(actual))
'''
        (output/('hook-'+name+'.py')).write_text(script,encoding='utf-8')
    return sorted(hits)
