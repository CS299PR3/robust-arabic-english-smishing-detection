# Robust Arabic–English Smishing Detection

Detecting SMS phishing (smishing) in Arabic, English and mixed messages, even when the attacker hides **invisible characters** inside words to slip past keyword-based filters.

KAUST CS299 capstone · Abdullah Hattan · Abdulaziz Alothman · Ahmed Almutairi

![The local app on a message with a hidden character inside every word](docs/a5_app_screenshot.png)

## The problem

A zero-width space (ZWSP, U+200B) is invisible on screen, but it splits a word for a computer: `ت​حديث` looks like `تحديث` (update) to a person, yet a text model sees two unknown pieces. Attackers use this to break the words a smishing filter relies on.

Removing every ZWSP is not safe either: between a number and a letter (`100​99`) or between Arabic and English it can separate two real tokens, and deleting it joins them (`10099`).

## Our approach

One file, `src/normalization.py`, defines every method, so the app, the experiments and the tests use identical code.

| Method | What it does |
|---|---|
| **E1** (baseline) | Raw message, no normalization |
| **E2** | Standard normalization: Unicode NFKC, lower case, unified Arabic letters (أ إ آ → ا), no diacritics or tatweel, tidy spaces |
| **E2+** | E2, then delete every ZWSP |
| **E2++** | E2, then turn every ZWSP into a space |
| **E3** (proposed) | E2, then delete a ZWSP **only between two letters of the same script**; keep it at number and Arabic–English boundaries |
| **E3-L** (exploratory) | Like E3, but join two pieces only when the joined word appears in the training text |

Each method feeds the same classifier: TF-IDF of word 1–2 grams (10,000 features) with a class-balanced logistic regression, threshold 0.50.

## Results

Repeated over five seeds (42–46). Messages from the same template never appear in both training and test. Main dataset: 3,984 messages.

| Attack condition | Smishing caught (recall) E1 → E3 | False alarms (FPR) E1 → E3 |
|---|---|---|
| Clean messages | 89.8% → 89.2% | 2.9% → 2.8% |
| ZWSP inside one word | 89.4% → 89.2% | 3.3% → 2.8% |
| **ZWSP inside every word** | **27.5% → 89.2%** | 2.7% → 2.8% |
| ZWSP at number / Arabic–English boundaries | 89.8% → 89.2% | 2.9% → 2.8% |
| ZWSP between two real words | 89.8% → 91.7% | **2.9% → 8.1%** |

- **E3 restores detection** when every word is split: the baseline misses most smishing, and E3 brings it back to the clean level.
- **Known limitation:** when a ZWSP sits between two real words, E3 joins them, and false alarms rise (larger merged dataset: recall falls to 48.0%). E3-L addresses this and is the main candidate for the next semester. Two tests are marked as expected failures so the limitation stays visible.

Full tables, per-seed results and bootstrap intervals: `evidence/a5_pilot/` (main dataset) and `evidence/a5_pilot_merged/` (6,531 messages).

## The app

A local Streamlit app, offline, that never opens links.

- **Check messages:** paste an SMS or upload a `.txt` (one per line) or `.csv` (`text` column). You get:
  - the E3 smishing likelihood, compared with the baseline, and a note when E3 changes the verdict;
  - **Message parts:** links, codes, amounts, phone numbers, email and IBAN highlighted, a check of whether the link's domain belongs to the bank named in the message (SNB, Al Rajhi, Riyad Bank), and intent signals;
  - **Why this score:** the words that moved the model most;
  - **What normalization did:** each step, with removed text in red and added text in green.
- **Pilot results:** pick a scenario and compare the baseline with E3 in plain language.

## Run it (Windows CMD)

Python 3.13.

```cmd
py -3.13 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt

python -m pytest -q
python src/repeated_pilot.py --out results/a5_pilot
python src/model_store.py train
python demo/run_demo.py
streamlit run app/streamlit_app.py
```

Expected: `108 passed, 2 xfailed`; the pilot writes its tables to `results/a5_pilot`; `train` builds the app's models in `models/a5/`; the demo prints six cases; the app opens at http://localhost:8501. The data-dependent steps need the files in `data/private/`.

On Linux or macOS, use `python3 -m venv .venv` and `source .venv/bin/activate`. The full command list with expected outputs is in [`docs/a5_poc.md`](docs/a5_poc.md).

## Data

The datasets are in `data/private/`, and each file's SHA-256 is listed in [`docs/dataset_manifest.csv`](docs/dataset_manifest.csv). They are derived from APG Arabic Phishing Guard and team-supplied corpora, and permission to redistribute them has **not** been confirmed (see [`docs/dataset_licenses.md`](docs/dataset_licenses.md)). Keep this repository private and do not share the files outside the course.

Ambiguous categories (retail promotions, payments, subscriptions and others) are held back from training until two reviewers label them. Spam labels are not treated as phishing.

## Security choices

- Models are loaded only after their SHA-256, rules version, threshold and library versions match the manifest, because Joblib files can run code.
- Input is checked for length, control characters, hidden characters, text-direction tricks and mixed-script words.
- Links are always shown defanged (`hxxps://…[.]com`) and are never opened.

## Repository map

| Path | Contents | Owner |
|---|---|---|
| `src/normalization.py`, `src/repeated_pilot.py`, `src/lexicon_repair.py`, `src/template_grouped_evaluation.py` | Normalization methods and the repeated pilot | Abdullah |
| `src/components.py`, `src/evidence.py`, `knowledge_base/`, `clean_dataset.py`, `demo/` | Message decomposition, offline evidence, data cleaning | Ahmed |
| `app/`, `src/model_store.py`, `src/sms_checks.py`, `src/explain.py` | App, model store, input safety, score explanations | Abdulaziz |
| `tests/` | `test_normalization_pilot.py`, `test_components_evidence.py`, `test_app_model_store.py` and the earlier unit suites | each owner |
| `evidence/` | Results behind every number in the report | |
| `docs/` | Setup guide, demo script, dataset documentation, Semester 2 plan, individual contributions | |
