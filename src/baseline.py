import pandas as pd
import re
import joblib
import time
import hashlib
import json
import platform
from pathlib import Path
import sklearn
import numpy
import scipy
from sklearn.metrics import precision_recall_fscore_support

from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    accuracy_score
)

# 1. Load dataset
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data/private/apg_seven_patterns_140rows_features.csv"
RESULTS = ROOT / "results"
MODELS = ROOT / "models"
RESULTS.mkdir(exist_ok=True)
MODELS.mkdir(exist_ok=True)
if not DATA.is_file():
    raise SystemExit("Place the authorized dataset at data/private/apg_seven_patterns_140rows_features.csv")

dataset_hash = hashlib.sha256(DATA.read_bytes()).hexdigest()
print("Dataset SHA-256:", dataset_hash)
print("Environment:", platform.platform(), "Python", platform.python_version())
df = pd.read_csv(DATA)
df.columns = df.columns.str.strip().str.lower()

# 2. Clean dataset
df["label"] = df["label"].astype("string").str.strip().str.lower()

df["label"] = df["label"].map({
    "ham": 0,
    "0": 0,
    "0.0": 0,
    "smishing": 1,
    "1": 1,
    "1.0": 1
})

df = df.dropna(subset=["label", "source_id"]).copy()
df["label"] = df["label"].astype(int)

df["text"] = df["text"].fillna("").astype(str).str.strip()
df = df[df["text"] != ""].copy()

# Remove duplicates and conflicting labels
df["key"] = df["text"].apply(
    lambda x: re.sub(r"\s+", " ", x.casefold()).strip()
)

df = df[df.groupby("key")["label"].transform("nunique") == 1]
df = df.drop_duplicates(subset=["key"])

print("Total messages:", len(df))
print("Original messages:", df["source_id"].nunique())

print("\nLabel distribution:")
print(df["label"].value_counts())

# 3. Split dataset by source_id
assert df.groupby("source_id")["label"].nunique().eq(1).all()

groups = df[["source_id", "label"]].drop_duplicates()

# Training: 10 original messages
# Holdout: 10 original messages
train, hold = train_test_split(
    groups,
    test_size=10,
    random_state=42,
    stratify=groups["label"]
)

# Validation: 4
# Testing: 6
val, test = train_test_split(
    hold,
    test_size=6,
    random_state=42,
    stratify=hold["label"]
)


train_df = df[df["source_id"].isin(train["source_id"])]
val_df = df[df["source_id"].isin(val["source_id"])]
test_df = df[df["source_id"].isin(test["source_id"])]

X_train, y_train = train_df["text"], train_df["label"]
X_val, y_val = val_df["text"], val_df["label"]
X_test, y_test = test_df["text"], test_df["label"]

# 4. Check data leakage
train_ids = set(train_df["source_id"])
val_ids = set(val_df["source_id"])
test_ids = set(test_df["source_id"])

assert not train_ids.intersection(test_ids)
assert not train_ids.intersection(val_ids)
assert not val_ids.intersection(test_ids)

assert train_ids | val_ids | test_ids == set(df["source_id"])

print("\nSource ID overlap: 0")
print("No source-level data leakage detected")

print("\nTraining messages:", len(X_train))
print("Validation messages:", len(X_val))
print("Testing messages:", len(X_test))

print("\nTraining label distribution:")
print(y_train.value_counts())

# 5. Build Balanced Logistic Regression model
model = Pipeline([
    ("tfidf", TfidfVectorizer(
        ngram_range=(1, 2),
        max_features=10000,
        lowercase=True
    )),

    ("logreg", LogisticRegression(
        max_iter=1000,
        C=1.0,
        random_state=42,
        solver="lbfgs",
        class_weight="balanced"
    ))
])

# 6. Train model
start = time.perf_counter()
model.fit(X_train, y_train)
training_time = time.perf_counter() - start

# Verify model configuration
print("\n=== MODEL CONFIGURATION ===")

print("Class Weight:",
      model.named_steps["logreg"].class_weight)

print("Max Iterations:",
      model.named_steps["logreg"].max_iter)

print("Random State:",
      model.named_steps["logreg"].random_state)

# 7. Predict
train_pred = model.predict(X_train)
val_pred = model.predict(X_val)
start = time.perf_counter()
test_pred = model.predict(X_test)
prediction_time = time.perf_counter() - start

# 8. Compare accuracy
print("\n=== MODEL ACCURACY ===")

print("Training Accuracy:",
      accuracy_score(y_train, train_pred))

print("Validation Accuracy:",
      accuracy_score(y_val, val_pred))

print("Testing Accuracy:",
      accuracy_score(y_test, test_pred))

# 9. Classification report
print("\n=== CLASSIFICATION REPORT ===")

print(classification_report(
    y_test,
    test_pred,
    labels=[0, 1],
    target_names=["Legitimate", "Phishing"],
    zero_division=0
))

# 10. Confusion matrix
cm = confusion_matrix(
    y_test,
    test_pred,
    labels=[0, 1]
)

tn, fp, fn, tp = cm.ravel()

print("\n=== CONFUSION MATRIX ===")
print(cm)

print("True Negative:", tn)
print("False Positive:", fp)
print("False Negative:", fn)
print("True Positive:", tp)

fpr = fp / (fp + tn) if fp + tn else float("nan")
fnr = fn / (fn + tp) if fn + tp else float("nan")

print("False Positive Rate:", fpr)
print("False Negative Rate:", fnr)

# 11. Evaluate each language pattern
results = test_df.copy()

results["prediction"] = test_pred
results["phishing_score"] = model.predict_proba(X_test)[:, 1]
results["correct"] = results["label"] == results["prediction"]

print("\n=== ACCURACY BY LANGUAGE PATTERN ===")

print(results.groupby("pattern")["correct"].mean() * 100)

# 12. Save results and model
results.to_csv(
    RESULTS / "balanced_test_predictions.csv",
    index=False,
    encoding="utf-8-sig"
)

model_path = MODELS / "balanced_model.joblib"
joblib.dump(model, model_path)

print("\nBalanced model and results saved successfully.")

# 13. Save reproducibility evidence (no SMS text in metrics.json)
p, recall, f1, _ = precision_recall_fscore_support(
    y_test, test_pred, average="binary", zero_division=0
)
metrics = {
    "dataset_sha256": dataset_hash,
    "rows": len(df), "sources": int(df["source_id"].nunique()),
    "class_counts": {str(k): int(v) for k, v in df["label"].value_counts().items()},
    "split_rows": {"train": len(train_df), "validation": len(val_df), "test": len(test_df)},
    "split_sources": {"train": len(train_ids), "validation": len(val_ids), "test": len(test_ids)},
    "source_overlap": 0,
    "training_accuracy": accuracy_score(y_train, train_pred),
    "validation_accuracy": accuracy_score(y_val, val_pred),
    "test_accuracy": accuracy_score(y_test, test_pred),
    "phishing_precision": p, "phishing_recall": recall, "phishing_f1": f1,
    "confusion_matrix": cm.tolist(), "fpr": float(fpr), "fnr": float(fnr),
    "accuracy_by_pattern": results.groupby("pattern")["correct"].mean().to_dict(),
    "training_seconds": training_time, "batch_prediction_seconds": prediction_time,
    "average_batch_ms_per_sms": prediction_time / len(X_test) * 1000,
    "model_size_bytes": model_path.stat().st_size,
    "environment": {"os": platform.platform(), "python": platform.python_version(),
                    "scikit-learn": sklearn.__version__, "pandas": pd.__version__,
                    "numpy": numpy.__version__, "scipy": scipy.__version__,
                    "joblib": joblib.__version__},
    "configuration": {"analyzer": "word", "ngram_range": [1, 2], "max_features": 10000,
                      "lowercase": True, "solver": "lbfgs", "C": 1.0,
                      "max_iter": 1000, "random_state": 42,
                      "class_weight": "balanced", "threshold": 0.5}
}

(RESULTS / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
pd.concat([train.assign(split="train"), val.assign(split="validation"), test.assign(split="test")]).to_csv(
    RESULTS / "source_split.csv", index=False
)
results.loc[~results["correct"]].to_csv(RESULTS / "misclassified.csv", index=False, encoding="utf-8-sig")
print("\n=== COMPUTATIONAL PERFORMANCE ===")
print(f"Training Time: {training_time:.6f} seconds")
print(f"Prediction Time: {prediction_time:.6f} seconds")
print(f"Average Time per SMS: {prediction_time / len(X_test) * 1000:.6f} ms")
print(f"Model Size: {model_path.stat().st_size / 1024:.2f} KiB")
print("Training Device: CPU")
