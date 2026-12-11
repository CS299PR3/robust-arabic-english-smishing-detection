> Historical stage documentation. For current combined setup, evidence paths, status and handover, see [handover.md](handover.md) and the root README. Prior references to pending work describe that stage, not current completion.

# Context-Aware Normalization pilot

This snapshot integrates the normalization code while preserving the original baseline.py. The snapshot does not redistribute the original APG dataset or trained model files. Use the authorized original local CSV. The included results are from a fresh Linux run (Python 3.13.5); reproduce locally before submission.

## Windows PowerShell, from the project root

```powershell
python -m pip install -r requirements.txt
python tests/test_context_normalization.py
python src/context_evaluation.py
python src/context_evaluation.py --demo
```

If using a virtual environment replace `python` with `.\.venv\Scripts\python.exe`. Input a nonempty SMS at the demo prompt. The demo loads only models trained locally by the preceding evaluation. The model files contain fitted vocabularies: do not publish them without permission.

Expected input: `data/private/apg_seven_patterns_140rows_features.csv`. The CLI supports `--data` and `--out`. Outputs under `results/context_normalization/`: `normalization_comparison.csv`, `predictions.csv`, `source_split.csv`, `run_info.json` and locally generated model files. Raw predictions omit SMS content. To save a new execution log, use `python src/context_evaluation.py 2>&1 | Tee-Object results/context_normalization/evaluation.log` after creating the directory. For the demo, use the same output path as training.

## Method
E1 raw text (vectorizer still lowercases); E2 standard NFKC/Arabic normalization; E2+ delete all U+200B; E2++ replace U+200B with an ordinary space; E3 applies E2 then removes U+200B runs only between supported letters of the same script. It retains numeric and Arabic-English boundaries. Each model is trained separately with identical word TF-IDF (1,2), 10,000 maximum features, balanced logistic regression, C=1, lbfgs, max_iter=1000, seed 42 and threshold 0.5. The original group split is recreated (70/28/42 rows from 10/4/6 sources), without training on test perturbations. Validation is held out and not used for tuning. No links are accessed.

## Results and limitations
Within-word ZWSP: E2 accuracy 88.10%, E3 97.62%; E2+ matches E3. Number-boundary perturbation (28/42 changed): E2+ accuracy 69.05%, E3 97.62%; false positives 13 versus 1. E2 and E2++ also match E3 on number-boundary accuracy. All methods have 100% phishing recall in this pilot. E3 is a local same-script heuristic, not a true word boundary detector. It incorrectly joins two words separated by a ZWSP; two unit checks are explicitly marked expected failures. A perfect word-boundary classification score does not establish correct text reconstruction. Exact recovery is defined relative to the normalized clean version for each mode. No homoglyph mapping, full security-token protection or independent dialect handling is claimed. The test set is retrospective and contains only six underlying source messages; no real-world robustness or novelty claim is justified. The 13 unit checks include 11 ordinary passes and two expected failures. The demo scores are uncalibrated; they cannot establish trust.
