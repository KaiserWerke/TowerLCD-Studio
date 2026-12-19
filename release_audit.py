"""Local source gate. No network, publishing, installations or user-data traversal.
SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations
import argparse,hashlib,json,re,stat,zipfile
from pathlib import Path
from install_runtime import verify_source,SetupError
from release_archive import validate_names
from sentinel_runtime import VERSION

SRC=Path(__file__).resolve().parent
ART={'TowerLCD.ico','docs/preset-preview.png','docs/portrait-preview.png','docs/music-preview.png'}|{f'assets/{kind}/{i:02}.png' for kind in ('prism','tube') for i in range(21)}
SAFE_SUFFIX={'.py','.ps1','.cmd','.cs','.csproj','.go','.md','.txt','.patch','.yml','.yaml','.png','.ico'}
ROOT_DOCS={'LICENSE','.gitignore','.gitattributes'}
# Detect accidental credentials/private Windows paths without printing their contents.
SENSITIVE=[
    re.compile(rb'[A-Za-z]:[\\/]+Users[\\/]+[^\\/\x22\x27\s]+[\\/]',re.I),
    re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH |ENCRYPTED )?' + b'PRIVATE KEY-----'),
    re.compile(rb'(?i)(?:ghp_|github_pat_)[A-Za-z0-9_]{25,}'),
]
def sha(data):return hashlib.sha256(data).hexdigest()

def check_files(members,manifest):
    expected=set(manifest['files'])|{'package-manifest.json'}
    if set(members)!=expected:raise SetupError('Source package has unverified or missing entries.')
    validate_names(members)
    if manifest.get('version')!=VERSION:raise SetupError('Wrong source version.')
    for name in sorted(members):
        p=Path(name);ext=p.suffix.lower()
        if ext in ('.png','.ico') and name not in ART:raise SetupError('Unreviewed image asset: '+name)
        if name!='package-manifest.json' and name not in ROOT_DOCS and ext not in SAFE_SUFFIX:raise SetupError('Unexpected source file type: '+name)
        raw=members[name]
        if name!='package-manifest.json' and sha(raw)!=manifest['files'][name]:raise SetupError('Source hash mismatch: '+name)
        if name!='package-manifest.json' and ext not in ('.png','.ico'):
            if any(pattern.search(raw) for pattern in SENSITIVE):raise SetupError('Possible personal path or credential in repository file: '+name)
    if not ART<=set(members):raise SetupError('Reviewed artwork is missing.')
    if not {'LICENSE','CREDITS.md','THIRD_PARTY.md','README.md','SECURITY.md','docs/kraken-transport.patch','docs/github-release.md','docs/beta-release-notes.md','public_release.py','.github/workflows/checks.yml'}<=set(members):raise SetupError('Release documentation missing.')
    transport=members['thermaltake_lcd.py']
    if b'Kraken LCD Studio 0.3.1' not in transport or b'SPDX-License-Identifier: GPL-3.0-or-later' not in transport:raise SetupError('Transport provenance notice is missing.')
    return {'version':VERSION,'source_manifest_verified':True,'source_files':len(members),
            'reviewed_artwork_files':len(ART),'embedded_executables':0,
            'public_source_approved':False,'public_binary_approved':False,
            'proposed_channel':'online source installer','windows_validation':'0.29 online installer and 0.30 custom-preset acceptance reported by maintainer on one PC; final beta version and clean Windows untested','pending':['Maintainer contribution rights and final publication approval','Clean Windows installation and community beta hardware testing','Public repository publication','Separate offline binary redistribution and corresponding-source review']}

def audit_tree(source=SRC):
    source=Path(source);manifest=verify_source(source)
    names=set(manifest['files'])|{'package-manifest.json'}
    members={name:(source/name).read_bytes() for name in names}
    return check_files(members,manifest)

def audit_archive(path):
    with zipfile.ZipFile(path) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if len(infos)>3000 or sum(i.file_size for i in infos)>100*1024*1024:raise SetupError('Unexpected source archive size.')
        validate_names(names)
        if any(not n.startswith('TowerLCD/') for n in names):raise SetupError('Unexpected archive root.')
        if any(i.is_dir() or stat.S_IFMT(i.external_attr>>16) not in (0,stat.S_IFREG) or i.flag_bits&1 for i in infos):raise SetupError('Unreviewed archive member.')
        members={i.filename[len('TowerLCD/'):]:z.read(i) for i in infos}
        manifest=json.loads(members['package-manifest.json'])
        return check_files(members,manifest)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--archive',type=Path);p.add_argument('--output',type=Path)
    args=p.parse_args();report=audit_archive(args.archive) if args.archive else audit_tree()
    data=json.dumps(report,indent=2)+'\n'
    if args.output:args.output.write_text(data,encoding='utf-8')
    print(data,end='')
