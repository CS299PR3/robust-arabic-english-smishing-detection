"""Reproduce original pilot URL-only experiment and verify against Linux reference.
Place in the project root. Run: python verify_windows_url_comparator.py
Does not open URLs, change datasets, or train any model.
"""
import csv
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

REFERENCE = {'source_split.csv': {'rows': 20, 'sha256': '1d026b131805a96047b91f24f854e3a256146c996c4d0fb6cb1906607e2cfa6e'}, 'url_comparator_predictions.csv': {'rows': 210, 'sha256': '65367ad3057cd9c9c1b021d18eb5fc0fecda54a374777887f08a27223c813961'}, 'url_comparator_summary.csv': {'rows': 5, 'sha256': '9202587814a4379e15f2804ad463b2a5b0a0228316231c23b556921edb6e1909'}, 'url_controls_predictions.csv': {'rows': 14, 'sha256': 'ef3e03125320cb4ea8e0c849d0f09422ddb9fe92518042285b6b04e76e1a362f'}, 'url_controls_summary.csv': {'rows': 1, 'sha256': '72cc39afd724e0fa81bdd1ed27f7afcda54da77ba1c53314083033d35df8600d'}, 'url_label_distribution.csv': {'rows': 16, 'sha256': '5d775a99778973abd7562cd1c4e18c09bbf93d4a328f26f583799f08a731fcda'}}
EXPECTED_INFO = {'dataset_sha256': '316ba18f17e22009eb88520cc22f173260b5711ea0ec90d2f8d780a0c5850a70', 'controls_sha256': '7d689481fae65cda1ee1a5717ff2fc6ee8c16c3bd14596a2a9b493071b8fde65', 'seed': 42, 'rule': 'https?://\\S+|www\\.\\S+', 'regex_flags': 'IGNORECASE', 'trained': False, 'threshold': None, 'source_overlap': 0, 'split_rows': {'train': 70, 'validation': 28, 'test': 42}}

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data/private/apg_seven_patterns_140rows_features.csv'
CONTROLS = ROOT / 'tests/multilingual_controls.csv'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def csv_signature(path):
    # Ignore CSV line endings, column order and row order, not values.
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        cols = sorted(reader.fieldnames)
        rows = sorted(tuple(r[c] for c in cols) for r in reader)
    return {'rows': len(rows), 'sha256': hashlib.sha256(json.dumps(
        [cols, rows], ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()}


def main():
    os_name = platform.system()
    print('Platform:', platform.platform())
    required = [DATA, CONTROLS, ROOT/'src/url_presence_comparator.py',
                ROOT/'src/context_evaluation.py', ROOT/'src/normalization.py',
                ROOT/'tests/test_url_presence_comparator.py']
    for path in required:
        if not path.is_file():
            raise SystemExit('Missing required file: ' + str(path))
    for path, key in [(DATA, 'dataset_sha256'), (CONTROLS, 'controls_sha256')]:
        if sha(path) != EXPECTED_INFO[key]:
            raise SystemExit('Reference hash mismatch: ' + str(path) +
                             '\nUse the unmodified original dataset file; do not substitute the expanded dataset.')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out = ROOT/'evidence/windows_url_comparator'/stamp
    out.mkdir(parents=True, exist_ok=False)
    env = os.environ.copy()
    env.update(PYTHONUTF8='1', PYTHONIOENCODING='utf-8')
    checks = {}
    def run(name, args):
        proc = subprocess.run([sys.executable, *map(str,args)], cwd=ROOT,
                              env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        (out/name).write_bytes(proc.stdout)
        print(name, 'exit code:', proc.returncode)
        return proc.returncode == 0, proc.stdout.decode('utf-8', errors='replace')
    ok, log = run('unit_tests.log', ['tests/test_url_presence_comparator.py'])
    checks['seven_unit_tests_pass'] = ok and bool(re.search(r'Ran 7 tests?\b',log)) and bool(re.search(r'^OK\s*$',log,re.M))
    ok, _ = run('evaluation.log',['src/url_presence_comparator.py','--data',DATA,'--controls',CONTROLS,'--out',out])
    checks['evaluation_exit_code_zero'] = ok
    for name, expected in REFERENCE.items():
        actual = csv_signature(out/name) if (out/name).is_file() else None
        checks[name] = actual == expected
        print(name, 'MATCH' if checks[name] else 'MISMATCH', 'rows:', actual['rows'] if actual else 'missing')
    info = json.loads((out/'run_info.json').read_text(encoding='utf-8')) if (out/'run_info.json').is_file() else {}
    for key, expected in EXPECTED_INFO.items():
        checks[key] = key in info and info[key] == expected
    # Compare manifests as well as raw predictions and metrics; record real environment.
    all_match = all(checks.values())
    result = {'platform': platform.platform(), 'os': os_name,
              'python': sys.version, 'all_reference_checks_pass': all_match,
              'windows_verified': os_name == 'Windows' and all_match,
              'checks': checks, 'reference_csv_signatures': REFERENCE,
              'code_sha256': {str(p.relative_to(ROOT)).replace(os.sep,'/'):sha(p) for p in required[2:]},
              'limitations': 'Original 140-row pilot only. CSV agreement is not evidence of ground-truth validity or independent generalization.'}
    (out/'verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    (out/'dataset_hash.txt').write_text(sha(DATA)+'\n',encoding='utf-8')
    (out/'environment.txt').write_text(json.dumps(info.get('environment',{}),indent=2),encoding='utf-8')
    print('Reference comparison:', 'PASS' if all_match else 'FAIL')
    if not result['windows_verified']:
        print('No Windows verification ZIP created. See:', out)
        return 0 if all_match else 1
    archive = ROOT/('Windows_URL_Comparator_Evidence_'+stamp+'.zip')
    with ZipFile(archive,'w',compression=ZIP_DEFLATED) as z:
        for p in sorted(out.iterdir()):
            if p.is_file(): z.write(p,p.name)
    print('Windows verification: PASS')
    print('Evidence ZIP:', archive)
    return 0

if __name__ == '__main__':
    sys.exit(main())
