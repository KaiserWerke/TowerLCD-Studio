"""Build a reviewed source-only online setup archive and SHA-256 checksum.

The command creates local files; it does not build or download third-party
executables, modify the installation, sign, upload, or publish anything.
"""
from __future__ import annotations
import argparse,hashlib,re,stat,tempfile,zipfile
from pathlib import Path
from install_runtime import SOURCE,SetupError,verify_source
from release_audit import audit_tree,audit_archive
from sentinel_runtime import VERSION

def digest(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def build(source=SOURCE,output=None):
    source=Path(source).resolve()
    output=Path(output or source/'release-output').resolve()
    if output.is_relative_to(source) and not output.is_relative_to(source/'release-output'):
        raise SetupError('Output must be outside the source tree or in release-output.')
    version=VERSION.split()[0]
    if not re.fullmatch(r'\d+\.\d+\.\d+(?:-[A-Za-z0-9.]+)?',version):
        raise SetupError('Unsupported release version format.')
    source_report=audit_tree(source)
    manifest=verify_source(source)
    output.mkdir(parents=True,exist_ok=True)
    name=f'TowerLCD-Studio-v{version}-Online-Setup.zip'
    out=output/name;checksum=output/(name+'.sha256.txt')
    with tempfile.TemporaryDirectory(prefix='towerlcd-public-release-',dir=output) as tmp:
        pending=Path(tmp)/name
        with zipfile.ZipFile(pending,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
            for member in sorted(set(manifest['files'])|{'package-manifest.json'}):
                path=source/member
                if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(source):
                    raise SetupError('Unexpected source member: '+member)
                raw=path.read_bytes()
                if member in manifest['files'] and hashlib.sha256(raw).hexdigest()!=manifest['files'][member]:
                    raise SetupError('Source changed during packaging: '+member)
                info=zipfile.ZipInfo('TowerLCD/'+member,date_time=(1980,1,1,0,0,0))
                info.create_system=3;info.external_attr=(stat.S_IFREG|0o644)<<16
                archive.writestr(info,raw,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
        archive_report=audit_archive(pending)
        if archive_report!=source_report:raise SetupError('Reviewed source and ZIP do not match.')
        sha=digest(pending)
        line=f'{sha}  {name}\n'
        if out.exists() and (not out.is_file() or digest(out)!=sha):
            raise SetupError('Different archive already exists for this version. Use a new output folder.')
        if checksum.exists() and (not checksum.is_file() or checksum.read_text(encoding='ascii')!=line):
            raise SetupError('Different checksum already exists. Use a new output folder.')
        if not out.exists():pending.replace(out)
        pending_sum=Path(tmp)/checksum.name
        pending_sum.write_bytes(line.encode('ascii'))
        if not checksum.exists():pending_sum.replace(checksum)
        if digest(out)!=sha or checksum.read_text(encoding='ascii')!=line:
            raise SetupError('Final release file or checksum does not match.')
    return out,checksum,source_report

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',type=Path,default=SOURCE/'release-output')
    args=parser.parse_args()
    archive,checksum,report=build(output=args.output_dir)
    print(f'Created {archive.name} ({archive.stat().st_size:,} bytes)')
    print(checksum.read_text(encoding='ascii').strip())
    print(f"Verified {report['source_files']} source files and {report['reviewed_artwork_files']} reviewed art files; no executable payload.")
    print('Release candidate only. No publication performed.')
