> Historical stage documentation. For current combined setup, evidence paths, status and handover, see [handover.md](handover.md) and the root README. Prior references to pending work describe that stage, not current completion.

# Expanded dataset evaluation (separate retrospective pilot)

Extract this patch into the existing project root. Keep the original dataset files and results. Place the supplied CSV in data/private/Arabic_SMS_8_Patterns.csv (rename the uploaded file, without editing its content). SHA-256: 23584b5bc26fe5ba34e468934433f698280fc9d33bc20e688f050b88c61ad435.

From the project root:

```
python tests/test_context_normalization.py
python tests/test_url_presence_comparator.py
python src/expanded_evaluation.py --feature-selection legacy --out results/expanded_legacy
```

With the command above, results are written separately to results/expanded_legacy/ (comparison.csv, per_pattern.csv, url_diagnostics.csv, run_info.json, predictions.csv, source_split.csv). Keep raw predictions and source manifests restricted. No text or URLs are written by the evaluator; no URLs are visited. The patch contains only code and aggregate evidence.

The stratified source-ID split uses seed 42 and 50/20/30% of the 630 groups (315/126/189); allocated rows 2520/1008/1512. Only seven non-OBFUSCATION patterns of training groups (2205 rows) are fitted. All eight held-out patterns are evaluated on 1512 rows, stored OBFUSCATION separately on 189 rows, and clean and four controlled conditions on 1323 rows. Validation is reserved, not used for tuning. Same TF-IDF and balanced LR settings as original pilot; threshold 0.5. 49 method-condition summaries, 58,212 repeated predictions, and 56 per-pattern results. These are not independent samples. No new model artifacts are saved or old results overwritten.

Literal URL-only comparator uses existing regex. URL-marker comparator additionally recognizes [URL] placeholders, hxxp(s) and common defanged www markers. The URL metadata column is used only for a separate diagnostic and is not a model input. This is not URL verification or a deployable detector. A majority prediction reference on the held-out set has accuracy 1032/1512 (68.25%).

New dataset contains 3440 label-0 and 1600 label-1 rows, no missing fields, no exact or case/whitespace-normalized duplicates and no conflicting source labels. Metadata reports 384 legitimate URL-present rows and 568 phishing-labeled URL-absent rows. Actual literal regex matches only four messages, so URL metadata and text detection must be distinguished. The metadata is not independently verified. The dataset includes 960 promotion rows labeled 1; review these labels against a smishing-specific definition. No normalized exact overlap with the original 140-row dataset was found; this does not establish source/campaign independence. The provenance, source-level independence and redistribution permission of the new corpus are unverified. Treat this as an expanded retrospective pilot rather than an independently verified external test. Historical Linux run is recorded; subsequent Windows runs exhibited E1 discrepancies. See [deterministic evaluation](deterministic_features.md) for the new default.
