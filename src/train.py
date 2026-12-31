"""Train EdgeGuard v2: heavy gradient-boosting model exported to ESP32 C.

Dataset: AI4I 2020 Predictive Maintenance Dataset, UCI Machine Learning
Repository (DOI 10.24432/C5HS5C), licensed CC BY 4.0.
Honest note: AI4I 2020 is a SYNTHETIC public benchmark that reflects real
industrial predictive-maintenance data; it is not logged data from a real
machine. It is used here because real fault data is rarely published.
Retrain on logged sensor data before trusting alerts in the field.

The five failure-mode columns (TWF, HDF, PWF, OSF, RNF) are excluded from
the features because they encode the answer (target leakage).

Copyright (c) 2026 Muhammad Talha - EG-MT-2026-001
"""
import hashlib
import io
import json
import time
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import (ExtraTreesClassifier,
                              HistGradientBoostingClassifier,
                              RandomForestClassifier)
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent.parent
DATA_URL = ("https://archive.ics.uci.edu/static/public/601/"
            "ai4i+2020+predictive+maintenance+dataset.zip")
FEATURES = ["air_temp_k", "process_temp_k", "temp_diff_k", "rpm",
            "torque_nm", "tool_wear_min", "power_w", "type_l", "type_m",
            "wear_x_torque"]


def load_data():
    cache = ROOT / "data" / "ai4i2020.csv"
    if not cache.exists():
        cache.parent.mkdir(exist_ok=True)
        print(f"Downloading dataset from {DATA_URL}")
        blob = urllib.request.urlopen(DATA_URL, timeout=60).read()
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            cache.write_bytes(z.read("ai4i2020.csv"))
    df = pd.read_csv(cache, encoding="utf-8-sig")
    sha = hashlib.sha256(cache.read_bytes()).hexdigest()
    return df, sha


def make_features(df):
    X = pd.DataFrame(index=df.index)
    X["air_temp_k"] = df["Air temperature [K]"]
    X["process_temp_k"] = df["Process temperature [K]"]
    X["temp_diff_k"] = X["process_temp_k"] - X["air_temp_k"]
    X["rpm"] = df["Rotational speed [rpm]"]
    X["torque_nm"] = df["Torque [Nm]"]
    X["tool_wear_min"] = df["Tool wear [min]"]
    X["power_w"] = X["torque_nm"] * X["rpm"] * 2 * np.pi / 60.0
    X["type_l"] = (df["Type"] == "L").astype(int)
    X["type_m"] = (df["Type"] == "M").astype(int)
    X["wear_x_torque"] = X["tool_wear_min"] * X["torque_nm"]
    return X[FEATURES]


def metrics(y, p):
    pred = (p >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred).ravel()
    return {
        "accuracy": round(float(accuracy_score(y, pred)), 4),
        "precision": round(float(precision_score(y, pred)), 4),
        "recall": round(float(recall_score(y, pred)), 4),
        "f1": round(float(f1_score(y, pred)), 4),
        "roc_auc": round(float(roc_auc_score(y, p)), 4),
        "confusion": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        "test_samples": int(len(y)),
        "test_failures": int(y.sum()),
    }


def export_c(model, path):
    """Export HistGradientBoosting trees as compact static C arrays."""
    feats, thresh, left, right, value, starts = [], [], [], [], [], []
    offset = 0
    for pred_list in model._predictors:
        nodes = pred_list[0].nodes
        starts.append(offset)
        for nd in nodes:
            feats.append(int(nd["feature_idx"]) if not nd["is_leaf"] else -1)
            thresh.append(float(nd["num_threshold"]))
            left.append(int(nd["left"]))
            right.append(int(nd["right"]))
            value.append(float(nd["value"]))
        offset += len(nodes)
    baseline = float(np.ravel(model._baseline_prediction)[0])

    def arr(name, typ, vals, fmt):
        body = ",".join(fmt.format(v) for v in vals)
        return f"static const {typ} {name}[{len(vals)}] = {{{body}}};\n"

    header = (
        "// EdgeGuard v2 model header - written by src/train.py, do not edit by hand.\n"
        "// HistGradientBoosting, 500 trees. Dataset: UCI AI4I 2020 (CC BY 4.0),\n"
        "// a synthetic public benchmark reflecting real industrial data.\n"
        "// Copyright (c) 2026 Muhammad Talha - EG-MT-2026-001\n#pragma once\n"
        "#include <stdint.h>\n\n"
        f"#define EG_TREES {len(starts)}\n#define EG_NODES {offset}\n"
        f"static const float EG_BASELINE = {baseline:.8f}f;\n"
        "static const float EG_THRESHOLD = 0.5f;\n"
        + arr("EG_TREE_START", "uint32_t", starts, "{}")
        + arr("EG_FEATURE", "int8_t", feats, "{}")
        + arr("EG_THRESHOLD_V", "float", thresh, "{:.6f}f")
        + arr("EG_LEFT", "uint16_t", left, "{}")
        + arr("EG_RIGHT", "uint16_t", right, "{}")
        + arr("EG_VALUE", "float", value, "{:.6f}f")
        + """
// Feature order: air_temp_k, process_temp_k, temp_diff_k, rpm, torque_nm,
// tool_wear_min, power_w, type_l, type_m, wear_x_torque.
// Returns machine-failure probability 0..1 for one sensor reading.
static inline float edgeguard_predict(const float x[10]) {
  float raw = EG_BASELINE;
  for (int t = 0; t < EG_TREES; t++) {
    uint32_t base = EG_TREE_START[t];
    uint32_t i = 0;
    while (EG_FEATURE[base + i] >= 0) {
      i = (x[EG_FEATURE[base + i]] <= EG_THRESHOLD_V[base + i])
              ? EG_LEFT[base + i] : EG_RIGHT[base + i];
    }
    raw += EG_VALUE[base + i];
  }
  return 1.0f / (1.0f + expf(-raw));
}
""")
    path.write_text(header)
    return {"trees": len(starts), "nodes": offset,
            "header_bytes": len(header.encode()),
            "flash_estimate_bytes": offset * (1 + 4 + 2 + 2 + 4) + len(starts) * 4}


def main():
    df, sha = load_data()
    X, y = make_features(df), df["Machine failure"].astype(int)
    Xtr, Xte, ytr, yte = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=42)
    print(f"rows={len(df)} failures={int(y.sum())} ({y.mean():.2%}) sha256={sha[:16]}...")

    candidates = {
        "hist_gradient_boosting": HistGradientBoostingClassifier(
            max_iter=500, learning_rate=0.05, class_weight="balanced",
            random_state=42),
        "random_forest_300": RandomForestClassifier(
            300, class_weight="balanced_subsample", n_jobs=-1, random_state=42),
        "extra_trees_300": ExtraTreesClassifier(
            300, class_weight="balanced", n_jobs=-1, random_state=42),
        "mlp_128_64": make_pipeline(
            StandardScaler(), MLPClassifier((128, 64), max_iter=500,
                                            random_state=42)),
    }
    cv = StratifiedKFold(5, shuffle=True, random_state=42)
    report = {}
    for name, model in candidates.items():
        scores = cross_validate(
            model, Xtr, ytr, cv=cv,
            scoring=["accuracy", "precision", "recall", "f1", "roc_auc"])
        model.fit(Xtr, ytr)
        report[name] = {
            "cv_f1_mean": round(float(scores["test_f1"].mean()), 4),
            "cv_f1_std": round(float(scores["test_f1"].std()), 4),
            "cv_accuracy_mean": round(float(scores["test_accuracy"].mean()), 4),
            "test": metrics(yte, model.predict_proba(Xte)[:, 1]),
        }
        print(name, json.dumps(report[name]))

    best_name = max(report, key=lambda k: report[k]["cv_f1_mean"])
    best = candidates[best_name]
    assert best_name == "hist_gradient_boosting", "C exporter expects HistGB"
    size = export_c(best, ROOT / "firmware" / "edgeguard_esp32" / "model.h")

    # Host-side latency of the exact tree traversal the ESP32 runs.
    rows = Xte.values[:200]
    t0 = time.perf_counter()
    for r in rows:
        raw = float(np.ravel(best._baseline_prediction)[0])
        for pred_list in best._predictors:
            nodes, i = pred_list[0].nodes, 0
            while not nodes[i]["is_leaf"]:
                i = (nodes[i]["left"] if r[nodes[i]["feature_idx"]]
                     <= nodes[i]["num_threshold"] else nodes[i]["right"])
            raw += nodes[i]["value"]
    host_us = (time.perf_counter() - t0) / len(rows) * 1e6

    out = {
        "signature": "EG-MT-2026-001",
        "dataset": {
            "name": "AI4I 2020 Predictive Maintenance Dataset",
            "source": "UCI Machine Learning Repository",
            "url": "https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset",
            "doi": "10.24432/C5HS5C",
            "license": "CC BY 4.0",
            "rows": int(len(df)), "failures": int(y.sum()),
            "failure_rate": round(float(y.mean()), 4),
            "csv_sha256": sha,
            "honest_note": "Synthetic public benchmark reflecting real "
                           "industrial data; not logged real-machine data.",
        },
        "features": FEATURES,
        "split": "80/20 stratified, random_state=42; 5-fold CV on train part",
        "models_compared": report,
        "selected_model": best_name,
        "selected_test_metrics": report[best_name]["test"],
        "esp32_export": {**size, "host_traversal_us_per_reading": round(host_us, 1),
                         "note": "500 trees x ~6 comparisons; ESP32 at 240 MHz "
                                 "runs this in well under 1 ms (estimate, "
                                 "not measured on hardware)."},
    }
    (ROOT / "model.json").write_text(json.dumps(out, indent=2) + "\n")
    (ROOT / "docs" / "results.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({"selected": best_name, "test": out["selected_test_metrics"],
                      "esp32": out["esp32_export"]}, indent=2))


if __name__ == "__main__":
    main()
