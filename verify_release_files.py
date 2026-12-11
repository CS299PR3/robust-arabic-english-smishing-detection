"""Verify candidate bytes and optionally the staged Git tree, without network access."""
import argparse, hashlib, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--index',action='store_true',help='Also check tracked path set and staged bytes against the manifest')
a=p.parse_args()
manifest={}
for line in (ROOT/'SHA256SUMS.txt').read_text(encoding='utf8').splitlines():
    digest,path=line.split('  ',1);manifest[path]=digest
fail=[]
for name,want in manifest.items():
    f=ROOT/name
    if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest()!=want: fail.append(name)
if a.index:
    def git(*args):return subprocess.check_output(['git','-C',str(ROOT),*args])
    tracked=set(git('ls-files','-z').decode('utf8').rstrip('\0').split('\0'))
    expected=set(manifest)|{'SHA256SUMS.txt'}
    fail.extend('Unexpected tracked path: '+s for s in sorted(tracked-expected))
    fail.extend('Missing tracked path: '+s for s in sorted(expected-tracked))
    for name in sorted(expected & tracked):
        want=manifest.get(name) or hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
        if hashlib.sha256(git('show',':'+name)).hexdigest()!=want: fail.append('Index bytes: '+name)
print('Manifest entries:',len(manifest))
for f in fail: print('REVIEW:',f)
print('PASS' if not fail else 'REVIEW')
raise SystemExit(bool(fail))
