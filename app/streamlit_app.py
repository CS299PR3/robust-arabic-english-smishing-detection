"""Local A5 proof of concept.

Tab 1: paste one SMS or upload a file of messages; see the smishing likelihood from the
proposed method (E3) against the baseline, whether E3 changed the verdict, the message
split into its parts, the words that moved the score, and what each normalization step
removed or added. Tab 2: the pilot results in plain language, details on demand.

    python src/model_store.py train          # once
    streamlit run app/streamlit_app.py       # http://localhost:8501

Offline by design: links are shown as text and never opened; models load only after
their SHA-256 and manifest checks pass. Team credits: message decomposition and evidence
adapted from Ahmed's SmishFusion; examples, performance dashboard, compatibility checks
and cache refresh adapted from Abdulaziz's app.
"""
import html
import os
import sys
import unicodedata
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from evidence import analyze  # noqa: E402
from explain import char_diff, defang, top_words  # noqa: E402
from model_store import MODEL_DIR, classify, load_models, signature  # noqa: E402
from normalization import ZWSP, normalization_steps  # noqa: E402
from sms_checks import MAX_CHARS, MAX_MESSAGES, inspect_sms, read_messages, show_invisible, validate_sms  # noqa: E402

ROLE = {'E1': 'Baseline (A3)', 'E2': 'Standard normalization', 'E2+': 'Delete every ZWSP',
        'E2++': 'ZWSP to space', 'E3': 'Proposed: same-script repair', 'E3-L': 'Exploratory: lexicon repair'}
DATASETS = {'Main dataset (report, 3,984 messages)': ROOT / 'evidence/a5_pilot',
            'Larger merged dataset (6,531 messages)': ROOT / 'evidence/a5_pilot_merged'}
SHORT = {'Clean': 'Normal', 'Every word split': 'Inside every word', 'Within word': 'Inside one word',
         'Number boundary': 'Next to numbers', 'Arabic-English boundary': 'Arabic–English', 'Word boundary':
         'Between words', 'Stored obfuscation': 'Dataset disguised'}
SCENARIOS = {  # pilot condition -> (plain name, what the attacker or the data does)
    'Clean': ('Normal messages', 'No tricks: the messages as they are.'),
    'Every word split': ('Hidden space inside every word',
                         'The attacker hides an invisible space (ZWSP) in the middle of every word.'),
    'Within word': ('Hidden space inside one word', 'One invisible space is hidden inside one word.'),
    'Number boundary': ('Hidden space next to numbers', 'Invisible spaces sit next to digits, e.g. amounts.'),
    'Arabic-English boundary': ('Hidden space between Arabic and English',
                                'Invisible spaces sit where Arabic and English meet.'),
    'Word boundary': ('Hidden space between two words (known weakness)',
                      'Invisible spaces replace the normal spaces between words.'),
    'Stored obfuscation': ("The dataset's own disguised messages", 'Obfuscated versions included in the dataset.'),
}
EXAMPLES = {
    '—': '',
    'Legitimate appointment': 'تم تأكيد موعدك يوم الأحد الساعة 10 صباحاً. Your appointment is confirmed.',
    'Fake bank link (Al Rajhi)': 'عميل مصرف الراجحي، تم إيقاف حسابك مؤقتاً. حدّث بياناتك وأدخل رمز التحقق عبر '
                                 'الرابط hxxps://alrajhi-update[.]com/login',
    'Every word split by ZWSP': (
        'Dear cus' + ZWSP + 'tomer, your acc' + ZWSP + 'ount has be' + ZWSP + 'en susp' + ZWSP + 'ended. '
        'ير' + ZWSP + 'جى تح' + ZWSP + 'ديث بيا' + ZWSP + 'ناتك فو' + ZWSP + 'راً hxxps://secure-update[.]com'),
    'Numbers next to a ZWSP': 'Transfer 100' + ZWSP + '99 SAR, ref 12' + ZWSP + '34',
    'Known limitation: two words joined': 'account' + ZWSP + 'update',
    'Link-free scam (labour office)': 'رسالة من مكتب عمل تم اختيارك لاستلام مساعدة مالية بقيمة 50 الف ريال. '
                                      'تواصل مع مدير المكتب عبر الرابط',
}

st.set_page_config(page_title='Arabic-English smishing check', layout='wide')


@st.cache_resource(show_spinner=False)
def get_models(folder: str, version: tuple):
    """`version` changes when model files change, so retrained models are picked up."""
    return load_models(Path(folder))


def load_trained_models():
    """Return (models, manifest), or (None, None) after showing why they could not load."""
    folder = Path(os.environ.get('SMISHING_MODELS', str(MODEL_DIR)))
    try:
        return get_models(str(folder), signature(folder))
    except FileNotFoundError:
        st.error('No trained models found. Run `python src/model_store.py train` first.')
    except RuntimeError as error:
        st.error(str(error))
    except Exception:  # noqa: BLE001 - show a short message, never a stack trace
        st.error('The models could not be loaded. Reinstall requirements.txt and retrain.')
    return None, None


def use_example():
    st.session_state['sms'] = EXAMPLES[st.session_state['example']]
    st.session_state.pop('results', None)


def score_text(text: str, models: dict) -> dict:
    by_mode = {r['mode']: r for r in classify(text, models)}
    return dict(text=text, e3=by_mode['E3']['score'], label=by_mode['E3']['label'],
                baseline=by_mode['E1']['score'], all=by_mode)


# ------------------------------------------------------------------ tab 1 helpers
PART_STYLE = {  # part kind -> (label, background, text colour)
    'url': ('link', '#fde2e1', '#9b1c1c'), 'otp': ('code', '#fff1d6', '#8a4b00'),
    'amount': ('amount', '#ece4ff', '#4b2a99'), 'phone': ('phone', '#dcecff', '#164e9c'),
    'email': ('email', '#d9f3f0', '#0b5e55'), 'iban': ('IBAN', '#efe6dc', '#6b4423')}
DOMAIN_TEXT = {'OFFICIAL_HOST': 'is an official domain of {e} (this still does not prove it is safe)',
               'NOT_OFFICIAL_HOST': 'is **not** an official domain of {e}',
               'REVIEW_REQUIRED': 'could not be matched to {e}; check it yourself',
               'NO_REFERENCE_ENTITY': 'no known organisation to compare it with'}
INTENT_TEXT = {'sensitive_request': 'Asks for sensitive data (code, password, card)',
               'call_to_action': 'Pushes you to act (click, update, call)',
               'sensitive_action_without_caution': 'Sensitive request with no safety warning',
               'caution_language': 'Contains a safety warning', 'notice': 'Reads like an information notice'}
ENTITY_NAME = {'SNB': 'Saudi National Bank', 'ALRAJHI': 'Al Rajhi Bank', 'RIYAD_BANK': 'Riyad Bank'}
BOX = ('background:#f6f6f4;border-radius:8px;padding:10px 14px;white-space:pre-wrap;'
       'overflow-wrap:anywhere;line-height:1.9')


def text_box(inner_html: str) -> None:
    """Show already-escaped HTML in a plain box. st.html applies no markdown, so nothing becomes a link."""
    st.html(f'<div dir="auto" style="{BOX}">{inner_html}</div>')


def visible(text: str) -> str:
    return html.escape(show_invisible(text))


def mark_visible(piece: str) -> str:
    """Make a removed or added piece visible: a space becomes ␣, a lone diacritic or tatweel gets ◌."""
    out = []
    for ch in piece:
        if ch == ' ':
            out.append('␣')
        elif unicodedata.combining(ch) or ch == '\u0640':
            out.append('◌' + ch if ch != '\u0640' else 'ـ(tatweel)')
        else:
            out.append(ch)
    return ''.join(out)


def score_bar(score: float, threshold: float) -> None:
    colour = '#d92d20' if score >= threshold else '#079455'
    st.html(f'''<div style="position:relative;height:14px;background:#ececec;border-radius:7px;margin:4px 0 2px">
      <div style="width:{100 * score:.1f}%;height:100%;background:{colour};border-radius:7px"></div>
      <div style="position:absolute;left:{100 * threshold:.0f}%;top:-4px;height:22px;border-left:2px dashed #333"></div>
    </div><div style="position:relative;height:16px;font-size:12px;color:#666">
      <span style="position:absolute;left:0">0%</span>
      <span style="position:absolute;left:{100 * threshold:.0f}%;transform:translateX(-50%)">threshold
      {100 * threshold:.0f}%</span><span style="position:absolute;right:0">100%</span></div>''')


def show_verdict(result: dict, threshold: float):
    left, right = st.columns([1, 2])
    left.metric('Smishing likelihood (E3)', f"{100 * result['e3']:.1f}%")
    if result['label']:
        right.error('**Smishing**: treat this message as a scam.')
    else:
        right.success('**Legitimate**: below the smishing threshold.')
    with right:
        score_bar(result['e3'], threshold)
    baseline_label = int(result['baseline'] >= threshold)
    word = {0: 'Legitimate', 1: 'Smishing'}
    if baseline_label != result['label']:
        st.info(f"**E3 changed the verdict.** Without normalization the model says **{word[baseline_label]}** "
                f"({100 * result['baseline']:.1f}%); after E3 repairs the hidden spaces it says "
                f"**{word[result['label']]}** ({100 * result['e3']:.1f}%).", icon='🔁')
    else:
        st.caption(f"Same verdict without normalization (baseline E1: {100 * result['baseline']:.1f}%). "
                   'Scores are model scores, not calibrated probabilities.')
    if result['label']:
        st.warning('**What to do:** do not open the link · never share a verification code, password or card '
                   'number · contact the organisation through its official app or number · report the '
                   'message to your mobile operator.', icon='🛡️')


def show_parts(text: str):
    st.subheader('Message parts')
    proof = analyze(text)
    parts = proof['components']
    spans = [s for s in parts['protected_spans'] if s['kind'] in PART_STYLE]
    pieces, last = [], 0
    for s in spans:
        label, back, fore = PART_STYLE[s['kind']]
        shown = defang(s['text']) if s['kind'] == 'url' else s['text']
        pieces.append(visible(text[last:s['start']]))
        pieces.append(f'<span style="background:{back};color:{fore};border-radius:5px;padding:1px 5px">'
                      f'{visible(shown)} <sup style="font-size:10px;opacity:.8">{label}</sup></span>')
        last = s['end']
    pieces.append(visible(text[last:]))
    text_box(''.join(pieces))
    found = sorted({PART_STYLE[s['kind']][0] for s in spans})
    st.caption('Found: ' + (', '.join(found) if found else 'no link, code, amount, phone, email or IBAN')
               + '. Links are written as hxxps://…[.]… and are never opened.')
    lines = []
    for d in proof['domains']:
        lines.append(f"🔗 `{defang(d['host'])}` " + DOMAIN_TEXT[d['status']].format(e=ENTITY_NAME.get(d['entity'], d['entity'] or '—')))
    if proof['identity']['mentioned_entities']:
        lines.append('🏦 Organisation mentioned: ' + ', '.join(ENTITY_NAME.get(e, e) for e in proof['identity']['mentioned_entities']))
    lines += ['⚠️ ' + INTENT_TEXT[k] for k, v in proof['intent'].items() if v and k != 'caution_language']
    if proof['intent'].get('caution_language'):
        lines.append('✅ ' + INTENT_TEXT['caution_language'])
    if proof['arabizi']:
        lines.append('🔤 Arabizi: ' + ', '.join(f'{w} → {a}' for w, a in proof['arabizi']))
    if lines:
        st.markdown('\n'.join(f'- {line}' for line in lines))
    st.caption('These signals explain the message; they do not change the score.')


def show_why(result: dict, models: dict):
    st.subheader('Why this score')
    words = top_words(models['E3'], result['all']['E3']['normalized'])
    if not words:
        st.caption('None of the words in this message were seen in training.')
        return
    frame = pd.DataFrame(words)
    frame['direction'] = ['toward smishing' if e > 0 else 'toward legitimate' for e in frame['effect']]
    chart = alt.Chart(frame).mark_bar().encode(
        x=alt.X('effect:Q', title='← legitimate · effect on the score · smishing →'),
        y=alt.Y('term:N', sort=None, title=None),
        color=alt.Color('direction:N', scale=alt.Scale(domain=['toward smishing', 'toward legitimate'],
                                                       range=['#d92d20', '#079455']), legend=None),
        tooltip=['term', alt.Tooltip('effect:Q', format='.2f'), 'direction'])
    st.altair_chart(chart.properties(height=34 * len(frame) + 30), width='stretch')
    st.caption('The words (and word pairs) of this message that moved the E3 model most, after normalization. '
               'Effect = how often the word appears here × the weight the model learned for it.')


def show_steps(text: str):
    st.subheader('What normalization did')
    hidden = sorted({f.code for f in inspect_sms(text)})
    if hidden:
        st.warning('Hidden or unusual characters found: ' + ', '.join(hidden) + '. They are shown as ⟨ZWSP⟩ etc.')
    st.caption('In each changed step, :red[red struck-through] text was removed and :green[green] text was added.')
    previous = None
    for number, step in enumerate(normalization_steps(text), 1):
        tag = '' if number == 1 else (' · :blue[changed]' if step['changed'] else ' · no change')
        st.markdown(f"**{number}. {step['step']}**{tag}")
        st.caption(step['explanation'])
        if number == 1:
            text_box(visible(step['text']))
        elif step['changed']:
            out = []
            for kind, piece in char_diff(previous, step['text']):
                shown = visible(piece)
                if kind == 'same':
                    out.append(shown)
                    continue
                shown = mark_visible(shown)
                style = ('background:#fde2e1;color:#b42318;text-decoration:line-through' if kind == 'removed'
                         else 'background:#d9f5e3;color:#067647')
                out.append(f'<span style="{style};border-radius:3px">{shown}</span>')
            text_box(''.join(out))
        previous = step['text']


def show_details(result: dict, manifest: dict):
    with st.expander('More details: all methods and model'):
        st.dataframe(pd.DataFrame([dict(method=m, role=ROLE[m], score=f"{100 * r['score']:.1f}%",
                                        normalized=show_invisible(r['normalized']))
                                   for m, r in result['all'].items()]), hide_index=True, width='stretch')
        fields = [f for f in analyze(result['text'])['components']['fields'] if f['kind'] != 'number']
        if fields:
            st.dataframe(pd.DataFrame([dict(part=f['kind'], text=f['text'], position=f"{f['start']}–{f['end']}")
                                       for f in fields]), hide_index=True, width='stretch')
        st.caption(f"Models: `{manifest['dataset']}` · SHA-256 `{manifest['dataset_sha256'][:12]}…` · "
                   f"rules `{manifest['rules_version']}` · {manifest['training_rows']:,} training rows")


def explain(result: dict, models: dict, manifest: dict):
    show_verdict(result, manifest['threshold'])
    show_parts(result['text'])
    show_why(result, models)
    show_steps(result['text'])
    show_details(result, manifest)


def render_check(models, manifest):
    threshold = manifest['threshold']
    text = st.text_area('Paste an SMS', key='sms', height=110, max_chars=MAX_CHARS)
    with st.expander('No message at hand? Try an example'):
        st.selectbox('Example', list(EXAMPLES), key='example', on_change=use_example,
                     label_visibility='collapsed')
    upload = st.file_uploader(f'…or upload a file of messages (.txt: one per line · .csv: a "text" column · '
                              f'up to {MAX_MESSAGES:,})', type=['txt', 'csv'])
    if st.button('Check', type='primary'):
        try:
            if upload is not None:
                messages, skipped = read_messages(upload.name, upload.getvalue())
            else:
                messages, skipped = [validate_sms(text)], []
            st.session_state['results'] = dict(rows=[score_text(m, models) for m in messages], skipped=skipped)
        except ValueError as error:
            st.error(str(error))
            st.session_state.pop('results', None)
        except Exception:  # noqa: BLE001
            st.error('The check failed. Retrain the models from trusted local data and try again.')
            st.session_state.pop('results', None)

    results = st.session_state.get('results')
    if not results:
        return
    rows = results['rows']
    if len(rows) == 1:
        explain(rows[0], models, manifest)
        return

    for r in rows:
        r['changed'] = int(r['baseline'] >= threshold) != r['label']
    flagged, changed = sum(r['label'] for r in rows), sum(r['changed'] for r in rows)
    a, b = st.columns(2)
    a.metric('Messages flagged as smishing', f'{flagged} of {len(rows)}')
    b.metric('Verdicts changed by E3', f'{changed} of {len(rows)}')
    only_changed = st.toggle('Show only messages where E3 changed the verdict', value=False, disabled=not changed)
    shown = [(i, r) for i, r in enumerate(rows, 1) if r['changed'] or not only_changed]
    table = pd.DataFrame([dict(number=i, message=show_invisible(r['text'])[:90], smishing=100 * r['e3'],
                               verdict='Smishing' if r['label'] else 'Legitimate', baseline=100 * r['baseline'],
                               changed='🔁 yes' if r['changed'] else '')
                          for i, r in shown])
    st.dataframe(table, hide_index=True, width='stretch', column_config={
        'number': st.column_config.NumberColumn('#', width='small'),
        'message': st.column_config.TextColumn('Message', width='large'),
        'verdict': st.column_config.TextColumn('Verdict', width='small'),
        'smishing': st.column_config.ProgressColumn('Smishing likelihood (E3)', format='%.1f%%',
                                                    min_value=0, max_value=100),
        'baseline': st.column_config.NumberColumn('Baseline E1', format='%.1f%%'),
        'changed': st.column_config.TextColumn('E3 changed verdict', width='small')})
    download = pd.DataFrame([dict(message=r['text'], smishing_e3=round(r['e3'], 4), verdict_e3=r['label'],
                                  baseline_e1=round(r['baseline'], 4), e3_changed_verdict=int(r['changed']))
                             for r in rows])
    st.download_button('Download results (CSV)', download.to_csv(index=False).encode('utf-8-sig'),
                       'smishing_results.csv', 'text/csv')
    if results['skipped']:
        with st.expander(f"{len(results['skipped'])} lines skipped"):
            st.write('\n'.join(f'- {note}' for note in results['skipped']))
    choice = st.selectbox('Explain message #', [i for i, _ in shown])
    st.divider()
    explain(rows[choice - 1], models, manifest)


# ------------------------------------------------------------------ tab 2
def render_results():
    dataset = st.selectbox('Dataset', list(DATASETS))
    folder = DATASETS[dataset]
    try:
        summary = pd.read_csv(folder / 'summary.csv').set_index(['method', 'condition'])
        diffs = pd.read_csv(folder / 'differences.csv').set_index(['condition', 'comparison', 'metric'])
        per_seed = pd.read_csv(folder / 'per_seed.csv')
    except OSError:
        st.info(f'No pilot evidence in {folder.relative_to(ROOT)}. Run src/repeated_pilot.py first.')
        return
    available = [c for c in SCENARIOS if ('E3', c) in summary.index]
    condition = st.selectbox('Test scenario', available, format_func=lambda c: SCENARIOS[c][0],
                             index=available.index('Every word split'))
    st.caption(SCENARIOS[condition][1] + ' Results are averages over five different train/test splits.')

    def value(method, metric):
        return 100 * summary.at[(method, condition), f'{metric}_mean']

    left, right = st.columns(2)
    for column, metric, title in ((left, 'recall', 'Catches smishing (recall)'),
                                  (right, 'fpr', 'False alarms on legitimate messages')):
        column.markdown(f'**{title}**')
        a, b = column.columns(2)
        a.metric('Baseline E1', f"{value('E1', metric):.1f}%")
        b.metric('Proposed E3', f"{value('E3', metric):.1f}%", f"{value('E3', metric) - value('E1', metric):+.1f} points",
                 delta_color='inverse' if metric == 'fpr' else 'normal')

    findings = []
    for metric, noun in (('recall', 'smishing caught'), ('fpr', 'false alarms')):
        d = diffs.loc[(condition, 'E3 - E1', metric)]
        if d.ci_low_pp <= 0 <= d.ci_high_pp:
            continue  # the interval includes zero: no clear difference
        up = d.ci_low_pp > 0
        good = up if metric == 'recall' else not up
        findings.append(f"{'✅' if good else '⚠️'} E3: {abs(d.difference_pp):.1f} points {'more' if up else 'fewer'} "
                        f"{noun} than the baseline (95% interval {d.ci_low_pp:.1f} to {d.ci_high_pp:.1f}).")
    for line in findings or ['No clear difference between E3 and the baseline in this scenario.']:
        st.markdown(line)

    st.markdown('**Catches smishing, every scenario**')
    chart_rows = pd.DataFrame([dict(scenario=SHORT[c], method=name, recall=100 * summary.at[(m, c), 'recall_mean'])
                               for c in available for m, name in (('E1', 'Baseline E1'), ('E3', 'Proposed E3'))])
    st.altair_chart(alt.Chart(chart_rows).mark_bar().encode(
        y=alt.Y('scenario:N', sort=[SHORT[c] for c in available], title=None),
        yOffset=alt.YOffset('method:N'),
        x=alt.X('recall:Q', title='% of smishing messages caught', scale=alt.Scale(domain=[0, 100])),
        color=alt.Color('method:N', scale=alt.Scale(range=['#9e9e9e', '#1f6feb']), legend=alt.Legend(title=None,
                                                                                                    orient='top')),
        tooltip=['scenario', 'method', alt.Tooltip('recall:Q', format='.1f')]).properties(height=320),
        width='stretch')

    with st.expander('Full details: every method, intervals and confusion counts'):
        rows = summary.xs(condition, level='condition')
        st.dataframe(pd.DataFrame({
            'Role': [ROLE.get(m, m) for m in rows.index],
            'Accuracy': [f"{100 * rows.at[m, 'accuracy_mean']:.2f}% ± {100 * rows.at[m, 'accuracy_std']:.2f}" for m in rows.index],
            'Recall': [f"{100 * rows.at[m, 'recall_mean']:.2f}% ± {100 * rows.at[m, 'recall_std']:.2f}" for m in rows.index],
            'False-positive rate': [f"{100 * rows.at[m, 'fpr_mean']:.2f}% ± {100 * rows.at[m, 'fpr_std']:.2f}" for m in rows.index],
        }, index=rows.index), width='stretch')
        d = diffs.xs(condition, level='condition').reset_index()
        st.dataframe(d.assign(interval=d.apply(lambda r: f'[{r.ci_low_pp:.2f}, {r.ci_high_pp:.2f}]', axis=1),
                              difference_pp=d.difference_pp.round(2))[['comparison', 'metric', 'difference_pp', 'interval']],
                     hide_index=True, width='stretch')
        st.dataframe(per_seed[per_seed.condition == condition].groupby('method', sort=False)[['tn', 'fp', 'fn', 'tp']]
                     .sum().rename(columns=str.upper), width='stretch')
        a, b = st.columns(2)
        a.download_button('Download summary.csv', (folder / 'summary.csv').read_bytes(), 'summary.csv', 'text/csv')
        b.download_button('Download differences.csv', (folder / 'differences.csv').read_bytes(),
                          'differences.csv', 'text/csv')


st.title('Arabic-English smishing check')
st.caption('Research prototype. The app never opens links and cannot verify senders; never open a link from a '
           'suspicious SMS.')
check_tab, results_tab = st.tabs(['Check messages', 'Pilot results'])
with check_tab:
    trained, info = load_trained_models()
    if trained is not None:
        render_check(trained, info)
with results_tab:
    render_results()
