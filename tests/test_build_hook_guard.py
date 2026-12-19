"""Test exact-source hook isolation and local workflow rename without PyInstaller."""
import sys,tempfile,types,runpy,inspect
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from build_hook_guard import prepare_project_hooks
from install_runtime import SetupError
import tower_workflow as wf

src=Path(__file__).resolve().parents[1]
assert not (src/'workflow.py').exists()
for file in list(src.glob('*.py'))+list((src/'tests').glob('test_*.py')):
    import ast
    for node in ast.walk(ast.parse(file.read_text(encoding='utf-8'))):
        if isinstance(node,ast.Import):assert all(alias.name!='workflow' for alias in node.names),file
        elif isinstance(node,ast.ImportFrom):assert node.module!='workflow',file
assert Path(inspect.getfile(wf)).resolve()==src/'tower_workflow.py'
layers=[{'x':0,'y':0,'w':10,'h':10,'kind':'Shape'},{'x':20,'y':0,'w':10,'h':10,'kind':'Shape'}]
group=wf.nest(layers)
assert len(group)==1 and wf.selection(layers,[layers[0]])==layers
wf.unnest(layers);assert not any(wf.path(l) for l in layers)
with tempfile.TemporaryDirectory() as folder:
    folder=Path(folder);site=folder/'venv'/'Lib'/'site-packages';hooks=site/'_pyinstaller_hooks_contrib'/'stdhooks';hooks.mkdir(parents=True)
    # The stale unrelated hook for workflow is no longer matched; a future
    # first-party collision can only receive an exact-path-checked local hook.
    for n in ('workflow','spectrum','numpy'):(hooks/f'hook-{n}.py').write_text('raise RuntimeError("unrelated hook")')
    dest=folder/'project-hooks'
    assert prepare_project_hooks(src,folder/'venv',dest)==['spectrum']
    assert not (dest/'hook-numpy.py').exists() and not (dest/'hook-workflow.py').exists()
    hook=runpy.run_path(str(dest/'hook-spectrum.py'))['hook']
    hook(types.SimpleNamespace(__file__=str(src/'spectrum.py')))
    try:hook(types.SimpleNamespace(__file__=str(site/'spectrum'/'__init__.py')));raise AssertionError('Foreign path accepted')
    except RuntimeError:pass
    assert (hooks/'hook-spectrum.py').read_text()=='raise RuntimeError("unrelated hook")'
    special=hooks/'pre_safe_import_module';special.mkdir();(special/'hook-spectrum.py').write_text('')
    try:prepare_project_hooks(src,folder/'venv',folder/'special');raise AssertionError('Special hook collision accepted')
    except SetupError:pass
print('Internal module rename, nested workflow, collision isolation, dependency-hook preservation and refusal of foreign paths verified.')
