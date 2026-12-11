import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from lexicon_repair import build_lexicon, lexicon_repair  # noqa: E402
from normalization import ZWSP, normalization_steps, normalize_sms  # noqa: E402
from repeated_pilot import split_every_word  # noqa: E402
from template_grouped_evaluation import split_data  # noqa: E402

DATA = ROOT / 'data/private/Merged_SMS_7_Patterns_provisional_pilot.csv'   # model_store default
EARLIER = ROOT / 'data/private/Arabic_SMS_8_Patterns_provisional_pilot.csv'
QUARANTINED = {'promotion', 'subscription', 'donation', 'payment', 'social_contact', 'survey'}
private = pytest.mark.skipif(not DATA.exists(), reason='private dataset not present')
both_datasets = pytest.mark.parametrize('path', [
    pytest.param(p, id=p.stem.split('_provisional')[0],
                 marks=pytest.mark.skipif(not p.exists(), reason='private dataset not present'))
    for p in (DATA, EARLIER)])


@pytest.mark.parametrize('raw, expected', [
    ('حس' + ZWSP + 'اب', 'حساب'),                               # Arabic word repaired
    ('ac' + ZWSP + 'count', 'account'),                         # Latin word repaired
    ('code' + ZWSP + '1234', 'code' + ZWSP + '1234'),           # number boundary kept
    ('100' + ZWSP + '99', '100' + ZWSP + '99'),                 # numbers never merged
    ('حساب' + ZWSP + 'account', 'حساب' + ZWSP + 'account'),     # cross-script kept
    ('hxxps://bank[.]com/a' + ZWSP + 'b', 'hxxps://bank[.]com/ab'),  # link path joined too: no token protection yet
])
def test_e3_integrity(raw, expected):
    assert normalize_sms(raw, 'E3') == expected


@pytest.mark.parametrize('raw', ['Dear cus' + ZWSP + 'tomer, يُرجى تـحديث حس' + ZWSP + 'ابك  100' + ZWSP + '99 أو إ',
                                 'plain text', 'account' + ZWSP + 'update'])
def test_normalization_steps_end_at_e3(raw):
    steps = normalization_steps(raw)
    assert steps[0]['text'] == raw and steps[-1]['text'] == normalize_sms(raw, 'E3')
    assert len(steps) == 6


def test_e3_known_failure_joins_two_words():
    """Honest limitation shown in the demo: two real words are joined."""
    assert normalize_sms('account' + ZWSP + 'update', 'E3') == 'accountupdate'


def test_lexicon_repair_separates_known_words_and_joins_split_word():
    lexicon = build_lexicon(['account update', 'حساب'])
    assert lexicon_repair('account' + ZWSP + 'update', lexicon) == 'account update'
    assert lexicon_repair('ac' + ZWSP + 'count', lexicon) == 'account'
    assert lexicon_repair('حس' + ZWSP + 'اب', lexicon) == 'حساب'
    assert lexicon_repair('code' + ZWSP + '1234', lexicon) == 'code' + ZWSP + '1234'


def test_split_every_word_hides_inside_long_words_only():
    assert split_every_word('Pay now account') == 'Pay now acc' + ZWSP + 'ount'


@both_datasets
@pytest.mark.parametrize('seed', [42, 43, 44, 45, 46])
def test_no_group_leakage(path, seed):
    parts = split_data(pd.read_csv(path), seed=seed)
    for field in ('source_id', 'template_group_id'):
        sets = [set(p[field]) for p in parts]
        assert not (sets[0] & sets[1] or sets[0] & sets[2] or sets[1] & sets[2])


@both_datasets
def test_quarantined_categories_are_excluded(path):
    data = pd.read_csv(path)
    leaked = data[(data.label == 1) & data.attack_type.isin(QUARANTINED)]
    assert leaked.empty, f'{len(leaked)} quarantined rows labelled smishing are in {path.name}'


@private
def test_merged_dataset_has_seven_variants_and_no_stored_obfuscation():
    data = pd.read_csv(DATA)
    assert data.groupby('source_id').pattern.nunique().eq(7).all()
    assert 'OBFUSCATION' not in set(data.pattern)

