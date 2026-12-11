# Semester 2 — prioritized backlog

Proposed owners; team confirmation pending. Supervisor feedback prioritizes independently sourced data and evaluation before adding features.

| Priority | Work | Proposed owner | Acceptance evidence |
|---|---|---|---|
| P0 must-have | Independent Arabic/English dataset, legitimate URLs and link-free phishing | Abdullah | Licensed/consented sources; provenance, two bilingual reviewers, verified labels; document all four class/URL strata |
| P0 must-have | Template/campaign leakage and larger independent evaluation | Abdullah + Abdulaziz | Freeze external test, deduplicate across partitions; dialect/code-switch/obfuscation strata; per-group F1/FPR, confidence intervals clustered by source |
| P0 must-have | Regression and word boundary integrity | Abdulaziz + Ahmed | Retain all 14 controls, 13 normalization tests, 7 URL tests; track 7 missed phishing cases and two known joining failures; exact recovery |
| P0 must-have | Stronger Arabic detector comparison where feasible | Abdulaziz | Verify code/license and compare on identical inputs and threat model; if unavailable document feasibility blocker |
| P1 | Unicode homoglyph detection | Abdulaziz | UTS #39-informed mapping tests, legitimate mixed scripts, raw text retained |
| P1 | Security token protection | Ahmed + Abdulaziz | URL/OTP/phone span integrity and negative controls |
| P1 | Dialect preservation | Abdullah + Abdulaziz | Verify meaning/negation and language-pattern metrics |
| P2 optional | Local Streamlit UI | Ahmed | Working interface with scores, labels, safety notice, invalid input checks |

Open risks: uncertain licenses and labels; template similarity is imperfect; URL shortcut; class imbalance; E3 word merging; zero recall on external synthetic controls; scores uncalibrated. Proposed independent evaluation goals recall >=90%, FPR <=5% subject to supervisor agreement; report uncertainty, run fixed seeds 42–46 on development splits; do not tune final test. See `handover.md` for restart checklist and frozen commit procedure.
