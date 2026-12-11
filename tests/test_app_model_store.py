"""App, model store and input safety. Owner: Abdulaziz.

Run from the project root: python -m pytest -q
Tests that need data/private/Merged_SMS_7_Patterns_provisional_pilot.csv skip without it.
"""
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from explain import char_diff, defang, top_words  # noqa: E402
from model_store import classify, load_models, train  # noqa: E402
from normalization import ZWSP  # noqa: E402
from sms_checks import inspect_sms, read_messages, show_invisible, validate_sms  # noqa: E402

DATA = ROOT / 'data/private/Merged_SMS_7_Patterns_provisional_pilot.csv'   # model_store default
private = pytest.mark.skipif(not DATA.exists(), reason='private dataset not present')


# --- input validation and Unicode findings -------------------------------------------------
@pytest.mark.parametrize('bad', ['', '   ', 'x' * 4097, 'hi\x00there', None, 42, ZWSP * 3, '!!!'])
def test_invalid_input_is_rejected(bad):
    with pytest.raises(ValueError):
        validate_sms(bad)


def test_valid_input_is_returned_unchanged():
    sms = 'تم تحديث حسابك\nYour code is 1234'
    assert validate_sms(sms) == sms


@pytest.mark.parametrize('text, kind, code', [
    ('حس' + ZWSP + 'اب', 'invisible', 'ZWSP'),
    ('pay‮usd', 'bidi', 'RLO'),
    ('pаypal', 'mixed-script', 'CYRILLIC+LATIN'),
    ('حسابaccount', 'mixed-script', 'ARABIC+LATIN'),
])
def test_inspect_flags_hidden_characters(text, kind, code):
    assert (kind, code) in {(f.kind, f.code) for f in inspect_sms(text)}


def test_inspect_ignores_plain_text_and_links():
    assert inspect_sms('Your parcel is ready. hxxps://example[.]com/track') == []


@pytest.mark.parametrize('name, data, expected', [
    ('m.txt', 'first message\n\nحدّث بياناتك\n'.encode(), ['first message', 'حدّث بياناتك']),
    ('m.csv', 'id,Text\n1,hello\n2,مرحبا\n'.encode('utf-8-sig'), ['hello', 'مرحبا']),
    ('m.txt', 'مرحبا بك'.encode('cp1256'), ['مرحبا بك']),        # older Windows Arabic files
])
def test_read_messages(name, data, expected):
    assert read_messages(name, data)[0] == expected


def test_read_messages_reports_skipped_lines_and_limits():
    messages, skipped = read_messages('m.txt', ('ok\n' + ZWSP + '\n' + 'x\n' * 5).encode(), max_messages=3)
    assert messages == ['ok', 'x', 'x'] and skipped[0].startswith('Line 2') and 'Stopped after 3' in skipped[-1]


@pytest.mark.parametrize('name, data', [('m.csv', b'id,msg\n1,x\n'), ('m.txt', b'\n \n')])
def test_read_messages_rejects_unusable_files(name, data):
    with pytest.raises(ValueError):
        read_messages(name, data)


def test_show_invisible_marks_zwsp():
    assert show_invisible('ac' + ZWSP + 'count') == 'ac⟨ZWSP⟩count'


# --- model store: hash check before loading ------------------------------------------------
@pytest.fixture(scope='module')
def trained(tmp_path_factory):
    if not DATA.exists():
        pytest.skip('private dataset not present')
    folder = tmp_path_factory.mktemp('models')
    train(DATA, folder)
    return folder


@private
def test_models_load_and_classify(trained):
    models, manifest = load_models(trained)
    assert list(models) == ['E1', 'E2', 'E2+', 'E2++', 'E3']
    assert manifest['dataset_sha256'] == json.loads((trained / 'manifest.json').read_text())['dataset_sha256']
    results = classify('Your account is suspended. Verify now: hxxps://x[.]com', models)
    assert all(0.0 <= r['score'] <= 1.0 and r['label'] in (0, 1) for r in results)


@private
def test_tampered_model_is_refused(trained, tmp_path):
    copy = tmp_path / 'copy'
    shutil.copytree(trained, copy)
    with open(copy / 'model_E3.joblib', 'ab') as handle:
        handle.write(b'tampered')
    with pytest.raises(RuntimeError, match='Hash mismatch'):
        load_models(copy)


@private
def test_incompatible_manifest_is_refused(trained, tmp_path):
    copy = tmp_path / 'copy'
    shutil.copytree(trained, copy)
    manifest = json.loads((copy / 'manifest.json').read_text())
    manifest['sklearn'] = '0.0.0'
    (copy / 'manifest.json').write_text(json.dumps(manifest))
    with pytest.raises(RuntimeError, match='scikit-learn'):
        load_models(copy)


@private
def test_training_is_deterministic(trained, tmp_path):
    train(DATA, tmp_path)
    first = json.loads((trained / 'manifest.json').read_text())['models']
    again = json.loads((tmp_path / 'manifest.json').read_text())['models']
    assert {m: e['sha256'] for m, e in first.items()} == {m: e['sha256'] for m, e in again.items()}


# --- the Streamlit app end to end (headless) ------------------------------------------------
@private
def test_app_end_to_end(trained, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv('SMISHING_MODELS', str(trained))
    app = AppTest.from_file(str(ROOT / 'app/streamlit_app.py'), default_timeout=60).run()
    app.text_area(key='sms').input('تم إيقاف حس' + ZWSP + 'ابك. حدّث بياناتك: hxxps://x[.]com').run()
    app.button[0].click().run()
    assert not app.exception
    assert app.metric[0].value.endswith('%')                            # smishing likelihood
    assert any('ZWSP' in w.value for w in app.warning)                  # hidden character flagged
    assert any('E3: repair hidden spaces' in m.value for m in app.markdown)   # step-by-step view
    assert any('Message parts' in h.value for h in app.subheader)        # decomposition is visible
    assert any('Why this score' in h.value for h in app.subheader)


@private
def test_app_rejects_empty_input(trained, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv('SMISHING_MODELS', str(trained))
    app = AppTest.from_file(str(ROOT / 'app/streamlit_app.py'), default_timeout=60).run()
    app.button[0].click().run()
    assert app.error and 'non-empty' in app.error[0].value


@private
def test_app_example_shows_evidence(trained, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv('SMISHING_MODELS', str(trained))
    app = AppTest.from_file(str(ROOT / 'app/streamlit_app.py'), default_timeout=60).run()
    app.selectbox(key='example').set_value('Fake bank link (Al Rajhi)').run()
    app.button[0].click().run()
    assert not app.exception
    shown = ' '.join(m.value for m in app.markdown)
    assert 'not** an official domain of Al Rajhi Bank' in shown       # Ahmed's domain check, visible
    assert 'Organisation mentioned: Al Rajhi Bank' in shown
    assert 'What to do' in ' '.join(w.value for w in app.warning)  # safety advice for smishing


def test_pilot_tab_works_without_models(monkeypatch, tmp_path):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv('SMISHING_MODELS', str(tmp_path))  # empty: no models
    app = AppTest.from_file(str(ROOT / 'app/streamlit_app.py'), default_timeout=60).run()
    assert not app.exception
    assert app.error and 'No trained models' in app.error[0].value
    assert any('E3:' in m.value and 'more smishing caught' in m.value for m in app.markdown)


def test_char_diff_rebuilds_both_versions():
    before, after = 'Acc' + ZWSP + 'ount  UPDATE', 'account update'
    pieces = char_diff(before, after)
    assert ''.join(p for k, p in pieces if k != 'added') == before
    assert ''.join(p for k, p in pieces if k != 'removed') == after
    assert ('removed', ZWSP) in pieces


def test_defang_never_leaves_a_clickable_link():
    assert defang('https://alrajhi-update.com/login') == 'hxxps://alrajhi-update[.]com/login'
    assert defang('hxxps://x[.]com') == 'hxxps://x[.]com'          # already defanged: unchanged


@private
def test_top_words_add_up_to_the_model_decision(trained):
    import numpy as np
    models, _ = load_models(trained)
    results = classify('عميل الراجحي، حدّث بياناتك وأدخل رمز التحقق عبر الرابط', models)
    text = next(r['normalized'] for r in results if r['mode'] == 'E3')
    model = models['E3']
    effects = top_words(model, text, k=10_000)
    intercept = model.named_steps['logreg'].intercept_[0]
    assert np.isclose(sum(e['effect'] for e in effects) + intercept, model.decision_function([text])[0])
    assert abs(effects[0]['effect']) >= abs(effects[-1]['effect'])


@private
def test_app_shows_when_e3_changes_the_verdict(trained, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv('SMISHING_MODELS', str(trained))
    app = AppTest.from_file(str(ROOT / 'app/streamlit_app.py'), default_timeout=60).run()
    app.selectbox(key='example').set_value('Every word split by ZWSP').run()
    app.button[0].click().run()
    assert not app.exception
    assert any('E3 changed the verdict' in i.value for i in app.info)
