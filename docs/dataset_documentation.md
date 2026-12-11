> Historical stage documentation. For current combined setup, evidence paths, status and handover, see [handover.md](handover.md) and the root README. Prior references to pending work describe that stage, not current completion.

# Dataset documentation

**Source:** [APG — Arabic Phishing Guard](https://github.com/hashme-husban/APG-Arabic-Phishing-Guard). The local research file is `apg_seven_patterns_140rows_features.csv`, derived from 20 APG source records and expanded into seven synthetic language conditions. Labels are inherited and provisional; independent adjudication is not established.

| Pattern | Legitimate | Phishing | Total |
|---|---:|---:|---:|
| ORIGINAL | 9 | 11 | 20 |
| EN_ONLY | 9 | 11 | 20 |
| AR_EN | 9 | 11 | 20 |
| AR_WITH_EN_TERM | 9 | 11 | 20 |
| SAUDI_DIALECT | 9 | 11 | 20 |
| SAUDI_AR_EN | 9 | 11 | 20 |
| SAUDI_AR_WITH_EN_TERM | 9 | 11 | 20 |
| Total | 63 | 77 | 140 |

`label=0` means legitimate and `label=1` means phishing. Columns: `text`, `label`, `attack_type`, `pattern`, `source_id`, `URL`, `EMAIL`, `PHONE`. Only `text` enters the model. Source IDs are used for grouping. The structured feature columns and attack type are not predictors.

| Split | Source messages | Variants |
|---|---:|---:|
| Training | 10 | 70 |
| Validation | 4 | 28 |
| Test | 6 | 42 |

All 77 phishing variants have URLs; none of the 63 legitimate variants do. No records have positive EMAIL or PHONE indicators. This perfect URL/class association and the small number of source texts limit validity. Language variants are related, not independent messages. Zero source-ID overlap is not proof of zero campaign overlap.

Treat the input and full generated predictions as restricted research material. Do not redistribute without verified permissions. The dataset's SHA-256 is `316ba18f17e22009eb88520cc22f173260b5711ea0ec90d2f8d780a0c5850a70`.
