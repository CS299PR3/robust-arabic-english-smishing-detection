import json
from pathlib import Path
import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, precision_recall_fscore_support

ROOT = Path(__file__).resolve().parent.parent
model_path = ROOT / "models/balanced_model.joblib"
if not model_path.is_file():
    raise SystemExit("Run python src/baseline.py first.")
# Load only the trusted model produced locally by baseline.py.
model = joblib.load(model_path)
controls = pd.read_csv(ROOT / "tests/multilingual_controls.csv")
assert len(controls) == 14 and set(controls["label"]) == {0, 1}
assert controls["test_id"].is_unique
assert controls.groupby(["pattern", "label"]).size().eq(1).all()
controls["prediction"] = model.predict(controls["text"])
controls["phishing_score"] = model.predict_proba(controls["text"])[:, 1]
controls["correct"] = controls["label"] == controls["prediction"]
controls["result"] = controls["correct"].map({True: "PASS", False: "FAIL"})
cols = ["test_id", "pattern", "label", "prediction", "phishing_score", "result"]
print("=== MULTILINGUAL CONTROLLED TESTS ===")
print(controls[cols].to_string(index=False))
print(classification_report(controls["label"], controls["prediction"], labels=[0, 1],
                            target_names=["Legitimate", "Phishing"], zero_division=0))
cm = confusion_matrix(controls["label"], controls["prediction"], labels=[0, 1])
print("Confusion matrix:", cm)
p, recall, f1, _ = precision_recall_fscore_support(controls["label"], controls["prediction"], average="binary", zero_division=0)
tn, fp, fn, tp = cm.ravel()
metrics = {"rows": len(controls), "accuracy": accuracy_score(controls["label"], controls["prediction"]),
           "phishing_precision": p, "phishing_recall": recall, "phishing_f1": f1,
           "confusion_matrix": cm.tolist(), "fpr": float(fp / (fp + tn)), "fnr": float(fn / (fn + tp)),
           "passed": int(controls["correct"].sum()), "failed": int((~controls["correct"]).sum()),
           "accuracy_by_pattern": controls.groupby("pattern")["correct"].mean().to_dict(),
           "note": "Synthetic controlled scenarios; not independent real-world SMS."}
print("Accuracy:", metrics["accuracy"])
print("Phishing recall:", recall)
print("Accuracy by pattern:")
print(controls.groupby("pattern")["correct"].mean() * 100)
out = ROOT / "results"
out.mkdir(exist_ok=True)
controls[cols].to_csv(out / "multilingual_controls_results.csv", index=False, encoding="utf-8-sig")
(out / "controls_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
