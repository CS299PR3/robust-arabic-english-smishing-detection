> Historical stage documentation. For current combined setup, evidence paths, status and handover, see [handover.md](handover.md) and the root README. Prior references to pending work describe that stage, not current completion.

# URL-Presence Comparator — additional diagnostic

Merge this patch into the existing project root. It does not replace the original baseline, E3, existing regression tests, or model configuration. It requires the existing `src/context_evaluation.py` and `src/normalization.py`, project dependencies and authorized APG CSV. It reuses the exact original source split and five perturbation functions. The split was checked against the saved original manifest and matched. No classifier is fitted. No network or link visits occur.

PowerShell (from project root):

```powershell
python tests/test_url_presence_comparator.py
python src/url_presence_comparator.py
```

Use `.\.venv\Scripts\python.exe` instead of `python` if using the project virtual environment. Outputs are saved in `results/url_comparator/`; the optional existing `tests/multilingual_controls.csv` is also evaluated if present. The seven unit tests all passed in the recorded Linux run.

Rule: predict 1 if raw SMS contains a literal case-insensitive `http://`, `https://` or `www.` followed by a non-whitespace character; otherwise predict 0. It is intentionally limited: bare domains, obfuscated schemes and URL validity/trust are outside scope. This is a diagnostic comparator, not a deployable detector. It does not use the dataset's URL field or labels as input.

## Observations

All 63 legitimate dataset rows lacked a matching URL marker; all 77 phishing rows contained one. On the original 42-row test set (21 per class), the comparator achieved 100% accuracy, precision, recall and F1, with 0% FPR, in all five conditions. The same 42 rows were reused, so the 210 predictions are not independent. E1/E3 clean accuracy was 97.62% in the existing initial pilot. On the separate 14 synthetic multilingual controls, the comparator predicted all 0 (accuracy 50%, phishing recall 0%, TN=7, FP=0, FN=7, TP=0). This is evidence of dataset shortcut risk, not proof the learned model uses only URLs. It is not a generalization claim or an independent real-world assessment. The existing perturbations do not sufficiently challenge URL detection.

## Handover and privacy

`evidence/url_comparator/` contains the aggregate results, metadata and logs from the local Linux run. Per-row predictions and source IDs are deliberately excluded from this patch, but are generated locally when run. Keep private datasets and source-level artifacts restricted until sharing is authorized. The Windows execution of this new comparator still needs to be documented. Preserve all existing regression tests.

Future evaluation: include legitimate messages with URLs and smishing messages without URLs from independently sourced, reviewed data; compare all methods under identical inputs and labels. Use a URL-balanced diagnostic set as well as a representative real-world set if feasible. Freeze the independent set before selecting rules or thresholds.
