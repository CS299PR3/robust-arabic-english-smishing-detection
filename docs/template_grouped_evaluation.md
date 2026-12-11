> Historical stage documentation. For current combined setup, evidence paths, status and handover, see [handover.md](handover.md) and the root README. Prior references to pending work describe that stage, not current completion.

# Provisional Template-Grouped Pilot

This add-on preserves previous pilot experiments. It evaluates the quarantined/cleaned pilot dataset (3,984 rows, 498 source IDs, 484 candidate template groups); inherited labels are NOT independently verified. No private dataset, fitted model or raw SMS is included. Source-level identifiers in results should be shared only with authorization. No links are visited.

## Windows reproduction
Extract into the project root (or use this package as a separate directory). Keep previous experiment folders unchanged. Copy `Arabic_SMS_8_Patterns_provisional_pilot.csv` from `the private dataset-cleaning archive` into `data/private/` without editing or re-saving it. Required SHA-256: `fef4081d0803271362ebaa7bce5b2f907408f0ae68731039bc6b01b7f290d75c`.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe tests/test_context_normalization.py
.\.venv\Scripts\python.exe tests/test_url_presence_comparator.py
.\.venv\Scripts\python.exe src/template_grouped_evaluation.py --feature-selection legacy --out results/template_grouped_windows
.\.venv\Scripts\python.exe verify_template_evidence.py --out results/template_grouped_windows
```

Archived Linux reference is under `results/template_grouped_evaluation`. `python verify_template_evidence.py` recomputes its metrics and verifies manifests. The new output directory avoids overwriting the reference. Copy the Windows logs and results only after successful execution; the metric checker alone does not prove Linux/Windows prediction equivalence.

## Method
Sorted candidate groups are stratified by inherited group label, 50/20/30 (rounded), seed 42. Actual train/validation/test rows: 2008/776/1200; sources: 251/97/150; groups: 242/96/146. No source or candidate-group overlap. Training excludes the stored OBFUSCATION pattern (1757 fitting rows). Validation not used for tuning. Same classifier configuration and threshold 0.5 for E1/E2/E2+/E2++/E3; two fixed URL-only rules serve as diagnostic comparisons. Controlled perturbations are scored on the seven other patterns (1050 rows); stored obfuscation 150 rows; all eight patterns 1200 rows. Majority-class reference is reported separately. The existing 14 synthetic multilingual controls are evaluated separately across all seven methods; do not count them as independent real-world data. Text recovery compares to the same mode's clean normalized text only for changed controlled rows.

## Expected evidence
49 pilot comparisons, 46200 repeated prediction rows, 56 per-pattern comparisons, 28 changed-only comparisons, 98 synthetic control predictions. Unit tests: 11 ordinary passes + 2 known expected failures; 7 URL tests pass. Linux E3 overall accuracy 96.0833%, recall 91.875%, F1 86.217%, FPR 3.269%; E2+ ties. Same-script boundary accuracy drops to 90.381%. All seven methods miss all seven synthetic phishing controls. These are provisional results, not a confirmed independent test. The earlier full-data pilot had different labels retained and different splits: cross-pilot changes cannot be attributed solely to template grouping. Historical Windows runs showed E1 discrepancies; the independent deterministic diagnostic passed. The integrated release requires a Windows rerun. Human review and provenance/license confirmation remain pending. Candidate text-similarity groups do not establish actual campaign independence. Previous experimental evidence and existing regression tests must be retained.
