"""Build-only native launcher with the pinned, verified official Go toolchain."""
import hashlib,os,shutil,subprocess,tempfile,urllib.request,zipfile
from pathlib import Path
GO_VERSION='1.26.4'
GO_ARCHIVE=f'go{GO_VERSION}.windows-amd64.zip'
GO_SHA='3ca8fb4630b07c419cbdd51f754e31363cfcfb83b3a5354d9e895c90be2cc345'
def sha(p):
    with Path(p).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def build_launcher(source,output,progress=lambda *_:None):
    from install_runtime import SetupError
    cache=Path(os.environ['LOCALAPPDATA'])/'TowerLCDBuild';cache.mkdir(exist_ok=True)
    archive=cache/GO_ARCHIVE
    if not archive.is_file() or sha(archive)!=GO_SHA:
        progress('Downloading verified native launcher build tool (one-time, 71 MB)',71)
        pending=cache/(GO_ARCHIVE+'.download')
        try:
            with urllib.request.urlopen('https://go.dev/dl/'+GO_ARCHIVE,timeout=90) as response,pending.open('wb') as out:
                shutil.copyfileobj(response,out)
            if sha(pending)!=GO_SHA:raise SetupError('Go build-tool checksum did not match the official release. No privileged helper installed.')
            pending.replace(archive)
        finally:pending.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(prefix='TowerLCD-native-launcher-') as tmp:
        tmp=Path(tmp)
        with zipfile.ZipFile(archive) as z:
            for name in z.namelist():
                if not name.startswith('go/') or not (tmp/name).resolve().is_relative_to(tmp.resolve()):
                    raise SetupError('Unexpected Go archive path.')
            z.extractall(tmp)
        go=tmp/'go'/'bin'/'go.exe'
        env={**os.environ,'GO111MODULE':'off','GOTOOLCHAIN':'local','GOPROXY':'off','GOSUMDB':'off','GOENV':'off','GOFLAGS':'','GOROOT':str(tmp/'go'),'GOCACHE':str(cache/'go-cache'),'CGO_ENABLED':'0','GOOS':'windows','GOARCH':'amd64'}
        target=Path(output)/'TowerLCD.BridgeLauncher.exe'
        progress('Building native, environment-isolated sensor launcher',73)
        p=subprocess.run([str(go),'build','-trimpath','-ldflags=-s -w -H windowsgui','-o',str(target),str(Path(source)/'native'/'launcher'/'main.go')],env=env,capture_output=True,text=True,timeout=600)
        if p.returncode or not target.is_file():raise SetupError('Native launcher build failed: '+p.stderr[-600:])
        shutil.copy2(tmp/'go'/'LICENSE',Path(output)/'GO-LICENSE.txt')
    return target
