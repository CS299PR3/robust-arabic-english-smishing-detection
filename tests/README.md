# Multilingual controlled tests

Run `tests/run_controls.py` after training the baseline. The 14 handcrafted cases cover seven language conditions, with one legitimate and one security-positive control each. The scenarios are not independently collected real-world SMS. A failed classification is an experimental finding, not necessarily a script error.

Run `python tests/test_deterministic_features.py` for the six training-only feature-selection regression tests. The normalization suite still includes two known expected failures; do not count them as resolved.
