> Historical stage documentation. For current combined setup, evidence paths, status and handover, see [handover.md](handover.md) and the root README. Prior references to pending work describe that stage, not current completion.

# Reproducible setup

Run from the repository root using Python 3.13.5:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

For Linux, use `python3 -m venv .venv` and `.venv/bin/python` in place of the Windows executable. Requirements pin the experiment libraries, not every transitive dependency.

Place the authorized input at `data/private/apg_seven_patterns_140rows_features.csv`. Required model/evaluation columns are `text`, `label`, `source_id`, and `pattern`.

```powershell
Get-FileHash data/private/apg_seven_patterns_140rows_features.csv -Algorithm SHA256
.\.venv\Scripts\python.exe src\baseline.py 2>&1 | Tee-Object -FilePath results\baseline.log
.\.venv\Scripts\python.exe tests\run_controls.py 2>&1 | Tee-Object -FilePath results\controls.log
.\.venv\Scripts\python.exe -m pip freeze | Set-Content results\requirements-lock.txt
git rev-parse HEAD
```

Expected SHA-256: `316ba18f17e22009eb88520cc22f173260b5711ea0ec90d2f8d780a0c5850a70`.

Expected: 140 messages, 20 source IDs, zero source-ID overlap; 70/28/42 rows (10/4/6 sources). Training accuracy 100%, validation 96.43%, test 97.62%; matrix `[[20,1],[0,21]]`. Controls: 10/14 pass, accuracy 71.43%, matrix `[[4,3],[1,6]]`. Timing and model size may vary by platform.

The split is fixed by source ID (10 holdout sources, then 6 test and 4 validation, stratified using seed 42). TF-IDF is fitted on training only. Full predictions, model files, error rows and split assignments stay local; aggregate metrics are generated in `results/`. The tests load only a trusted locally generated model. No SMS links are visited.
