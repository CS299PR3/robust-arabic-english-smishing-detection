# Ten-minute reproducible demo (proposed allocation)

Pretrain original models: `python src/context_evaluation.py`. Run from root. Do not open SMS links. Use archived logs if a live operation takes too long; distinguish live from recorded evidence. Full timed rehearsal is not yet confirmed.

| Time | Presenter | Action / expected evidence |
|---|---|---|
| 0:00–2:30 | Abdullah | Problem, dataset bias, baseline. Show baseline 97.62% on 42 rows. |
| 2:30–4:30 | Abdulaziz | Run `python fix_cli_encoding.py`; view `evidence/windows_demo_utf8/02_within_word.log` (UTF-8); E2+ and E3 repair split word. |
| 4:30–5:30 | Abdulaziz | Show `03_number_boundary.log`, `04_mixed_boundary.log`; E3 retains ZWSP instead of concatenating. |
| 5:30–7:00 | Abdulaziz | Show aggregate comparison tables; initial E2 88.10% vs E3 97.62% within words; E2+ 61.90% vs E3 4.76% FPR near numbers; final template E3 96.08% and ties E2+. |
| 7:00–8:30 | Ahmed | Show `05_known_failure.log`, `06_invalid_input.log`; E3 joins independent words; invalid input rejected. |
| 8:30–10:00 | Ahmed | URL-only 100% initial vs 50% controls, 0 recall; final synthetic regression all models miss 7 phishing cases; data review and Semester 2 plan. |

PowerShell: `Get-Content evidence/windows_demo_utf8/02_within_word.log -Encoding UTF8`. The script validates expected behavior, not detection accuracy. Record actual elapsed time, unexpected errors, presenters' sign-off and team approval. The allocation is proposed; not individual authorship evidence.
