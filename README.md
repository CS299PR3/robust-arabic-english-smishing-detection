# Robust Arabic–English Smishing Detection

Detects SMS phishing (smishing) in Arabic, English and mixed messages, even when an attacker hides **invisible characters** inside words to slip past keyword-based filters.

KAUST CS299 MEng capstone · Abdullah Hattan · Abdulaziz Alothman · Ahmed Almutairi

![The local app checking a message with a hidden character inside eight words](docs/a5_app_screenshot.png)

## Contents

[Problem](#the-problem) · [Approach](#our-approach) · [Results](#results) · [Quick start](#quick-start-windows-cmd) · [Data](#data) · [App](#the-app) · [Project structure](#project-structure) · [Roadmap](#roadmap) · [Team](#team)

## The problem

A zero-width space (ZWSP, U+200B) is invisible on screen but splits a word for a computer: `ت​حديث` looks like `تحديث` (update) to a person, yet a text model sees two unknown pieces. Attackers use this to break the words a smishing filter relies on.

Removing every ZWSP is not safe either. Between a number and a letter, or between Arabic and English, it can separate two real tokens, and deleting it joins them (`100​99` becomes `10099`).

## Our approach

Every method lives in one file, `src/normalization.py`, so the app, the experiments and the tests run identical code.

| Method | What it does |
|---|---|
| **E1** (baseline) | Raw message, no normalization |
| **E2** | Standard normalization: Unicode NFKC, lower case, unified Arabic letters (أ إ آ → ا), no diacritics or tatweel, tidy spaces |
| **E2+** | E2, then delete every ZWSP |
| **E2++** | E2, then turn every ZWSP into a space |
| **E3** (proposed) | E2, then delete a ZWSP **only between two letters of the same script**; keep it at number and Arabic–English boundaries |
| **E3-L** (exploratory) | Like E3, but join two pieces only when the joined word appears in the training text |

Each method feeds the same classifier: TF-IDF of word 1–2 grams (10,000 features) with a class-balanced logistic regression, decision threshold 0.50.

## Results

Five seeds (42–46); messages from the same template never appear in both training and test. Recall = share of smishing caught; FPR = share of legitimate messages wrongly flagged.

| Attack condition | Main data (3,984 messages)<br>recall E1 → E3 · FPR E1 → E3 | Merged data (6,531 messages)<br>recall E1 → E3 · FPR E1 → E3 |
|---|---|---|
| Clean messages | 89.8% → 89.2% · 2.9% → 2.8% | 96.1% → 96.0% · 5.4% → 5.1% |
| ZWSP inside one word | 89.4% → 89.2% · 3.3% → 2.8% | 95.7% → 96.0% · 6.0% → 5.1% |
| **ZWSP inside every word** | **27.5% → 89.2%** · 2.7% → 2.8% | **44.8% → 96.0%** · 5.0% → 5.1% |
| ZWSP at number / Arabic–English boundaries | 89.8% → 89.2% · 2.9% → 2.8% | 96.1% → 96.0% · 5.4% → 5.1% |
| ZWSP between two real words | 89.8% → 91.7% · **2.9% → 8.1%** | **96.1% → 48.0%** · 5.4% → 5.6% |

- **E3 restores detection when every word is split**: the baseline misses most smishing, and E3 brings it back to the clean level, with no rise in false alarms.
- **Known limitation**: a ZWSP between two real words makes E3 join them. On the main data this raises false alarms; on the merged data it halves recall. E3-L keeps 96.0% recall in that case on the merged data and is the first Semester 2 fix. Two tests are kept as expected failures so the limitation stays visible.
- Full tables, per-seed results and bootstrap intervals: `evidence/a5_pilot/` (main data) and `evidence/a5_pilot_merged/` (merged data, used by the app).

## Quick start (Windows CMD)

Requires Python 3.13 and Git.

```cmd
git clone https://github.com/CS299PR3/robust-arabic-english-smishing-detection.git
cd robust-arabic-english-smishing-detection
py -3.13 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt pytest==9.1.1
python -m pytest -q
```

**Without the datasets** you can run the tests (`86 passed, 22 skipped, 2 xfailed`; the skipped ones need data), read every result in `evidence/`, and open the app's Pilot results tab.

**With the datasets** in `data/private/` (see [Data](#data)):

```cmd
python -m pytest -q
python src/repeated_pilot.py --data data/private/Merged_SMS_7_Patterns_provisional_pilot.csv --out results/my_run
python src/model_store.py train
python demo/run_demo.py
streamlit run app/streamlit_app.py
```

Expected: `108 passed, 2 xfailed`; the pilot writes its tables to `results/my_run` (use a new folder name each run, it will not overwrite one); `train` builds the app's models; the demo prints six cases; the app opens at http://localhost:8501. On Linux or macOS use `python3 -m venv .venv` and `source .venv/bin/activate`. Every command and its expected output: [`docs/a5_poc.md`](docs/a5_poc.md).

**Checking a rerun.** The summary, per-seed and interval tables reproduce exactly on any machine. The predictions file reproduces byte for byte on Linux; on Windows the last digits of the raw scores differ slightly, so compare the tables rather than that file's hash.

## Data

**The datasets are not in this repository.** They are derived from APG Arabic Phishing Guard and team-supplied corpora, and permission to redistribute them has not been confirmed ([`docs/dataset_licenses.md`](docs/dataset_licenses.md)). Authorized copies are shared privately, never through Git.

To use them, place the files in `data/private/` and check each one against its SHA-256 in [`docs/dataset_manifest.csv`](docs/dataset_manifest.csv). `.gitignore` keeps them, the trained models and all results out of Git.

Ambiguous categories (retail promotions, payments, subscriptions and others) are held back from training until two reviewers label them; spam labels are not treated as phishing. Cleaning steps: [`docs/dataset_cleaning.md`](docs/dataset_cleaning.md).

## The app

A local Streamlit app that works offline and never opens a link.

- **Check messages**: paste an SMS, or upload a `.txt` (one message per line) or `.csv` (a `text` column, up to 1,000 messages). For each message:
  - the E3 smishing likelihood against the threshold, with the baseline for comparison and a note when E3 changes the verdict;
  - **Message parts**: links, codes, amounts, phone numbers, email and IBAN highlighted; whether a link's domain belongs to the bank named in the message (SNB, Al Rajhi, Riyad Bank); intent signals;
  - **Why this score**: the words that moved the model most;
  - **What normalization did**: each step, with removed text in red and added text in green.
- **Pilot results**: pick a scenario and compare the baseline with E3 in plain language.

**Security choices.** Models load only after their SHA-256, rules version, threshold and library versions match the manifest, because Joblib files can run code. Input is checked for length, control characters, hidden characters, text-direction tricks and mixed-script words. Links are always shown defanged (`hxxps://…[.]com`).

## Project structure

```
app/                  Streamlit app
src/                  normalization, pilot, model store, input checks, message decomposition
tests/                pytest suites (the A5 suites plus the earlier unit suites)
evidence/             results behind every number in the reports
knowledge_base/       banks and their official domains
demo/                 terminal demo (six cases)
docs/                 setup guide, demo script, dataset documentation, Semester 2 plan
data/private/         datasets (not in Git)
models/, results/     created locally (not in Git)
```

## Roadmap

Semester 2 starts by fixing the two failures A5 exposed, then completes the comparison promised in A4. Full backlog: [`docs/semester2_plan.md`](docs/semester2_plan.md).

1. **Word-boundary repair**: develop E3-L so split words are rebuilt without joining real words.
2. **E4**: implement the preprocessing published by Al Saidat et al. (2026) and run it in the same pilot.
3. **E5**: our enhancement on top of E4, reported against E4 with confidence intervals.
4. **Independent data**: Arabic–English messages with legitimate links and link-free smishing, labels verified by two bilingual reviewers, and a frozen test set.

## Team

| Member | Main work |
|---|---|
| Abdullah Hattan | Normalization methods, the repeated pilot, E3-L |
| Ahmed Almutairi | Message decomposition, offline evidence, data cleaning, demo |
| Abdulaziz Alothman | App, model store, input safety, score explanations |

File-by-file ownership: [`docs/individual_contributions.md`](docs/individual_contributions.md).
