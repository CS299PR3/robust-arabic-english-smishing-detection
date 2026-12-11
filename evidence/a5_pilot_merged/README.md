# A5 pilot evidence on the merged 7-pattern dataset (v0.6.1)

Aggregates from:

```
python clean_dataset.py --data data/private/Merged_SMS_7_Patterns.csv --out data/private/merged_cleaning --prefix Merged_SMS_7_Patterns
copy data\private\merged_cleaning\Merged_SMS_7_Patterns_provisional_pilot.csv data\private\
python src/repeated_pilot.py --data data/private/Merged_SMS_7_Patterns_provisional_pilot.csv --out results/a5_pilot_merged
```

Same files and meaning as `evidence/a5_pilot/`, plus `cleaning_summary.json` (quarantine counts). The merged data has no stored OBFUSCATION variant, so that condition is absent; the six ZWSP conditions are generated from clean text as before. Raw predictions: 352,800 rows, SHA-256 in `predictions.sha256`.

Labels are inherited and unverified; the DS2 sources have unverified provenance and redistribution status. Template groups are a similarity heuristic.
