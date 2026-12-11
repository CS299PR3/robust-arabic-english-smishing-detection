"""Train, save, verify and use the five normalization models (E1, E2, E2+, E2++, E3).

Every model uses the same template-group training split, deterministic TF-IDF
vocabulary and balanced logistic regression; only the normalization differs.
Models are saved with a SHA-256 manifest and are never loaded if a hash differs
(joblib files can execute code when loaded).

    python src/model_store.py train                      # merged provisional data (v0.6.1 default)
    python src/model_store.py train --data data/private/Arabic_SMS_8_Patterns_provisional_pilot.csv
    python src/model_store.py predict "SMS text here"
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

import joblib
import pandas as pd
import sklearn
from threadpoolctl import threadpool_limits

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deterministic_features import POLICY, fit_model  # noqa: E402
from normalization import MODES, RULES_VERSION, normalize_sms  # noqa: E402
from sms_checks import validate_sms  # noqa: E402
from template_grouped_evaluation import SEED, THRESHOLD, split_data  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/private/Merged_SMS_7_Patterns_provisional_pilot.csv'   # default since v0.6.1
EARLIER_DATA = ROOT / 'data/private/Arabic_SMS_8_Patterns_provisional_pilot.csv'  # v0.6.0 reference
MODEL_DIR = ROOT / 'models/a5'
FILE_NAME = {'E1': 'E1', 'E2': 'E2', 'E2+': 'E2_delete', 'E2++': 'E2_space', 'E3': 'E3'}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def train(data: Path = DATA, out: Path = MODEL_DIR, seed: int = SEED) -> dict:
    """Fit one model per mode on the clean training rows and write a hash manifest."""
    frame = pd.read_csv(data)
    train_rows, _, _ = split_data(frame, seed=seed)
    fit_rows = train_rows[train_rows.pattern != 'OBFUSCATION']
    out.mkdir(parents=True, exist_ok=True)
    manifest = dict(dataset=data.name, dataset_sha256=sha256(data), seed=seed, threshold=THRESHOLD,
                    rules_version=RULES_VERSION, feature_policy=POLICY, training_rows=len(fit_rows),
                    sklearn=sklearn.__version__, python=platform.python_version(), models={})
    with threadpool_limits(limits=1):
        for mode in MODES:
            model, _ = fit_model(fit_rows.text.map(lambda s: normalize_sms(s, mode)), fit_rows.label, seed=seed)
            path = out / f'model_{FILE_NAME[mode]}.joblib'
            joblib.dump(model, path)
            manifest['models'][mode] = dict(file=path.name, sha256=sha256(path))
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return manifest


def signature(folder: Path = MODEL_DIR) -> tuple:
    """Changes whenever the manifest or a model file changes; used to refresh cached models."""
    files = [folder / 'manifest.json', *sorted(folder.glob('model_*.joblib'))]
    if not files[0].is_file():
        raise FileNotFoundError(f'No manifest in {folder}')
    return tuple((f.name, f.stat().st_mtime_ns, f.stat().st_size) for f in files)


def load_models(folder: Path = MODEL_DIR) -> tuple[dict, dict]:
    """Load models only if the manifest matches this code and every SHA-256 matches.

    Compatibility checks (rules version, threshold, scikit-learn version, binary
    classes) adapted from Abdulaziz's app adapter; the hash check runs before any
    joblib file is opened.
    """
    manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('rules_version') != RULES_VERSION or manifest.get('threshold') != THRESHOLD:
        raise RuntimeError('Models were trained with other normalization rules or threshold; retrain them.')
    if manifest.get('sklearn') != sklearn.__version__:
        raise RuntimeError(f"Models need scikit-learn {manifest.get('sklearn')}, found {sklearn.__version__}; "
                           'install requirements.txt or retrain.')
    models = {}
    for mode, entry in manifest['models'].items():
        path = folder / entry['file']
        if sha256(path) != entry['sha256']:
            raise RuntimeError(f'Hash mismatch for {path.name}; refusing to load it.')
        models[mode] = joblib.load(path)  # trusted: hash checked against our own manifest
        if set(models[mode].classes_) != {0, 1}:
            raise RuntimeError(f'{path.name} is not a binary 0/1 model.')
    return models, manifest


def classify(text: str, models: dict, threshold: float = THRESHOLD) -> list[dict]:
    """Normalize and score one SMS with every model. Scores are uncalibrated."""
    text = validate_sms(text)
    results = []
    for mode, model in models.items():
        normalized = normalize_sms(text, mode)
        score = float(model.predict_proba([normalized])[0, list(model.classes_).index(1)])
        results.append(dict(mode=mode, normalized=normalized, score=score,
                            label=int(score >= threshold)))
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    t = sub.add_parser('train')
    t.add_argument('--data', type=Path, default=DATA)
    t.add_argument('--out', type=Path, default=MODEL_DIR)
    p = sub.add_parser('predict')
    p.add_argument('text')
    p.add_argument('--models', type=Path, default=MODEL_DIR)
    args = parser.parse_args()
    if args.command == 'train':
        manifest = train(args.data, args.out)
        print(json.dumps({k: v for k, v in manifest.items() if k != 'models'}, indent=2))
        print('Saved', len(manifest['models']), 'models to', args.out)
    else:
        models, _ = load_models(args.models)
        for r in classify(args.text, models):
            print(f"{r['mode']:5} label={r['label']} score={r['score']:.4f}")
        print('Scores are uncalibrated. Text classification cannot authenticate senders or links.')


if __name__ == '__main__':
    main()
