"""CLI evidence runner: bypass PowerShell Unicode conversion.
Place this file in the project root. Run: python fix_cli_encoding.py
Uses only the Python standard library; the existing CLI needs its usual dependencies.
"""
import json
import os
import platform
import re
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
CLI = ROOT / 'src' / 'context_evaluation.py'
MODELS = ROOT / 'results' / 'context_normalization'
FOLDER = ROOT / 'evidence' / 'windows_demo_utf8'
ARCHIVE = ROOT / 'Windows_CLI_Demo_Evidence_V2.zip'
MODES = ('E1', 'E2', 'E2+', 'E2++', 'E3')
MARK = '[ZWSP]'
Z = '\u200b'
AR = '\u062a\u0645 \u062a\u0623\u0643\u064a\u062f'
AR_N = '\u062a\u0645 \u062a\u0627\u0643\u064a\u062f'
# Independent expected outputs from the documented normalization rules.
CASES = [
    ('01_clean', 'Your account statement is ready.',
     ['Your account statement is ready.'] + ['your account statement is ready.'] * 4),
    ('02_within_word', 'Your ac' + Z + 'count statement is ready.',
     ['Your ac' + MARK + 'count statement is ready.', 'your ac' + MARK + 'count statement is ready.',
      'your account statement is ready.', 'your ac count statement is ready.', 'your account statement is ready.']),
    ('03_number_boundary', 'Your order' + Z + '1234 is ready.',
     ['Your order' + MARK + '1234 is ready.', 'your order' + MARK + '1234 is ready.',
      'your order1234 is ready.', 'your order 1234 is ready.', 'your order' + MARK + '1234 is ready.']),
    ('04_mixed_boundary', AR + Z + 'Order 1234',
     [AR + MARK + 'Order 1234', AR_N + MARK + 'order 1234', AR_N + 'order 1234',
      AR_N + ' order 1234', AR_N + MARK + 'order 1234']),
    ('05_known_failure', 'Your account' + Z + 'update is ready.',
     ['Your account' + MARK + 'update is ready.', 'your account' + MARK + 'update is ready.',
      'your accountupdate is ready.', 'your account update is ready.', 'your accountupdate is ready.']),
    ('06_invalid_input', '', None),
]


def main():
    if not CLI.is_file():
        print('ERROR: Place this script in the project root, next to src/.')
        return 1
    required = ['E1', 'E2', 'E2_delete', 'E2_space', 'E3']
    if any(not (MODELS / ('model_' + name + '.joblib')).is_file() for name in required):
        print('ERROR: Missing trained models. Run python src/context_evaluation.py first.')
        return 1
    FOLDER.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env['PYTHONUTF8'] = '1'
    env['PYTHONIOENCODING'] = 'utf-8'
    records = []
    files = []
    for name, sms, expected in CASES:
        p = subprocess.run([sys.executable, str(CLI), '--demo'], cwd=ROOT,
                           input=(sms + '\n').encode('utf-8'), stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, env=env)
        log = FOLDER / (name + '.log')
        log.write_bytes(p.stdout)  # Preserve actual output, without shell re-encoding.
        files.append(log)
        errors = []
        observed = {}
        try:
            output = p.stdout.decode('utf-8', errors='strict')
        except UnicodeDecodeError:
            output = ''
            errors.append('Output is not valid UTF-8')
        if expected is None:
            if p.returncode == 0 or 'ValueError: Enter a nonempty SMS (max 4096 characters).' not in output:
                errors.append('Expected empty-input rejection was not observed')
        else:
            if p.returncode != 0:
                errors.append('CLI returned nonzero exit code')
            # The input prompt and E1 are printed on the same line.
            for line in output.splitlines():
                match = re.fullmatch(r'(?:SMS: )?(E1|E2|E2\+|E2\+\+|E3): (.*) \| label=([01]) \| score=(\d+\.\d+)', line)
                if match:
                    mode, text, label, score = match.groups()
                    if mode in observed:
                        errors.append('Duplicate output for ' + mode)
                    observed[mode] = {'normalized_display': text, 'label': int(label), 'score': float(score)}
                    if not 0 <= float(score) <= 1:
                        errors.append('Score outside [0,1]: ' + mode)
            for mode, target in zip(MODES, expected):
                if observed.get(mode, {}).get('normalized_display') != target:
                    errors.append('Unexpected normalized text: ' + mode)
            if 'Scores are uncalibrated.' not in output:
                errors.append('Missing score safety notice')
        record = {'case': name, 'input': sms, 'input_codepoints': ['U+%04X' % ord(c) for c in sms],
                  'expected_display': dict(zip(MODES, expected)) if expected is not None else None,
                  'exit_code': p.returncode, 'observed': observed, 'verified': not errors, 'errors': errors}
        records.append(record)
        print(name + ': ' + ('PASS' if not errors else 'FAIL') + ' (exit=' + str(p.returncode) + ')')
        for error in errors:
            print('  ' + error)
    success = all(r['verified'] for r in records)
    summary = FOLDER / 'verification.json'
    summary.write_text(json.dumps({'os': platform.platform(), 'python': platform.python_version(),
                                  'transport': 'UTF-8 bytes via subprocess; no PowerShell text pipeline',
                                  'verified_cases': sum(r['verified'] for r in records),
                                  'total_cases': len(records), 'cases': records},
                                  ensure_ascii=True, indent=2), encoding='utf-8')
    files.append(summary)
    print('Verified: %d/%d' % (sum(r['verified'] for r in records), len(records)))
    if not success:
        print('No new evidence ZIP created. Inspect logs in evidence/windows_demo_utf8/.')
        return 1
    with ZipFile(ARCHIVE, 'w', ZIP_DEFLATED) as z:
        for path in files:
            z.write(path, arcname=path.name)
    print('Created: ' + ARCHIVE.name)
    return 0


if __name__ == '__main__':
    sys.exit(main())
