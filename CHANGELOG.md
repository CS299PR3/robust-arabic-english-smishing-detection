# Changelog

## v0.5.3 — release candidate

- Add deterministic training-only TF-IDF feature selection for both expanded and template-grouped evaluations; all five trained methods use the same policy.
- Limit numerical-library threads to one in deterministic evaluation; record policy, vocabulary fingerprints and thread settings.
- Retain explicit legacy mode and historical aggregate evidence; protect nonempty output folders against overwriting.
- Add six regression tests and a verifier against the independent deterministic Linux reference, with optional restricted numerical scores.
- Integrated Linux rerun: 31/31 reference checks; legacy reruns: 15/15 reference CSVs match. Independent pre-integration Windows diagnostic: 22/22 checks.
- Known limitations remain: boundary ambiguity, all seven phishing regression controls missed, provisional labels and unverified external generalization. Integrated Windows execution is pending.

## v0.5.2 — frozen historical research release

The previous repository tag remains the reference for the original algorithms and experiments. Do not rewrite its results or retag it.
