# A5 ten-minute demo script (proposed allocation)

Before the session: prepare the merged data (`docs/a5_poc.md`), run `python src/model_store.py train`, then `python -m pytest -q` (108 passed, 2 xfailed). Run from the project root; in Command Prompt run `chcp 65001` and `set PYTHONUTF8=1` first. Never open a link from an SMS. If a live step is slow, show the saved output and say it is recorded.

Numbers below are for models trained on the merged 7-pattern provisional data (v0.6.1 default). `demo/run_demo.py` prints the pilot figures that match whichever data the models were trained on.

| Time | Presenter | Action | Expected evidence |
| --- | --- | --- | --- |
| 0:00–1:30 | Abdullah | Problem and threat model: a ZWSP inside a word splits it for the detector but not for the reader | Slide: E1–E3 definitions |
| 1:30–3:00 | Abdullah | `python demo/run_demo.py`, cases 1–2 | Case 2: E1 legitimate 0.327; E3 smishing 0.839 |
| 3:00–4:30 | Abdulaziz | `streamlit run app/streamlit_app.py`; open "Try an example" under the input, choose "Every word split by ZWSP", press **Check** | Large "Smishing likelihood (E3) 70.4%", a blue note "E3 changed the verdict" (baseline Legitimate 36.9% → Smishing 70.4%); warning "Hidden or unusual characters found: ZWSP" (8 ⟨ZWSP⟩ marks in step 1); in the six steps the ⟨ZWSP⟩ marks turn red only in step 6 (E3) |
| 4:30–5:30 | Abdulaziz | Case 3, then the app's **Pilot results** tab, scenario "Every word split" | E2+ writes 10099; E3 keeps 100 and 99 apart; the tab shows Baseline vs E3 recall and false alarms with a one-line finding |
| 5:30–7:00 | Abdulaziz | `evidence/a5_pilot_merged/summary.csv` | Every word split: recall 44.8% (E1) vs 96.0% (E3); clean accuracy unchanged |
| 7:00–8:00 | Ahmed | Honest failures: cases 4 and 5 | E3 word-boundary recall 48.0% (E1 96.1%); TC14 still missed; 19 of 35 link-free control runs caught |
| 8:00–8:30 | Ahmed | App example "Fake bank link (Al Rajhi)", see **Message parts**: link highlighted, "is not an official domain of Al Rajhi Bank", and **Why this score**: الراجحي, الرابط, update | Link host alrajhi-update.com, NOT_OFFICIAL_HOST against Al Rajhi; intent: sensitive action without caution |
| 8:30–9:30 | Ahmed | E3-L, SmishFusion as the Semester 2 direction, and the backlog | Merged data: E3-L word-boundary accuracy 95.3% and every-word recall 95.4% |
| 9:30–10:00 | Ahmed | Reproducibility: `pytest`, predictions hashes, `docs/a5_poc.md` | `99ebeb09…` (merged) and `63f15f36…` (v0.6.0) match |

Record actual elapsed time and any errors. The allocation is a proposal; it is not authorship evidence.
