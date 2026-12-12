# Semester 2 — prioritized backlog

Proposed owners; team confirmation pending. Supervisor feedback prioritizes independently sourced data and evaluation before adding features.

| Priority | Work | Proposed owner | Acceptance evidence |
|---|---|---|---|
| P0 must-have | Independent Arabic/English dataset, legitimate URLs and link-free phishing | Abdullah | Licensed/consented sources; provenance, two bilingual reviewers, verified labels; document all four class/URL strata |
| P0 must-have | Template/campaign leakage and larger independent evaluation | Abdullah + Abdulaziz | Freeze external test, deduplicate across partitions; dialect/code-switch/obfuscation strata; per-group F1/FPR, confidence intervals clustered by source |
| P0 must-have | Regression and word boundary integrity | Abdulaziz + Ahmed | Retain all 14 controls, 13 normalization tests, 7 URL tests; track 7 missed phishing cases and two known joining failures; exact recovery |
| P0 must-have | Stronger Arabic detector comparison where feasible | Abdulaziz | Verify code/license and compare on identical inputs and threat model; if unavailable document feasibility blocker |
| P0 must-have | Word-boundary repair: combine E3 with a lexicon or subword check (on the merged data E3-L kept 95.3% accuracy at word boundaries and 95.4% recall when every word was split; on the earlier data its in-word token recovery was 16%) | Abdulaziz | Both word-boundary and every-word conditions within 0.5 pp of clean accuracy |
| P0 must-have | E4 (promised in A4): implement the preprocessing of Al Saidat et al., "A hybrid deep learning framework for Arabic smishing detection," NLP Journal 2026, from its published rules, after verifying the final paper | Abdullah | Each rule traced to the paper; E4 runs in the same pilot (seeds 42–46, seven conditions) beside E1–E3 |
| P0 must-have | E5 (promised in A4): our enhancement on top of E4 (safe ZWSP repair, starting from E3-L) | Abdullah + Abdulaziz | E5 minus E4 reported with group-bootstrap intervals in every condition; added value claimed only where the interval excludes zero |
| P1 | Unicode homoglyph detection | Abdulaziz | UTS #39-informed mapping tests, legitimate mixed scripts, raw text retained |
| P1 | Security token protection | Ahmed + Abdulaziz | URL/OTP/phone span integrity and negative controls |
| P1 | Dialect preservation | Abdullah + Abdulaziz | Verify meaning/negation and language-pattern metrics |
| Done in A5 | Local Streamlit UI | Abdulaziz | `app/streamlit_app.py`; end-to-end tests in `tests/test_app_model_store.py` |

Open risks: uncertain licenses and labels; template similarity is imperfect; URL shortcut; class imbalance; E3 word merging; zero recall on external synthetic controls; scores uncalibrated. Proposed independent evaluation goals recall >=90%, FPR <=5% subject to supervisor agreement; report uncertainty, run fixed seeds 42–46 on development splits; do not tune final test. See `handover.md` for restart checklist and frozen commit procedure.
