"""Deterministic CPU models. Only load artifacts created by this application."""

import json
import os
import re
from difflib import SequenceMatcher
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.pipeline import make_pipeline

MODEL = Path(os.getenv("MODEL", "/tmp/navigator.joblib"))
DATA = {
    "inventory": [
        "export low stock",
        "find products with stock below",
        "list inventory under",
        "show products below",
        "download stock csv",
        "filter warehouse inventory",
        "get low stock items",
        "inventory less than",
        "export products under",
        "stock below",
        "list items under",
        "show inventory",
    ],
    "summary": [
        "read dashboard",
        "report warehouse totals",
        "show dashboard summary",
        "summarize warehouse",
        "get total units",
        "count warehouse products",
        "check dashboard",
        "show stock totals",
        "inventory overview",
        "summarize dashboard metrics",
        "read summary",
        "total units",
    ],
    "request": [
        "submit request for",
        "create restock request",
        "order more units of",
        "replenish item",
        "request units",
        "restock product",
        "fill replenishment form",
        "submit restock form",
        "order units",
        "reorder item",
        "request stock",
        "create order",
    ],
}
TEST = {
    "inventory": [
        "show items below",
        "download inventory under",
        "find low stock",
        "export stock below",
    ],
    "summary": [
        "get dashboard totals",
        "read warehouse overview",
        "show total units",
        "dashboard metrics",
    ],
    "request": ["order more", "restock item", "submit an order", "replenish product"],
}


def features(a, b):
    aliases = {
        "display": "show",
        "view": "show",
        "continue": "next",
        "forward": "next",
        "invoices": "bills",
        "create": "new",
        "lookup": "search",
    }

    def normalize(text):
        return " ".join(aliases.get(token, token) for token in text.casefold().split())

    a, b = normalize(a), normalize(b)
    x, y = set(a.split()), set(b.split())
    return [
        int(a == b),
        len(x & y) / max(1, len(x | y)),
        SequenceMatcher(None, a, b).ratio(),
        int(x <= y),
    ]


def train():
    rows = [(s, k) for k, v in DATA.items() for s in v]
    clf = make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2)), LogisticRegression(C=8, random_state=42)
    ).fit(*zip(*rows))
    names = [
        "View orders",
        "Show dashboard",
        "Create order",
        "Submit order",
        "Open inventory",
        "Apply filter",
        "Save report",
        "View inventory",
        "Export table",
        "Reset filter",
        "Next",
        "Upload attachment",
        "Search directory",
        "Download invoices",
        "Show balance",
        "Book appointment",
        "Add contact",
        "Send message",
        "Review basket",
        "Open settings",
    ]
    pairs = [
        (features(a, b), int(a == b or b == "Now " + a))
        for a in names
        for b in names + ["Now " + a]
    ]
    rank = LogisticRegression(C=15, random_state=42).fit(*zip(*pairs))
    hold = [(s, k) for k, v in TEST.items() for s in v]
    x, y = zip(*hold)
    report = classification_report(y, clf.predict(x), output_dict=True, zero_division=0)
    from sklearn.calibration import CalibratedClassifierCV
    from sklearn.metrics import log_loss
    from sklearn.preprocessing import LabelEncoder
    from xgboost import XGBClassifier

    vectorizer = clf[0]
    labels = LabelEncoder()
    tx, ty = zip(*rows)
    boosted = XGBClassifier(
        n_estimators=35, max_depth=3, n_jobs=1, random_state=42
    ).fit(vectorizer.transform(tx), labels.fit_transform(ty))
    calibrated = CalibratedClassifierCV(clf, cv=3, method="sigmoid").fit(tx, ty)
    metrics = {}
    for name, probs in [
        ("Logistic", clf.predict_proba(x)),
        ("Calibrated", calibrated.predict_proba(x)),
        ("XGBoost", boosted.predict_proba(vectorizer.transform(x))),
    ]:
        metrics[name] = {
            "accuracy": float(
                (labels.inverse_transform(probs.argmax(axis=1)) == list(y)).mean()
            ),
            "log_loss": float(log_loss(y, probs)),
        }
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    MODEL.with_suffix(".json").write_text(
        json.dumps(
            dict(
                train=len(rows),
                test=len(hold),
                pairs=len(pairs),
                metrics=metrics,
                active="Logistic",
            )
        )
    )
    joblib.dump((clf, rank), MODEL)
    joblib.dump((calibrated, boosted, labels), MODEL.with_suffix(".candidates"))
    if os.getenv("MLFLOW_TRACKING_URI"):
        import mlflow

        with mlflow.start_run():
            mlflow.log_params(dict(seed=42, train=len(rows), test=len(hold)))
            for name, values in metrics.items():
                mlflow.log_metrics({name + "_" + k: v for k, v in values.items()})
            mlflow.log_artifact(str(MODEL.with_suffix(".json")))
    print(json.dumps(report, indent=2))
    return report


def parse(text, clf):
    s = text.strip().lower()
    if not re.fullmatch(r"[a-z0-9 .,\-]+", s):
        raise ValueError("Use one English instruction without URLs.")
    sku = re.findall(r"\b[a-z]{2}-\d{3}\b", s)
    clean = re.sub(r"\b[a-z]{2}-\d{3}\b", "", s)
    nums = re.findall(r"\d+", clean)
    words = re.sub(r"\d+", "", clean)
    p = clf.predict_proba([words])[0]
    intent = (
        clf.classes_[p.argmax()].item()
        if hasattr(clf.classes_[0], "item")
        else str(clf.classes_[p.argmax()])
    )
    if max(p) < 0.53 or re.search(
        r"\b(not|never|delete|cancel|and|above|over|greater|except|don|without)\b|\d[.,]\d|-\d",
        clean,
    ):
        raise ValueError("Use one supported task from Templates.")
    plan = dict(intent=intent, confidence=round(float(max(p)), 3))
    if intent == "summary" and not nums and not sku:
        return plan
    if len(nums) != 1 or not 1 <= int(nums[0]) <= 999:
        raise ValueError("Give one whole number from 1 to 999.")
    if (
        intent == "request"
        and len(sku) == 1
        and re.search(r"order|restock|request|replenish", s)
    ):
        return dict(plan, sku=sku[0].upper(), quantity=int(nums[0]))
    if (
        intent == "inventory"
        and not sku
        and re.search(r"\b(below|under|less than)\b", s)
    ):
        return dict(plan, threshold=int(nums[0]))
    raise ValueError("Check the template wording and SKU.")


if __name__ == "__main__":
    train()
