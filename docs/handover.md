# Project restart and handover

## Restore exact inputs locally

Check `docs/dataset_manifest.csv` for all three dataset hashes and the synthetic control hash. Use the original 140-row CSV, user-supplied `Arabic_SMS_8_Patterns(1).csv` (rename to `Arabic_SMS_8_Patterns.csv` without resaving), and the provisional CSV from the earlier cleaning package. No corpus is included in the final archives. To reproduce the cleaning instead, copy `previous_similarity_flags.csv` from the restricted companion's `private_support/` to `data/private/`, then execute:

```powershell
python clean_dataset.py --data data/private/Arabic_SMS_8_Patterns.csv --flags data/private/previous_similarity_flags.csv --out data/private/cleaning
```

Check the provisional file SHA-256 against the manifest, then copy it into `data/private/` under the exact listed name. Keep all review inputs and outputs private. `apply_review.py` is for actual approved human adjudication only; never fabricate labels.

## Expected outputs

| Run | Output | Expected |
|---|---|---|
| baseline | results/metrics.json | 70/28/42; test accuracy 97.62% |
| initial | results/context_normalization | 25 summaries; 1,050 prediction rows |
| CLI | evidence/windows_demo_utf8 | 6 expected behaviors, including known failure and empty-input rejection |
| URL reference | evidence/windows_url_comparator | 5 summaries, 210 prediction rows; 14 control predictions; 7 tests |
| expanded | results/expanded_local | 49 summaries, 58,212 prediction rows, 56 pattern results |
| provisional | results/template_grouped_local | 49 summaries, 46,200 predictions, 56 patterns, 28 changed-only summaries, 98 control predictions |

All repeated prediction rows represent repeated evaluations, not independent SMS. Reference 50/20/30 splits: expanded 2520/1008/1512; provisional 2008/776/1200; fit only non-OBFUSCATION rows (2205 and 1757 respectively). Initial split is fixed to 10/4/6 sources. Validation not used for tuning. Candidate grouping is a heuristic, not verified campaign independence.

## Windows and Git release

The frozen v0.5.2 tag preserves historical code and results. New expanded and template-grouped runs default to deterministic feature selection; use `--feature-selection legacy` with a separate output folder to reproduce the old method. See [deterministic evaluation](deterministic_features.md).

Use separate output directories for Windows expanded and template runs. Recompute metrics and compare summaries, split assignments, predictions and numerical scores with the restricted reference. Record actual versions, exit codes, input hash and commit; do not assert exact cross-platform match without testing. If execution is slow, set `OPENBLAS_NUM_THREADS`, `OMP_NUM_THREADS`, and `MKL_NUM_THREADS` to `1` before starting Python (resource limit only).

For GitHub: use an existing clone; create a branch `research-release` (proposed); copy sanitized files only, review `git status --short` and `git diff --cached --stat`; commit and push only after team permission. Verify that `data/private`, `results`, trained models and restricted archives are not staged. Use `git rev-parse HEAD` to record actual commit; new proposed tag `v0.5.3` only after approval. The new release has not been uploaded. Do not commit restricted companion, review files, or local logs.

## Restart gate

Confirm contributions and owners, dataset rights and labels, permissions for evidence, exact corpus hash and dependency versions; rerun previous tests and pilots; verify expected failures; address regression misses and boundary corruption; freeze independent test groups and evaluate without test tuning. Complete full timed team rehearsal, verify citations, and submit the report and authorized evidence. See the Semester 2 plan.
