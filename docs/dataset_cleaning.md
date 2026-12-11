> Historical stage documentation. For current combined setup, evidence paths, status and handover, see [handover.md](handover.md) and the root README. Prior references to pending work describe that stage, not current completion.

# Dataset cleaning and label review

This is a conservative, reproducible audit of the supplied 5,040-row dataset. All original messages and labels remain unchanged. The provisional pilot is not verified ground truth. The original file remains untouched. Never publish private text, source IDs, or derived vocabularies without permission.

## Files
- `private_outputs/Arabic_SMS_8_Patterns_review_all.csv`: all rows, original labels, template groups, and review disposition.
- `private_outputs/Arabic_SMS_8_Patterns_provisional_pilot.csv`: 3,984 rows retained provisionally; 3,440 label 0 and 544 label 1. No label verification claimed.
- `private_outputs/Arabic_SMS_8_Patterns_quarantine.csv`: 1,056 rows (promotion, subscription, donation, payment, social_contact, survey) held for review, not relabeled or deleted.
- `private_outputs/source_label_review.csv`: one row per source, fields for two bilingual reviewers, adjudication, and evidence. Keep private.
- `private_outputs/template_similarity_edges.csv`: all flagged source pairs, including six prior cross-split flags. The 0.80 cosine threshold is a screening heuristic on normalized ORIGINAL records (character 3–5 grams). Connected components yield 613 groups, not proven independent campaigns. Preserve all eight variants of each source in the same group.
- `private_outputs/cleaning_summary.json`: input SHA-256 and audit counts.

## Repeat cleaning
Requires Python, pandas, scikit-learn (use your project environment). From the extracted folder:

```powershell
python clean_dataset.py --data "path/to/Arabic_SMS_8_Patterns.csv" --flags previous_similarity_flags.csv --out private_outputs
```

## Review labels
Two reviewers examine each source and variants locally. For this project define 0 as non-smishing (including non-fraudulent promotion if the evidence supports that decision), 1 as confirmed smishing, and leave uncertain cases pending. Use source/provenance and evidence of deception; do not visit suspicious links. Complete reviewer_1_label, reviewer_2_label, adjudicated_label and evidence_reference. Record `approved` only after evidence and adjudication have been agreed. Disagreements need documented adjudication; uncertainty remains pending. Do not fabricate reviews. Review both classes, not just quarantined categories.

When actual reviews are complete, run:

```powershell
python apply_review.py --audit private_outputs/Arabic_SMS_8_Patterns_review_all.csv --review private_outputs/source_label_review.csv --out reviewed_outputs
```

This exports only approved sources, propagates their adjudicated label to eight variants, retains original_label, and records changed rows. Check that each variant preserves meaning before approving its source. Approval fields are human attestations, not automatic validation of evidence.

## Next experiment
Do not overwrite the prior pilot experiments. Update the expanded evaluator to group by template_group_id (not just source_id) before splitting. Audit all pairs and remaining near duplicates, freeze test groups, report group/source counts and class/URL strata, and compare E1–E3 plus URL references and a majority-class comparator. The current provisional subset is imbalanced (86.35% label 0). No new model retraining or group-safe evaluation has been executed here. Confirm provenance and rights; independently sourced evaluation remains required.
