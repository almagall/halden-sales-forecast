"""Baseline and challenger models, calibration and evaluation metrics."""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .config import CLASSES

CALIBRATION_WEEKS = 13  # most recent quarter of training snapshots is held back to calibrate


def make_model(kind: str):
    if kind == "logistic":
        return Pipeline([("scale", StandardScaler()), ("model", LogisticRegression(C=0.5, max_iter=3000))])
    if kind == "lightgbm":
        return LGBMClassifier(
            objective="multiclass",
            n_estimators=350,
            learning_rate=0.03,
            num_leaves=15,
            min_child_samples=60,
            subsample=0.8,
            subsample_freq=1,
            colsample_bytree=0.8,
            reg_lambda=1.0,
            random_state=7,
            verbose=-1,
        )
    raise ValueError(kind)


def _fit(kind: str, x: pd.DataFrame, y: np.ndarray, w: np.ndarray):
    model = make_model(kind)
    if kind == "logistic":
        return model.fit(x, y, model__sample_weight=w)
    return model.fit(x, y, sample_weight=w)


def fit_calibrated(kind: str, x: pd.DataFrame, y: np.ndarray, weeks: pd.Series, w: np.ndarray | None = None):
    """Fit on older weeks, then calibrate probabilities on the most recent weeks (time-ordered, no shuffling)."""
    w = np.ones(len(y)) if w is None else w
    weeks = pd.Series(np.asarray(weeks))
    split = weeks.max() - pd.Timedelta(weeks=CALIBRATION_WEEKS)
    fit_rows = (weeks <= split).to_numpy()
    if fit_rows.mean() < 0.5 or len(np.unique(y[~fit_rows])) < len(CLASSES):
        fit_rows = np.ones(len(y), bool)  # too little history to hold out: calibrate in-sample
    base = _fit(kind, x[fit_rows], y[fit_rows], w[fit_rows])
    cal_rows = ~fit_rows if (~fit_rows).any() else fit_rows
    model = CalibratedClassifierCV(FrozenEstimator(base), method="sigmoid")
    with warnings.catch_warnings():
        # the frozen model is already fitted; weights are meant for the calibration step only
        warnings.filterwarnings("ignore", message="Since FrozenEstimator does not appear to accept sample_weight")
        model.fit(x[cal_rows], y[cal_rows], sample_weight=w[cal_rows])
    model.feature_names_ = list(x.columns)
    model.kind_ = kind
    return model


def base_estimator(model: CalibratedClassifierCV):
    return model.calibrated_classifiers_[0].estimator.estimator


def predict(model, x: pd.DataFrame) -> pd.DataFrame:
    p = model.predict_proba(x[model.feature_names_])
    return pd.DataFrame(p, columns=CLASSES, index=x.index)


# ---------------------------------------------------------------- metrics
def expected_calibration_error(y_true: np.ndarray, p: np.ndarray, bins: int = 10) -> float:
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
    err = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            err += m.mean() * abs(p[m].mean() - y_true[m].mean())
    return float(err)


def metrics(y: np.ndarray, probs: pd.DataFrame) -> dict:
    """y holds class indices (nan allowed for won_later/lost still unknown when won_this_quarter is known)."""
    p = probs[CLASSES].to_numpy()
    this_q = (y == 0).astype(float)
    p_this = p[:, 0]
    out = {
        "auc_won_this_quarter": float(roc_auc_score(this_q, p_this)),
        "brier_won_this_quarter": float(np.mean((p_this - this_q) ** 2)),
        "ece_won_this_quarter": expected_calibration_error(this_q, p_this),
        "rows": len(y),
    }
    full = ~np.isnan(y.astype(float))
    if full.any():
        yi = y[full].astype(int)
        onehot = np.eye(len(CLASSES))[yi]
        out["brier"] = float(np.mean(np.sum((p[full] - onehot) ** 2, axis=1)))
        out["log_loss"] = float(log_loss(yi, p[full], labels=list(range(len(CLASSES)))))
        won = (yi < 2).astype(float)
        out["auc_won_ever"] = float(roc_auc_score(won, p[full, 0] + p[full, 1]))
    return out
