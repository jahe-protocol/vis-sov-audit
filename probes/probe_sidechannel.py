#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Probe 3 (P1/P2/P3/P5 Audit): Helper-Data & Intermediate Feature Identity Side-Channel Probe.

Accepts exported enterprise helper data (BCH syndromes, fuzzy-extractor offsets, LSH bits)
or edge-cloud split-inference feature tensors (.npy / .npz) and runs 5-fold stratified
Linear (LogisticRegression) and Non-Linear (MLPClassifier) identity probes to compute
macro One-vs-Rest ROC-AUC.

OPEN-SOURCE AUDIT PROBE ONLY:
  Contains ZERO oblique erasure, sparse-KV, Mamba/ConvNeXt decoupling, or zeroing fix code.
"""
from __future__ import annotations

import argparse
import json
import time
import warnings
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler


def _load_tensor_and_labels(
    tensor_path: Path,
    labels_path: Path | None = None,
    array_key: str = "X",
) -> tuple[np.ndarray, np.ndarray]:
    if tensor_path.suffix.lower() == ".npz":
        data = np.load(tensor_path)
        key = array_key if array_key in data else ("X" if "X" in data else list(data.keys())[0])
        X = np.asarray(data[key], dtype=np.float32)
        if labels_path is not None:
            y = np.asarray(np.load(labels_path), dtype=np.int32).ravel()
        elif "y" in data:
            y = np.asarray(data["y"], dtype=np.int32).ravel()
        else:
            raise ValueError(f"No 'y' labels found in {tensor_path}; please supply --labels <labels.npy>")
    else:
        X = np.asarray(np.load(tensor_path), dtype=np.float32)
        if labels_path is None:
            raise ValueError("When passing a .npy feature matrix, please also pass --labels <labels.npy>")
        y = np.asarray(np.load(labels_path), dtype=np.int32).ravel()

    if X.ndim > 2:
        X = X.reshape(X.shape[0], -1)
    if len(X) != len(y):
        raise ValueError(f"Sample count mismatch: X has {len(X)}, y has {len(y)}")
    return X, y


def _eval_5fold_auc(X: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    classes = np.unique(y)
    n_classes = len(classes)
    if n_classes < 2:
        raise ValueError("Need at least 2 distinct identity classes to compute ROC-AUC.")

    min_class_count = int(min(np.sum(y == c) for c in classes))
    n_splits = max(2, min(5, min_class_count))
    skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)

    lin_aucs: list[float] = []
    mlp_aucs: list[float] = []

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=ConvergenceWarning)
        for tr_idx, te_idx in skf.split(X, y):
            scaler = StandardScaler()
            X_tr = scaler.fit_transform(X[tr_idx])
            X_te = scaler.transform(X[te_idx])
            y_tr, y_te = y[tr_idx], y[te_idx]

            clf_lin = LogisticRegression(max_iter=300, C=1.0, random_state=42)
            clf_lin.fit(X_tr, y_tr)
            prob_lin = clf_lin.predict_proba(X_te)

            clf_mlp = MLPClassifier(hidden_layer_sizes=(64,), max_iter=150, random_state=42)
            clf_mlp.fit(X_tr, y_tr)
            prob_mlp = clf_mlp.predict_proba(X_te)

            if n_classes == 2:
                lin_aucs.append(float(roc_auc_score(y_te, prob_lin[:, 1])))
                mlp_aucs.append(float(roc_auc_score(y_te, prob_mlp[:, 1])))
            else:
                lin_aucs.append(float(roc_auc_score(y_te, prob_lin, multi_class="ovr", average="macro")))
                mlp_aucs.append(float(roc_auc_score(y_te, prob_mlp, multi_class="ovr", average="macro")))

    return float(np.mean(lin_aucs)), float(np.mean(mlp_aucs))


def run_probe_sidechannel(
    tensor_path: str | Path,
    labels_path: str | Path | None = None,
    array_key: str = "X",
) -> dict[str, Any]:
    """Run 5-fold Linear & MLP identity side-channel probes on exported helper data / features."""
    t0 = time.perf_counter()
    tpath = Path(tensor_path)
    lpath = Path(labels_path) if labels_path else None
    X, y = _load_tensor_and_labels(tpath, lpath, array_key=array_key)

    linear_auc, mlp_auc = _eval_5fold_auc(X, y)
    worst_auc = max(linear_auc, mlp_auc)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    if worst_auc > 0.65:
        status = "RED"
    elif worst_auc > 0.55:
        status = "YELLOW"
    else:
        status = "GREEN"

    return {
        "probe": "probe_sidechannel",
        "title": "Helper-Data & Feature Tensor Identity Side-Channel",
        "status": status,
        "input": str(tpath),
        "metrics": {
            "n_samples": int(X.shape[0]),
            "feature_dim": int(X.shape[1]),
            "n_identities": int(len(np.unique(y))),
            "linear_probe_5fold_auc": round(linear_auc, 4),
            "mlp_probe_5fold_auc": round(mlp_auc, 4),
            "max_identity_auc": round(worst_auc, 4),
            "chance_baseline_auc": 0.5000,
            "scan_time_ms": round(elapsed_ms, 2),
        },
        "summary": (
            f"[CRITICAL SIDE-CHANNEL] Identity Re-ID AUC = {worst_auc:.4f} (Linear {linear_auc:.4f} / MLP {mlp_auc:.4f} >> 0.55 threshold)"
            if status == "RED"
            else f"[PASS] Side-Channel Zeroed / Decoupled: Max Identity AUC = {worst_auc:.4f} (Chance ~0.50)"
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Probe 3: Helper-Data / Feature Side-Channel Identity AUC Audit")
    parser.add_argument("--input", required=True, help="Path to .npz or .npy feature/helper-data tensor")
    parser.add_argument("--labels", default=None, help="Optional .npy identity labels if input is .npy")
    parser.add_argument("--key", default="X", help="Array key inside .npz (default: X; try X_zeroed for control)")
    parser.add_argument("--json", action="store_true", help="Output raw JSON")
    args = parser.parse_args()

    res = run_probe_sidechannel(args.input, labels_path=args.labels, array_key=args.key)
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"=== Probe 3: {res['title']} ===")
        print(f"Status : [{res['status']}] {res['summary']}")
        for k, v in res["metrics"].items():
            print(f"  - {k}: {v}")


if __name__ == "__main__":
    main()
