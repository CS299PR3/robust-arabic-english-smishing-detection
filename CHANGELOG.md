# Changelog

## v0.6.3 — simpler app (candidate, team review pending)

- App redesigned: one input (paste a message or upload a `.txt`/`.csv` file of up to 1,000 messages), the E3 smishing likelihood shown as a large percentage with the baseline small below it, and each normalization step shown in order with what it changed. Evidence panel and all methods moved under **More details**; file results come as a table with CSV download; examples moved to a collapsed box under the input; no sidebar, and model details moved under **More details**.
- Result view explains the score: a bar with the threshold; a note when E3 changes the verdict from the baseline; safety advice when flagged; **Message parts** shows Ahmed's decomposition in the open (links, codes, amounts, phones highlighted; domain check, organisation and intent signals); **Why this score** shows the words that moved the E3 model; each normalization step marks removed text in red and added text in green. Files: an "E3 changed verdict" column, a count and a filter. New `src/explain.py` for these displays.
- Pilot results tab: pick a dataset and a plain-language scenario; Baseline vs E3 recall and false alarms, a one-line finding from the E3 intervals, one chart of every scenario; tables under **Full details**.
- Add `normalization_steps` (display only; its last step equals `normalize_sms(text, "E3")`) and `read_messages`. Add `altair` to requirements (already installed with Streamlit).
- Classifier and pilot unchanged: both predictions hashes reproduce. 108 passed, 2 xfailed.

## v0.6.2 — member prototypes integrated (candidate, team review pending)

- Add `src/components.py` (message decomposition with offsets, defanged links) and `src/evidence.py` (offline, diagnostic-only: bank-domain check, lookalike sender, intent, Arabizi, dialect), adapted from Ahmed's SmishFusion, with `knowledge_base/entities.json` and 26 tests.
- App: examples, optional claimed sender, evidence panel, and a pilot results tab with mean ± sd, E3 intervals, confusion counts and downloads, adapted from Abdulaziz's app. Models refresh when their files change.
- `load_models` also checks rules version, threshold, scikit-learn version and binary classes; `validate_sms` rejects text without letters or digits.
- Classifier, pilot and evidence unchanged: both predictions hashes reproduce. 95 passed, 2 xfailed.

## v0.6.1 — merged 7-pattern dataset (candidate, team review pending)

- Add `Merged_SMS_7_Patterns.csv` (7,686 rows, 1,098 sources; 600 sources new). `clean_dataset.py` accepts sources with 7 variants and takes `--prefix`; its quarantine keeps 6,531 rows from 933 sources and holds back 1,155 smishing-labelled rows in ambiguous categories (840 retail promotions). No label was changed.
- `split_data` accepts 7 or 8 variants per source; `repeated_pilot.py` skips the stored-obfuscation condition when a dataset has none; `model_store.py` trains on the merged provisional data by default (the earlier file stays available with `--data`).
- Demo notes now read their numbers from the evidence that matches the trained models.
- Tests run on both datasets and check that quarantined categories never reach training (64 passed, 2 xfailed).
- v0.6.0 evidence is unchanged: `evidence/a5_pilot/` and its predictions hash reproduce byte for byte. New evidence is in `evidence/a5_pilot_merged/`.

## v0.6.0 — A5 proof of concept (candidate, team review pending)

- Add a local Streamlit app that runs the baseline (E1) and the proposed repair (E3) side by side, flags invisible characters, bidi controls and mixed-script words, and rejects invalid input.
- Add a model store: five models trained on the seed-42 template-group split, saved with SHA-256 hashes and refused on mismatch.
- Add a repeated pilot over seeds 42–46 with token-level recovery, a stronger "every word split" stress condition and group-bootstrap intervals for E3 minus each comparator.
- Add exploratory E3-L (training-lexicon repair) as a Semester 2 candidate.
- Add 32 pytest tests, a six-case demo runner and A5 docs. `split_data` takes an optional seed (default unchanged); earlier evidence reproduces exactly.

## v0.5.3 — release candidate

- Add deterministic training-only TF-IDF feature selection for both expanded and template-grouped evaluations; all five trained methods use the same policy.
- Limit numerical-library threads to one in deterministic evaluation; record policy, vocabulary fingerprints and thread settings.
- Retain explicit legacy mode and historical aggregate evidence; protect nonempty output folders against overwriting.
- Add six regression tests and a verifier against the independent deterministic Linux reference, with optional restricted numerical scores.
- Integrated Linux rerun: 31/31 reference checks; legacy reruns: 15/15 reference CSVs match. Independent pre-integration Windows diagnostic: 22/22 checks.
- Known limitations remain: boundary ambiguity, all seven phishing regression controls missed, provisional labels and unverified external generalization. Integrated Windows execution is pending.

## v0.5.2 — frozen historical research release

The previous repository tag remains the reference for the original algorithms and experiments. Do not rewrite its results or retag it.
