from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from threadpoolctl import threadpool_limits

sys.path.insert(0, str(Path(__file__).resolve().parent))
import re  # noqa: E402
from context_evaluation import CONDITIONS  # noqa: E402
from deterministic_features import POLICY, fit_model  # noqa: E402
from lexicon_repair import build_lexicon, lexicon_repair  # noqa: E402
from normalization import MODES, RULES_VERSION, normalize_sms  # noqa: E402
from template_grouped_evaluation import THRESHOLD, split_data  # noqa: E402
from url_presence_comparator import metrics  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/private/Arabic_SMS_8_Patterns_provisional_pilot.csv'
CONTROLS = ROOT / 'tests/multilingual_controls.csv'
SEEDS = (42, 43, 44, 45, 46)
COMPARATORS = ('E1', 'E2', 'E2+', 'E2++', 'E3-L')
BOOTSTRAP = 2000
TOKENS = TfidfVectorizer(lowercase=True).build_analyzer()  # the baseline's own word tokenizer
_LETTER_RUN = re.compile(r'[A-Za-z]+|[\u0621-\u063a\u0641-\u064a]+')


def split_every_word(text: str) -> str:
    return _LETTER_RUN.sub(lambda m: m[0] if len(m[0]) < 4 else
                           m[0][:len(m[0]) // 2] + '\u200b' + m[0][len(m[0]) // 2:], text)


TEST_CONDITIONS = {**CONDITIONS, 'Every word split': split_every_word}
METHODS = {**{m: (lambda fit_text, m=m: (lambda s: normalize_sms(s, m))) for m in MODES},
           'E3-L': lambda fit_text: (lambda s, lex=build_lexicon(fit_text): lexicon_repair(s, lex))}


def score(model, text: pd.Series, normalize) -> tuple[pd.Series, np.ndarray]:
    normalized = text.map(normalize)
    probability = model.predict_proba(normalized)[:, list(model.classes_).index(1)]
    return normalized, probability


def run_seed(data: pd.DataFrame, controls: pd.DataFrame, seed: int) -> tuple[list, list]:
    train, _, test = split_data(data, seed=seed)
    fit = train[train.pattern != 'OBFUSCATION']
    clean = test[test.pattern != 'OBFUSCATION']
    stored = test[test.pattern == 'OBFUSCATION']
    cases = {'Stored obfuscation': (stored, None)} if len(stored) else {}  # 7-pattern data has none
    cases.update({name: (clean, transform) for name, transform in TEST_CONDITIONS.items()})
    rows, control_rows = [], []
    for mode, make_normalizer in METHODS.items():
        normalize = make_normalizer(fit.text)
        model, _ = fit_model(fit.text.map(normalize), fit.label, seed=seed)
        for condition, (part, transform) in cases.items():
            text = part.text if transform is None else part.text.map(transform)
            normalized, probability = score(model, text, normalize)
            reference = part.text.map(normalize)
            controlled = transform is not None
            changed = text.ne(part.text) if controlled else pd.Series(False, index=part.index)
            same_tokens = [TOKENS(a) == TOKENS(b) for a, b in zip(normalized, reference)]
            rows.append(pd.DataFrame(dict(
                seed=seed, method=mode, condition=condition, row_id=part.index,
                source_id=part.source_id, template_group_id=part.template_group_id, pattern=part.pattern,
                label=part.label, score=probability, prediction=(probability >= THRESHOLD).astype(int),
                controlled=controlled, changed=changed, exact_recovery=normalized.eq(reference),
                token_recovery=same_tokens)))
        _, probability = score(model, controls.text, normalize)
        control_rows.append(pd.DataFrame(dict(seed=seed, method=mode, test_id=controls.test_id,
                                              pattern=controls.pattern, label=controls.label, score=probability,
                                              prediction=(probability >= THRESHOLD).astype(int))))
    return rows, control_rows


def summarize(pred: pd.DataFrame) -> pd.DataFrame:
    out = []
    for (seed, method, condition), g in pred.groupby(['seed', 'method', 'condition'], sort=False):
        row = dict(seed=seed, method=method, condition=condition, **metrics(g.label, g.prediction))
        changed = g.changed.astype(bool)
        row['changed'] = int(changed.sum())
        row['exact_recovery_rate'] = float(g.exact_recovery[changed].mean()) if changed.any() else None
        row['token_recovery_rate'] = float(g.token_recovery[changed].mean()) if changed.any() else None
        out.append(row)
    return pd.DataFrame(out)


def _counts(g: pd.DataFrame) -> pd.DataFrame:
    return g.assign(correct=g.label.eq(g.prediction), fp=(g.label == 0) & (g.prediction == 1),
                    neg=g.label == 0, tp=(g.label == 1) & (g.prediction == 1), pos=g.label == 1
                    ).groupby('template_group_id')[['correct', 'fp', 'neg', 'tp', 'pos']].sum().astype(float)


def differences(pred: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    out = []
    for condition in pred.condition.unique():
        for other in COMPARATORS:
            points, reps = [], []
            for seed in pred.seed.unique():
                part = pred[(pred.seed == seed) & (pred.condition == condition)]
                a, b = _counts(part[part.method == 'E3']), _counts(part[part.method == other])
                a, b = a.align(b, fill_value=0.0)
                weights = rng.multinomial(len(a), np.full(len(a), 1 / len(a)), size=BOOTSTRAP)
                full = np.ones((1, len(a)))
                values = []
                for w in (full, weights):
                    sa, sb = w @ a.to_numpy(), w @ b.to_numpy()   # columns: correct, fp, neg, tp, pos
                    n = sa[:, 2] + sa[:, 4]
                    values.append(np.column_stack([
                        (sa[:, 0] - sb[:, 0]) / n,
                        (sa[:, 1] - sb[:, 1]) / sa[:, 2],
                        (sa[:, 3] - sb[:, 3]) / sa[:, 4]]))
                points.append(values[0][0])
                reps.append(values[1])
            point, rep = np.mean(points, axis=0), np.nanmean(reps, axis=0)
            low, high = np.nanpercentile(rep, [2.5, 97.5], axis=0)
            for i, name in enumerate(('accuracy', 'fpr', 'recall')):
                out.append(dict(condition=condition, comparison=f'E3 - {other}', metric=name,
                                difference_pp=100 * point[i], ci_low_pp=100 * low[i], ci_high_pp=100 * high[i]))
    return pd.DataFrame(out)


def main(data_path: Path, controls_path: Path, out: Path, seeds=SEEDS) -> None:
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f'{out} is not empty; choose a new --out to keep earlier evidence.')
    out.mkdir(parents=True, exist_ok=True)
    data, controls = pd.read_csv(data_path), pd.read_csv(controls_path)
    rows, control_rows = [], []
    with threadpool_limits(limits=1):
        for seed in seeds:
            r, c = run_seed(data, controls, seed)
            rows += r
            control_rows += c
            print('seed', seed, 'done')
    pred, ctrl = pd.concat(rows, ignore_index=True), pd.concat(control_rows, ignore_index=True)
    per_seed = summarize(pred)
    numeric = ['accuracy', 'precision', 'recall', 'f1', 'fpr', 'exact_recovery_rate', 'token_recovery_rate']
    summary = per_seed.groupby(['method', 'condition'], sort=False)[numeric].agg(['mean', 'std', 'min', 'max'])
    summary.columns = [f'{m}_{s}' for m, s in summary.columns]
    controls_summary = pd.DataFrame([dict(seed=s, method=m, **metrics(g.label, g.prediction))
                                     for (s, m), g in ctrl.groupby(['seed', 'method'], sort=False)])
    diff = differences(pred, np.random.default_rng(0))
    pred.to_csv(out / 'predictions.csv', index=False)
    ctrl.to_csv(out / 'controls_predictions.csv', index=False)
    per_seed.to_csv(out / 'per_seed.csv', index=False)
    summary.reset_index().to_csv(out / 'summary.csv', index=False)
    controls_summary.to_csv(out / 'controls_summary.csv', index=False)
    diff.to_csv(out / 'differences.csv', index=False)
    info = dict(dataset=data_path.name, dataset_sha256=hashlib.sha256(data_path.read_bytes()).hexdigest(),
                controls_sha256=hashlib.sha256(controls_path.read_bytes()).hexdigest(), seeds=list(seeds),
                threshold=THRESHOLD, rules_version=RULES_VERSION, feature_policy=POLICY,
                bootstrap=dict(resamples=BOOTSTRAP, unit='template_group_id', rng_seed=0,
                               aggregation='difference averaged over seeds; 2.5/97.5 percentiles'),
                environment=dict(os=platform.platform(), python=platform.python_version(),
                                 sklearn=sklearn.__version__, pandas=pd.__version__, numpy=np.__version__),
                notes='Provisional inherited labels. Template grouping is a heuristic, not verified campaign '
                      'independence. Validation rows are not used. Scores are uncalibrated.')
    (out / 'run_info.json').write_text(json.dumps(info, indent=2), encoding='utf-8')
    view = summary[['accuracy_mean', 'accuracy_std', 'fpr_mean', 'recall_mean', 'token_recovery_rate_mean']]
    print(view.round(4).to_string())
    print('Saved', len(pred), 'prediction rows to', out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--data', type=Path, default=DATA)
    parser.add_argument('--controls', type=Path, default=CONTROLS)
    parser.add_argument('--out', type=Path, default=ROOT / 'results/a5_pilot')
    parser.add_argument('--seeds', type=int, nargs='+', default=list(SEEDS))
    args = parser.parse_args()
    main(args.data, args.controls, args.out, tuple(args.seeds))
