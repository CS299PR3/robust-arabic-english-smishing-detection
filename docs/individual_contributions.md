# Code contributions

The project includes team work and AI-assisted development. Individual authorship and all-member sign-off require reviewed diffs, commits and test evidence. The detailed allocation and personal identifiers are retained in the restricted handover. Do not infer authorship from the repository account alone.

| Workstream | Associated files |
|---|---|
| Baseline, normalization and model evaluation | `src/baseline.py`, `src/normalization.py`, `src/context_evaluation.py` |
| Dataset preparation, review and grouping | `clean_dataset.py`, `apply_review.py`, `src/template_grouped_evaluation.py` |
| URL comparison, integration and regression testing | `src/url_presence_comparator.py`, `tests/test_url_presence_comparator.py`, `fix_cli_encoding.py` |

## A5 component ownership (final, 2026-12-10)

One owner per file, so each member can show their own commits, tests and outputs in the A7 defense. The A5 files were drafted with AI assistance and integrate ideas from each member's prototype; each owner reviews, runs and commits their files from their own GitHub account. Merge order: Abdullah, then Ahmed, then Abdulaziz (the app imports the other two parts).

| Owner | Component | Code | Tests | Evidence and documents |
|---|---|---|---|---|
| Abdullah | E3 contribution: repeated pilot and lexicon repair | `src/normalization.py` (adds `normalization_steps` for the app's step view), `src/repeated_pilot.py`, `src/lexicon_repair.py`, `src/template_grouped_evaluation.py` (seed) | `tests/test_normalization_pilot.py` | `evidence/a5_pilot/`, `README.md`, `pytest.ini` |
| Ahmed | Message decomposition and offline evidence (from his SmishFusion prototype); merged-dataset integration and quarantine | `src/components.py`, `src/evidence.py`, `knowledge_base/entities.json`, `demo/run_demo.py`, `clean_dataset.py` (7 variants) | `tests/test_components_evidence.py` | `evidence/a5_pilot_merged/`, `docs/dataset_manifest.csv`, `docs/semester2_plan.md`, `docs/individual_contributions.md` |
| Abdulaziz | Local app, performance dashboard, model store, input safety (from his Streamlit prototype); setup and run guide | `app/streamlit_app.py`, `src/explain.py`, `src/model_store.py`, `src/sms_checks.py`, `.streamlit/config.toml` | `tests/test_app_model_store.py` | `docs/a5_poc.md`, `CHANGELOG.md`, `requirements.txt`, `docs/demo_script_a5.md`, `docs/a5_app_screenshot.png` |

`src/normalization.py` (E1–E3) predates A5. Its methods are unchanged; v0.6.3 only adds `normalization_steps`, which lists the E3 stages for display. Abdullah owns that change and explains E1–E3 in the defense as the base of his pilot.

Not integrated in A5: the IntentSVM classifier and online URL reputation (Google Safe Browsing, OpenPhish) from Ahmed's SmishFusion. Its training data and script are not in the repository, so its results cannot be reproduced yet; it is the Semester 2 candidate classifier.
