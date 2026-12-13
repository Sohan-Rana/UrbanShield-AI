"""Inequality metrics for accessibility outcomes."""
from __future__ import annotations

import numpy as np
import pandas as pd


def gini(values, weights=None) -> float:
    """(Population-)weighted Gini coefficient of a non-negative variable."""
    x = np.asarray(values, dtype=float)
    w = np.ones_like(x) if weights is None else np.asarray(weights, dtype=float)
    mask = np.isfinite(x) & (w > 0)
    x, w = x[mask], w[mask]
    if x.sum() == 0 or len(x) == 0:
        return 0.0
    order = np.argsort(x)
    x, w = x[order], w[order]
    cw = np.cumsum(w) / w.sum()
    cxw = np.cumsum(x * w) / (x * w).sum()
    cw = np.r_[0, cw]
    cxw = np.r_[0, cxw]
    area = np.sum((cw[1:] - cw[:-1]) * (cxw[1:] + cxw[:-1]) / 2)
    return float(1 - 2 * area)


def concentration_index(outcome, rank_var, weights=None) -> float:
    """Concentration index of ``outcome`` ranked by ``rank_var``.

    Ranked by *deprivation* ascending: a positive value means the burden is
    concentrated among more deprived cells.
    """
    y = np.asarray(outcome, dtype=float)
    r = np.asarray(rank_var, dtype=float)
    w = np.ones_like(y) if weights is None else np.asarray(weights, dtype=float)
    mask = np.isfinite(y) & np.isfinite(r) & (w > 0)
    y, r, w = y[mask], r[mask], w[mask]
    if y.sum() == 0:
        return 0.0
    order = np.argsort(r)
    y, w = y[order], w[order]
    wn = w / w.sum()
    frac_rank = np.cumsum(wn) - wn / 2
    mu = np.sum(wn * y)
    return float(2 * np.sum(wn * (y - mu) * (frac_rank - 0.5)) / mu)


def group_comparison(df: pd.DataFrame, outcome: str, group_var: str, weight: str = "population",
                     n_groups: int = 5) -> pd.DataFrame:
    """Population-weighted mean outcome by quantile group (e.g. deprivation quintile)."""
    d = df[[outcome, group_var, weight]].dropna().copy()
    d["group"] = pd.qcut(d[group_var].rank(method="first"), n_groups, labels=[f"Q{i+1}" for i in range(n_groups)])
    g = d.groupby("group", observed=True).apply(
        lambda s: pd.Series({
            "population": s[weight].sum(),
            f"mean_{outcome}": np.average(s[outcome], weights=s[weight]) if s[weight].sum() > 0 else np.nan,
        }),
        include_groups=False,
    )
    return g.reset_index()
