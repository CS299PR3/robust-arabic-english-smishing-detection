# Deterministic feature selection

## Design

`src/deterministic_features.py` uses the same word analyzer (unigrams/bigrams, lowercase) as the original TF-IDF vectorizer. It counts occurrences using only mode-normalized training rows, ranks terms by decreasing frequency and ascending Unicode code-point order, caps at 10,000, assigns sorted indices, then fits the fixed-vocabulary TF-IDF and balanced logistic regression. E1 through E3 use the same feature selection rule. Threshold 0.5 and seed 42 are unchanged. The deterministic path uses one numerical-library thread; an isolated experiment is needed to separate the effect of thread count from feature selection. Legacy vocabulary hashes differed on Windows and Linux, and the deterministic hashes matched. The normalization rules themselves are unchanged.

## Reproduce

Use the authorized exact data in the manifest, pinned dependencies and a new output folder. Run from the root:

```powershell
python tests/test_deterministic_features.py
python src/expanded_evaluation.py --out results/expanded_deterministic
python src/template_grouped_evaluation.py --out results/template_grouped_deterministic
python verify_template_evidence.py --out results/template_grouped_deterministic
python verify_deterministic_release.py
```

The final command compares reference signatures, metadata, vocabularies and class decisions and checks score validity. For strict numerical comparison, obtain the authorized original `e1_stable_linux_scores.npz`, place it in `data/private/`, and run:

```powershell
python verify_deterministic_release.py --score-reference data/private/e1_stable_linux_scores.npz --report results/deterministic_verification.json
```

Expected 31/31 checks with score reference, 27/27 without it. Only the full reference run verifies numerical equivalence. A nonempty output directory is rejected; choose a new directory for each run, including Windows repetitions. Scores are uncalibrated. No SMS text or vocabulary terms are exported by the new evaluators; raw predictions and source/group identifiers must remain restricted. Reference signatures normalize CSV row/column order and round numeric fields to 12 significant digits; score comparisons sort by row identifiers and use absolute tolerance 1e-8.

## Original experiments

Use the frozen v0.5.2 tag for the original diagnostic verifiers (they intentionally check source hashes). The new integrated scripts also support `--feature-selection legacy`; separate outputs prevent mixing the old and new results. The historical baseline and initial CLI remain unchanged. Previous aggregate evidence is retained under its original paths. New aggregate results and diagnostic summaries are under `evidence/deterministic_features/`.

## Interpretation

The independent pre-integration diagnostic passed 22 checks on Windows, with 104,412 matching classifications and 74,650 scores within tolerance. The integrated release has been rerun on Linux; the integrated Windows test is pending. Feature selection resolves the observed classification divergence under tested conditions; not a claim of universal cross-platform equivalence. E3 ties generic deletion, same-script boundaries remain ambiguous, and all seven synthetic phishing controls remain missed. Dataset labels, rights, external test independence and team contribution evidence still require validation.
