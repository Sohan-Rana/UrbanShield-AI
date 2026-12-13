"""Model training with spatial cross-validation and SHAP explanations."""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupKFold, StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def make_models(seed: int = 42, names: list[str] | None = None) -> dict:
    from xgboost import XGBClassifier

    models = {
        "logistic_regression": make_pipeline(
            StandardScaler(), LogisticRegression(max_iter=2000, class_weight="balanced")
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=300, min_samples_leaf=3, class_weight="balanced", random_state=seed, n_jobs=-1
        ),
        "xgboost": XGBClassifier(
            n_estimators=300, max_depth=4, learning_rate=0.05, subsample=0.8,
            colsample_bytree=0.8, eval_metric="logloss", random_state=seed, n_jobs=2,
        ),
    }
    if names:
        models = {k: v for k, v in models.items() if k in names}
    return models


def _scores(y_true, prob, thr=0.5) -> dict:
    pred = (prob >= thr).astype(int)
    out = {
        "f1": f1_score(y_true, pred, zero_division=0),
        "precision": precision_score(y_true, pred, zero_division=0),
        "recall": recall_score(y_true, pred, zero_division=0),
    }
    if len(np.unique(y_true)) == 2:
        out["roc_auc"] = roc_auc_score(y_true, prob)
        out["pr_auc"] = average_precision_score(y_true, prob)
    else:
        out["roc_auc"] = np.nan
        out["pr_auc"] = np.nan
    return out


def spatial_cv_evaluate(
    X: pd.DataFrame,
    y: pd.Series,
    groups: np.ndarray,
    models: dict,
    n_folds: int = 5,
    seed: int = 42,
) -> pd.DataFrame:
    """Compare models under spatial block CV and (for reference) random CV.

    Random CV usually looks better because neighbouring cells leak
    information; reporting both makes that optimism visible.
    """
    rows = []
    splitters = {
        "spatial_block": GroupKFold(n_splits=n_folds),
        "random": StratifiedKFold(n_splits=n_folds, shuffle=True, random_state=seed),
    }
    for cv_name, splitter in splitters.items():
        split_iter = splitter.split(X, y, groups) if cv_name == "spatial_block" else splitter.split(X, y)
        for fold, (tr, te) in enumerate(split_iter):
            if len(np.unique(y.iloc[tr])) < 2:
                continue
            for name, model in models.items():
                m = clone(model)
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    m.fit(X.iloc[tr], y.iloc[tr])
                prob = m.predict_proba(X.iloc[te])[:, 1]
                s = _scores(y.iloc[te].values, prob)
                rows.append({"cv": cv_name, "fold": fold, "model": name, **s})
    return pd.DataFrame(rows)


def summarise_cv(cv_df: pd.DataFrame) -> pd.DataFrame:
    metrics = ["roc_auc", "pr_auc", "f1", "precision", "recall"]
    agg = cv_df.groupby(["cv", "model"])[metrics].agg(["mean", "std"])
    agg.columns = [f"{m}_{s}" for m, s in agg.columns]
    return agg.reset_index()


def fit_final_model(X: pd.DataFrame, y: pd.Series, model):
    m = clone(model)
    m.fit(X, y)
    return m


def shap_importance(model, X: pd.DataFrame, max_samples: int = 1000, seed: int = 42):
    """Mean |SHAP| per feature and the raw SHAP matrix (positive class)."""
    import shap

    Xs = X.sample(min(max_samples, len(X)), random_state=seed)
    est = model
    if hasattr(model, "steps"):  # pipeline -> linear explainer on scaled data
        scaler, est = model.steps[0][1], model.steps[-1][1]
        Xt = pd.DataFrame(scaler.transform(Xs), columns=Xs.columns, index=Xs.index)
        explainer = shap.LinearExplainer(est, Xt)
        values = explainer.shap_values(Xt)
    else:
        explainer = shap.TreeExplainer(est)
        values = explainer.shap_values(Xs)
    values = np.asarray(values)
    if values.ndim == 3:  # (n, features, classes) for some sklearn versions
        values = values[..., 1]
    if isinstance(values, list):
        values = values[1]
    imp = pd.DataFrame({"feature": Xs.columns, "mean_abs_shap": np.abs(values).mean(axis=0)})
    imp = imp.sort_values("mean_abs_shap", ascending=False).reset_index(drop=True)
    return imp, values, Xs
