"""Static figures for the report and paper (matplotlib)."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .modelling.features import FEATURE_LABELS

FAC_STYLE = {"hospital": ("P", "#d62728"), "school": ("^", "#1f77b4"), "emergency": ("*", "#ff7f0e")}
LISA_COLORS = {"HH": "#d7191c", "LL": "#2c7bb6", "HL": "#fdae61", "LH": "#abd9e9",
               "ns": "#eeeeee", "excluded": "#bdbdbd"}


def _map(grid, column, ax, title, cmap="viridis", fac=None, legend_label=""):
    grid.plot(column=column, ax=ax, cmap=cmap, legend=True,
              legend_kwds={"shrink": 0.7, "label": legend_label}, missing_kwds={"color": "#dddddd"})
    if fac is not None:
        for t, (m, c) in FAC_STYLE.items():
            sub = fac[fac["type"] == t]
            if len(sub):
                ax.scatter(sub.geometry.x, sub.geometry.y, marker=m, c=c, s=55, edgecolor="k",
                           linewidth=0.5, label=t, zorder=5)
        ax.legend(loc="lower left", fontsize=7, frameon=True)
    ax.set_title(title, fontsize=10)
    ax.set_axis_off()


def make_all_figures(grid, fac, cv_sum, shap_imp, shap_vals, shap_X, interventions, fig_dir: Path,
                     synthetic: bool = True):
    fig_dir = Path(fig_dir)
    fig_dir.mkdir(parents=True, exist_ok=True)
    tag = " (synthetic demo)" if synthetic else ""
    grid = grid.copy()
    # river / permanent-water cells are not part of the analysis: show them as grey
    excluded = grid["vuln_prob"].isna() if "vuln_prob" in grid else np.zeros(len(grid), bool)
    for col in ("tt_base_hospital", "access_loss"):
        grid.loc[excluded, col] = np.nan

    # 1. Four-panel overview
    fig, axes = plt.subplots(2, 2, figsize=(12, 11))
    _map(grid, "flood_frequency", axes[0, 0], "SAR flood frequency" + tag, "Blues", legend_label="share of events")
    _map(grid, "tt_base_hospital", axes[0, 1], "Baseline travel time to hospital", "viridis_r", fac,
         "minutes")
    _map(grid, "access_loss", axes[1, 0], "Expected access loss under floods", "magma_r", fac, "minutes")
    _map(grid, "priority", axes[1, 1], "Adaptation priority score", "RdYlGn_r", legend_label="0–1")
    fig.tight_layout()
    fig.savefig(fig_dir / "overview_maps.png", dpi=150)
    plt.close(fig)

    # 2. LISA clusters
    fig, ax = plt.subplots(figsize=(6.5, 6))
    colors = grid["lisa"].map(LISA_COLORS).fillna("#bdbdbd")
    grid.plot(color=colors, ax=ax, edgecolor="none")
    from matplotlib.patches import Patch

    ax.legend(handles=[Patch(color=v, label=k) for k, v in LISA_COLORS.items()], loc="lower left", fontsize=8)
    ax.set_title("LISA clusters of access loss" + tag, fontsize=10)
    ax.set_axis_off()
    fig.tight_layout()
    fig.savefig(fig_dir / "lisa_clusters.png", dpi=150)
    plt.close(fig)

    # 3. Model comparison
    fig, ax = plt.subplots(figsize=(7, 4))
    piv = cv_sum.pivot(index="model", columns="cv", values="roc_auc_mean")
    err = cv_sum.pivot(index="model", columns="cv", values="roc_auc_std")
    piv.plot.bar(yerr=err, ax=ax, rot=0, color=["#9ecae1", "#08519c"], capsize=3)
    ax.set_ylabel("ROC-AUC (mean ± sd)")
    ax.set_ylim(0.4, 1.0)
    ax.set_title("Model comparison: random vs spatial-block CV" + tag, fontsize=10)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(fig_dir / "model_comparison.png", dpi=150)
    plt.close(fig)

    # 4. SHAP bar
    fig, ax = plt.subplots(figsize=(7, 4.5))
    s = shap_imp.iloc[::-1]
    ax.barh([FEATURE_LABELS.get(f, f) for f in s["feature"]], s["mean_abs_shap"], color="#3182bd")
    ax.set_xlabel("mean |SHAP value|")
    ax.set_title("Drivers of accessibility vulnerability" + tag, fontsize=10)
    fig.tight_layout()
    fig.savefig(fig_dir / "shap_importance.png", dpi=150)
    plt.close(fig)

    # 5. SHAP beeswarm (if shap plotting available)
    try:
        import warnings

        import shap
        warnings.filterwarnings("ignore", category=FutureWarning)

        shap.summary_plot(np.asarray(shap_vals), shap_X.rename(columns=FEATURE_LABELS), show=False,
                          max_display=12)
        plt.title("SHAP summary" + tag, fontsize=10)
        plt.tight_layout()
        plt.savefig(fig_dir / "shap_summary.png", dpi=150)
        plt.close("all")
    except Exception:  # noqa: BLE001  # pragma: no cover - plotting is optional
        plt.close("all")

    # 6. Intervention benefits
    if interventions is not None and not interventions.empty:
        fig, ax = plt.subplots(figsize=(7, 4))
        top = interventions.head(10)
        ax.bar(top["rank"].astype(str), top["benefit_min"], color="#31a354")
        ax.set_xlabel("Intervention rank (grid cell)")
        ax.set_ylabel("Δ pop-weighted hospital time (min)")
        ax.set_title("Top road-protection interventions" + tag, fontsize=10)
        fig.tight_layout()
        fig.savefig(fig_dir / "interventions.png", dpi=150)
        plt.close(fig)
