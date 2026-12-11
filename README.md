# Robust Arabic–English Smishing Detection

A research prototype for robust SMS phishing detection across Arabic, English, Saudi dialect and code-mixed text. Release candidate v0.5.3 integrates deterministic feature selection for expanded and template-grouped evaluations. Publication requires team approval. No private corpus or fitted model is distributed. The synthetic controls are included for local testing; confirm team clearance before publication. See [handover](docs/handover.md) and [contributions](docs/individual_contributions.md).

## Scope and historical results (v0.5.2)

Five modes: E1 raw, E2 standard, E2+ delete all U+200B, E2++ replace U+200B with space, E3 selectively delete between supported same-script letters. All trained classifiers use word TF-IDF (1–2 grams, max 10,000) and balanced LR (C=1, lbfgs, max_iter=1000, seed 42, threshold 0.50). Literal URL and URL-marker references are diagnostic rules only; no links are visited. The CLI is an operational local proof of concept, not a sender/domain authentication service. Homoglyph detection, security-token protection, improved word boundaries and Streamlit are future work.

| Pilot | Dataset / held-out rows | E1 accuracy | E3 accuracy | E3 F1 | Scope |
|---|---:|---:|---:|---:|---|
| Initial | 140 / 42 | 97.62% | 97.62% | 97.67% | 20 source records; URL/class shortcut risk |
| Expanded | 5,040 / 1,512 | 93.32% | 93.19% | 89.77% | 630 source IDs, uncertain labels |
| Provisional template-grouped | 3,984 / 1,200 | 96.00% | 96.08% | 86.22% | 498 sources, 484 candidate groups |

These are different datasets/splits, not controlled cross-pilot comparisons. E3 ties generic deletion in the final pilot; word-boundary accuracy falls to 90.38%. All seven methods miss all seven phishing cases in the separate 14-case synthetic regression set. Labels are inherited; no independent label approval, verified external corpus or campaign independence is claimed.

## Deterministic feature selection (v0.5.3)

Training term frequency is ranked descending, with ascending Unicode order for ties. Selected terms receive stable indices. The same policy and single-thread numerical execution are applied to E1, E2, E2+, E2++ and E3. Splits, classifier settings and threshold are unchanged. No vocabulary is learned from validation/test data.

| Pilot | E1 accuracy | E3 accuracy | E3 recall | E3 F1 | E3 FPR |
|---|---:|---:|---:|---:|---:|
| Expanded | 93.25% | 93.25% | 94.58% | 89.90% | 7.36% |
| Template-grouped | 95.83% | 95.92% | 90.00% | 85.46% | 3.17% |

The independent diagnostic matched 104,412 classification predictions and 74,650 numerical scores within absolute tolerance 1e-8 across Windows and Linux. The integrated Linux rerun matched the diagnostic reference (31/31 checks, including numerical scores). An integrated Windows rerun is still required. The improvement addresses reproducibility, not guaranteed accuracy or external generalization. The baseline and initial CLI are intentionally unchanged. See [deterministic evaluation](docs/deterministic_features.md) and [changelog](CHANGELOG.md).

## Install and reproduce

Reference environment Python 3.13.5; pinned direct dependencies in `requirements.txt`. Windows PowerShell, from project root:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Use the same interpreter for all subsequent commands (activate the venv or replace `python` with its full path). Linux: `python3 -m venv .venv`, then `.venv/bin/python`. Record `python -m pip freeze` for the actual run. No data needed for the three unit suites:

```powershell
python tests/test_context_normalization.py
python tests/test_url_presence_comparator.py
python tests/test_deterministic_features.py
```

Expected: 13 normalization tests (11 ordinary passes, 2 expected failures), 7 URL tests and 6 deterministic feature tests pass. Obtain authorized, byte-identical datasets listed in [manifest](docs/dataset_manifest.csv); place them under `data/private/`. Run from root:

```powershell
python src/baseline.py
python tests/run_controls.py
python tests/test_robustness.py data/private/apg_seven_patterns_140rows_features.csv
python tests/test_standard_normalization.py data/private/apg_seven_patterns_140rows_features.csv
python src/context_evaluation.py
python fix_cli_encoding.py
python verify_windows_url_comparator.py
python src/expanded_evaluation.py --out results/expanded_deterministic
python src/template_grouped_evaluation.py --out results/template_grouped_deterministic
python verify_template_evidence.py --out results/template_grouped_deterministic
python verify_deterministic_release.py
```

The URL verification script works on Linux for reference comparison but creates a Windows verification archive only on Windows. CLI helper uses actual UTF-8 inputs; output is evidence, not independent accuracy. Do not load untrusted Joblib files. For cleaning and reviewed-label application, see [dataset cleaning](docs/dataset_cleaning.md) and [handover](docs/handover.md); use restricted flags to reproduce exact cleaning. Do not run label application until actual approvals exist.

## Evidence and handover

`evidence/` contains aggregate reference results and integration status. Raw predictions, split manifests, original Windows logs, source-level review files and technical report are in the separate restricted evidence archive; distribute only after confirming recipient authorization. See its README. Confirm the actual Git commit, team contribution evidence and permissions before submission. Original expanded and template-grouped Windows runs were completed with E1 discrepancies; the independent deterministic diagnostic passed. This integrated release candidate has been tested on Linux only and has not yet been pushed. See [release instructions](docs/release_v0.5.3.md).
