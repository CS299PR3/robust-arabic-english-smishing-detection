# A5 proof of concept: setup, run and expected outputs

The A5 package adds a local application and a repeated pilot on top of v0.5.3. The five normalization methods still come from one file, `src/normalization.py`; nothing in the earlier pipeline was rewritten. v0.6.3 only adds `normalization_steps`, which lists the E3 stages for display; `normalize_sms` is unchanged.

## What was added

| File | Purpose |
| --- | --- |
| `src/sms_checks.py` | Input validation (empty, over 4,096 characters, control characters) and Unicode findings: invisible characters (ZWSP, ZWNJ, ZWJ, WJ, BOM, SHY), bidi controls (Trojan Source) and words that mix scripts (homoglyph hint); `read_messages` reads a `.txt` or `.csv` file of messages |
| `src/model_store.py` | Trains the five models on the seed-42 template-group training rows, saves them with a SHA-256 manifest, refuses to load a model whose hash differs or whose rules version, threshold or scikit-learn version differs (compatibility checks from Abdulaziz's app), classifies one SMS with every model |
| `src/repeated_pilot.py` | Five seeds (42–46) × six methods × seven conditions; raw predictions, per-seed and mean metrics, token recovery, and group-bootstrap intervals for E3 minus each comparator |
| `src/lexicon_repair.py` | Exploratory E3-L: delete a same-script ZWSP only when the joined word is in the training lexicon (Semester 2 candidate) |
| `app/streamlit_app.py` | Local app, no sidebar. Tab 1: paste one SMS or upload a `.txt` (one message per line) or `.csv` (`text` column, up to 1,000 messages). For a message it shows: the E3 smishing likelihood as a large percentage with a bar and the threshold; whether E3 changed the verdict compared with the baseline (E1); safety advice when flagged; **Message parts**, the message with each link, code, amount, phone, email and IBAN highlighted (Ahmed's decomposition), the domain check, the organisation and intent signals; **Why this score**, the words that moved the E3 model most; and **What normalization did**, each step with removed text in red and added text in green. All methods and model details are under **More details**. A file gives a results table (with an "E3 changed verdict" column and a filter) and a CSV download. Examples sit in a collapsed box under the input. Tab 2: pick a dataset and a plain-language scenario; Baseline vs E3 recall and false alarms, a one-line finding from the E3 intervals, a chart of every scenario, full tables under **Full details** |
| `src/explain.py` | Display helpers, no effect on scores: `top_words` (each term's TF-IDF value × logistic regression weight; with the intercept they add up to the model's decision value), `char_diff` (what a step removed or added) and `defang` |
| `src/components.py` | Splits an SMS into links (including defanged `hxxps://…[.]`), emails, phones, IBANs, OTPs, amounts and numbers with character offsets (adapted from Ahmed's SmishFusion) |
| `src/evidence.py` | Offline, diagnostic-only evidence: claimed or mentioned bank vs link domain (`knowledge_base/entities.json`: SNB, Al Rajhi, Riyad Bank), lookalike sender names, intent signals, Arabizi, Saudi dialect markers (adapted from Ahmed's SmishFusion) |
| `tests/test_components_evidence.py` | 26 tests for decomposition and evidence, several ported from SmishFusion |
| `demo/run_demo.py` | The six demo cases, chosen by fixed rules from the seed-42 test split |
| `tests/test_normalization_pilot.py` | 22 tests: E3 integrity, lexicon repair, stress transform, no group leakage for all five seeds on both datasets, quarantine, merged-data shape |
| `tests/test_app_model_store.py` | 33 tests: input validation, Unicode findings, tampered and incompatible model refusal, deterministic training, reading message files, the display helpers, the app end to end (headless) |
| `.streamlit/config.toml` | Binds the app to `localhost` and disables usage statistics |
| `pytest.ini` | One `python -m pytest -q` runs the A5 suite and the three earlier unit suites |
| `evidence/a5_pilot/` | Aggregate pilot results, run information and the SHA-256 of the raw predictions file |

One existing function changed: `split_data` in `src/template_grouped_evaluation.py` now takes an optional `seed` (default 42, as before). A rerun of `template_grouped_evaluation.py` reproduced `evidence/deterministic_features/template/comparison.csv` exactly.

## Merged 7-pattern dataset (v0.6.1)

Since v0.6.1, `model_store.py` trains on the merged provisional data. Prepare it once (Windows Command Prompt, project root, virtual environment active):

```cmd
copy "D:\path\to\Merged_SMS_7_Patterns.csv" data\private\
python clean_dataset.py --data data/private/Merged_SMS_7_Patterns.csv --out data/private/merged_cleaning --prefix Merged_SMS_7_Patterns
copy data\private\merged_cleaning\Merged_SMS_7_Patterns_provisional_pilot.csv data\private\
python src/repeated_pilot.py --data data/private/Merged_SMS_7_Patterns_provisional_pilot.csv --out results/a5_pilot_merged
```

| File | Rows | SHA-256 |
| --- | --- | --- |
| `Merged_SMS_7_Patterns.csv` (input, copy without resaving) | 7,686 | `489b923867e2afc05fa26665031ccdf7e2c2641dbd34c9f639e92ddd66282bc7` |
| `Merged_SMS_7_Patterns_provisional_pilot.csv` (after quarantine) | 6,531 | `82851bc8b3e4b462dfc66d5ac899a689499b5e00a97450f487178cacafee68d1` |
| `results/a5_pilot_merged/predictions.csv` | 352,800 | `99ebeb099ee43740f8dd8c5d4c25362384621d34bb4baf0dc723aa2a9039d76b` |

The quarantine holds back 1,155 smishing-labelled rows in ambiguous categories (840 retail promotions, 238 payment, 56 subscription, 7 each of donation, social contact and survey) until two reviewers label them. `python src/repeated_pilot.py` without `--data` still reproduces the v0.6.0 evidence. To train the app on the earlier data: `python src/model_store.py train --data data/private/Arabic_SMS_8_Patterns_provisional_pilot.csv`.

## Setup (Windows PowerShell, from the project root)

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Get-FileHash data/private/Arabic_SMS_8_Patterns_provisional_pilot.csv -Algorithm SHA256
```

Linux or macOS: `python3 -m venv .venv && source .venv/bin/activate`. Expected dataset SHA-256: `fef4081d0803271362ebaa7bce5b2f907408f0ae68731039bc6b01b7f290d75c`. The dataset is private; obtain it from the team, never from a public copy.

## Run

```powershell
python -m pytest -q                                   # 108 passed, 2 xfailed (A5 suites + the three earlier unit suites)
python src/repeated_pilot.py --out results/a5_pilot   # about 10 seconds on a laptop CPU
python src/model_store.py train                       # writes models/a5/ and its manifest
python src/model_store.py predict "Your account is suspended. Verify now: hxxps://x[.]com"
python demo/run_demo.py                               # the six demo cases
streamlit run app/streamlit_app.py                    # http://localhost:8501
```

## Expected outputs

| Command | Expected |
| --- | --- |
| `pytest` | 108 passed, 2 xfailed with both datasets (the 2 expected failures are the documented E3 word-boundary limitation); private tests skip without it |
| `repeated_pilot.py` | 194,274 prediction rows; `predictions.csv` SHA-256 `63f15f36d6839ae05dd21746e2c813dce4cb7398aef2b443f31c8565b5f4e7ff` (Linux reference) |
| `model_store.py train` | 3,241 training rows (merged data; 1,757 with the earlier file), five models, `manifest.json` with one hash per model |
| `demo/run_demo.py` | Merged data: case 2 E1 legitimate (0.327), E3 smishing (0.839); case 4 E3 false alarm; case 5 TC14 missed. Notes print the matching pilot numbers |

Two runs on Linux produced byte-identical `predictions.csv`, `summary.csv` and `differences.csv`. A Windows rerun has not been done yet; compare its `predictions.csv` hash with the reference above.

## Safety rules

- The app and scripts never open a link or contact a network service; links are shown as plain text.
- `joblib` files can run code when loaded. `load_models` checks every model against `models/a5/manifest.json` first; never load a model from someone else.
- `results/`, `models/` and `data/private/` are excluded by `.gitignore`. Raw predictions hold no message text, but they are derived from an unlicensed dataset: share them only with the team and the instructor.
