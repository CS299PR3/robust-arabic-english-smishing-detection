import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from context_evaluation import CONDITIONS
from model_store import MODEL_DIR, classify, load_models
from normalization import ZWSP
from repeated_pilot import split_every_word
from sms_checks import inspect_sms, show_invisible, validate_sms
from template_grouped_evaluation import split_data

MODELS, MANIFEST = load_models(MODEL_DIR)
SHOW = ('E1', 'E2+', 'E3')
DATA = ROOT / 'data/private' / MANIFEST['dataset']
EVIDENCE = ROOT / 'evidence' / {'Arabic_SMS_8_Patterns_provisional_pilot.csv': 'a5_pilot',
                                'Merged_SMS_7_Patterns_provisional_pilot.csv': 'a5_pilot_merged'}[MANIFEST['dataset']]
SUMMARY = pd.read_csv(EVIDENCE / 'summary.csv').set_index(['method', 'condition'])
CONTROLS = pd.read_csv(EVIDENCE / 'controls_summary.csv').groupby('method')[['tp', 'fn', 'fp', 'tn']].sum()


def pct(method: str, condition: str, metric: str) -> str:
    return f"{100 * SUMMARY.loc[(method, condition), f'{metric}_mean']:.1f}%"


def run(text: str) -> dict:
    return {r['mode']: r for r in classify(text, MODELS)}


def show(title: str, text: str, note: str) -> None:
    print(f'\n=== {title} ===\nInput : {show_invisible(text)}')
    hidden = sorted({f.code for f in inspect_sms(text)})
    if hidden:
        print('Flags :', ', '.join(hidden))
    for mode, r in run(text).items():
        if mode in SHOW:
            label = 'SMISHING' if r['label'] else 'legitimate'
            print(f"{mode:4} -> {label:10} score={r['score']:.3f} | {show_invisible(r['normalized'])[:110]}")
    print('Note  :', note)


def first(rows: pd.DataFrame, transform, want) -> str:
    for text in rows.sort_index().text:
        if want(run(text), run(transform(text))):
            return text
    raise LookupError('No demo message meets the rule; check the dataset hash.')


def main() -> None:
    _, _, test = split_data(pd.read_csv(DATA), seed=42)
    clean = test[test.pattern != 'OBFUSCATION']
    phishing, legit = clean[clean.label == 1], clean[clean.label == 0]
    word_boundary = CONDITIONS['Word boundary']

    sms = first(phishing, split_every_word,
                lambda c, a: c['E1']['label'] == 1 and a['E1']['label'] == 0 and a['E3']['label'] == 1)
    show('1. Baseline on a clean smishing SMS', sms, 'Baseline and E3 both detect it.')
    show('2. Same SMS, a ZWSP hidden inside every word', split_every_word(sms),
         f"Baseline misses it; E3 rejoins the words and detects it (pilot recall: E1 "
         f"{pct('E1', 'Every word split', 'recall')}, E3 {pct('E3', 'Every word split', 'recall')}).")
    show('3. Numbers next to a ZWSP', 'Transfer 100' + ZWSP + '99 SAR, ref 12' + ZWSP + '34',
         'Generic deletion (E2+) merges 100 and 99 into 10099; E3 keeps them apart. '
         'Compare the normalized text, not only the label.')
    fp = first(legit, word_boundary,
               lambda c, a: c['E3']['label'] == 0 and a['E3']['label'] == 1 and a['E1']['label'] == 0)
    show('4. Honest failure: ZWSP used between two real words', word_boundary(fp),
         f"E3 joins real words. Pilot at word boundaries: E3 recall {pct('E3', 'Word boundary', 'recall')} "
         f"and FPR {pct('E3', 'Word boundary', 'fpr')} vs E1 {pct('E1', 'Word boundary', 'recall')} and "
         f"{pct('E1', 'Word boundary', 'fpr')}. Semester 2: lexicon-guided repair (E3-L).")
    controls = pd.read_csv(ROOT / 'tests/multilingual_controls.csv')
    tc14 = controls.set_index('test_id').loc['TC14', 'text']
    show('5. Honest failure: link-free smishing in Saudi dialect (control TC14)', tc14,
         f"Link-free smishing controls caught by E3 across 5 seeds: {CONTROLS.loc['E3', 'tp']} of "
         f"{CONTROLS.loc['E3', 'tp'] + CONTROLS.loc['E3', 'fn']}; false alarms on legitimate controls: "
         f"{CONTROLS.loc['E3', 'fp']} of {CONTROLS.loc['E3', 'fp'] + CONTROLS.loc['E3', 'tn']}.")
    print('\n=== 6. Invalid input is rejected ===')
    for bad in ('   ', 'x' * 5000):
        try:
            validate_sms(bad)
        except ValueError as error:
            print('Rejected:', error)


if __name__ == '__main__':
    main()
