import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from components import decompose
from evidence import analyze, arabizi_tokens, domain_check, identify, intent, load_registry

REGISTRY = load_registry()


def urls(text):
    return decompose(text)['urls']



def test_offsets_point_into_original_text():
    text = 'حدّث بياناتك hxxps://bank-update[.]com/a رمز التحقق: 4821'
    for span in decompose(text)['protected_spans']:
        assert text[span['start']:span['end']] == span['text']


@pytest.mark.parametrize('text, host, defanged', [
    ('Visit https://www.alahli.com/ now', 'www.alahli.com', False),
    ('www.riyadbank.com', 'www.riyadbank.com', False),
    ('hxxps://alrajhi-update[.]com/login', 'alrajhi-update.com', True),
    ('see (https://x.example/a).', 'x.example', False),
])
def test_links_are_found_and_hosts_read(text, host, defanged):
    found = urls(text)
    assert len(found) == 1 and found[0]['ascii_host'] == host and found[0]['defanged'] is defanged


@pytest.mark.parametrize('text, kind, value', [
    ('call 0551234567 today', 'phone', '0551234567'),
    ('IBAN SA03 8000 0000 6080 1016 7519', 'iban', 'SA03 8000 0000 6080 1016 7519'),
    ('رمز التحقق: 4821', 'otp', '4821'),
    ('مبلغ 500 ريال', 'amount', '500 ريال'),
    ('write to a@b.com', 'email', 'a@b.com'),
])
def test_structured_fields(text, kind, value):
    assert (kind, value) in {(f['kind'], f['text']) for f in decompose(text)['fields']}


def test_numbers_inside_links_are_not_separate_fields():
    assert decompose('https://example.org/a?x=123')['fields'] == []


@pytest.mark.parametrize('bad', ['', '   ', 'x' * 10_001, None])
def test_invalid_input(bad):
    with pytest.raises(ValueError):
        decompose(bad)



def test_official_host_for_claimed_sender():
    who = identify('SNB', 'Your statement', REGISTRY)
    assert domain_check(urls('https://www.alahli.com/'), who, REGISTRY)[0]['status'] == 'OFFICIAL_HOST'


def test_exact_host_not_substring():
    who = identify('SNB', '', REGISTRY)
    assert domain_check(urls('https://www.alahli.com.example.test/'), who, REGISTRY)[0]['status'] == 'NOT_OFFICIAL_HOST'


def test_bank_mentioned_in_text_with_foreign_link():
    result = analyze('عميل مصرف الراجحي، حدّث بياناتك hxxps://alrajhi-update[.]com/login')
    assert result['identity']['mentioned_entities'] == ['ALRAJHI']
    row = result['domains'][0]
    assert (row['status'], row['basis']) == ('NOT_OFFICIAL_HOST', 'mentioned in text')


def test_unknown_sender_has_no_reference():
    assert domain_check(urls('https://example.test/'), identify('', 'hello', REGISTRY), REGISTRY)[0]['status'] \
        == 'NO_REFERENCE_ENTITY'


def test_credentials_in_link_need_review():
    who = identify('SNB', '', REGISTRY)
    assert domain_check(urls('https://user:pass@www.alahli.com/'), who, REGISTRY)[0]['status'] == 'REVIEW_REQUIRED'


def test_sender_claim_is_never_authentication():
    assert identify('SNB', '', REGISTRY)['authenticated'] is False


def test_lookalike_sender_name():
    assert identify('AlRajhl', 'hi', REGISTRY)['possible_lookalike_entities'] == ['ALRAJHI']



def test_arabizi():
    assert ('mar7aba', 'مرحبا') in arabizi_tokens('mar7aba 3azizi')


def test_sensitive_request_without_caution():
    flags = intent('سيتم ايقاف حسابك، ارسل رمز التحقق')
    assert flags['sensitive_request'] and flags['sensitive_action_without_caution']


def test_caution_message_is_not_flagged_as_unsafe_request():
    assert not intent('لا تشارك رمز التحقق مع أي شخص')['sensitive_action_without_caution']


def test_evidence_never_changes_text():
    text = 'حس​ابك hxxps://x[.]com'
    assert analyze(text)['components']['text'] == text
