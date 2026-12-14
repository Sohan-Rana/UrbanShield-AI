"""Does the radar see flooding in the built-up city? Compare the event with a DRY control scene.

Reads data/raw/urbanshield_grid_stack.tif + gee_bands.json (after the export that contains the
dvv_/dvh_/urbinc_/ctrl_ bands) and prints, for dense built-up cells only:

  * mean VV and VH change (dB) for the event vs the dry control
  * share of built-up pixels with a >= 3 dB VV rise (urbinc) for the event vs the control
  * how many dense built-up cells exceed the control's 95th percentile

Reading the result: only the EXCESS of the event over the control can be flood signal.
If the event is not clearly above the control, radar does not see the waterlogging in the
city and this must be reported as a limitation (do not tune thresholds until a map looks good).

Usage:  python scripts/diagnose_flood_signal.py [--dense 0.5]
Writes: outputs/real_check/flood_signal.png
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tif", default=str(ROOT / "data" / "raw" / "urbanshield_grid_stack.tif"))
    ap.add_argument("--bands", default=str(ROOT / "data" / "raw" / "gee_bands.json"))
    ap.add_argument("--dense", type=float, default=0.5, help="built_up share that counts as dense")
    a = ap.parse_args()

    import rasterio
    meta = json.loads(Path(a.bands).read_text(encoding="utf-8"))
    names = meta["bands"]
    with rasterio.open(a.tif) as r:
        data = r.read().astype("float64")
        if r.nodata is not None:
            data[data == r.nodata] = np.nan
    if data.shape[0] != len(names):
        sys.exit(f"tif has {data.shape[0]} bands but gee_bands.json lists {len(names)}: wrong tif?")
    # drop the all-NaN padding row/col GEE adds (same rule as prepare_real_from_gee.py)
    keep_r = ~np.all(np.isnan(data[0]), axis=1)
    keep_c = ~np.all(np.isnan(data[0]), axis=0)
    data = data[:, keep_r][:, :, keep_c]
    L = {n: data[i] for i, n in enumerate(names)}
    if "ctrl_urbinc" not in L:
        sys.exit("No ctrl_/urbinc_ bands: re-run gee_export_grid_data.py (update 7) and download the new tif.")

    dense = np.nan_to_num(L["built_up"], nan=0) >= a.dense
    print(f"Dense built-up cells (built_up >= {a.dense}): {int(dense.sum())} of {dense.size}")

    def stat(x):
        v = x[dense & ~np.isnan(x)]
        return v.mean(), np.percentile(v, 95), v.size

    c_dvv, c_inc = L["ctrl_dvv"], L["ctrl_urbinc"]
    cm, cp, cn = stat(c_inc)
    print(f"\nDRY CONTROL  urbinc: mean {cm:.3f}, 95th pct {cp:.3f} (n={cn});  dVV mean {stat(c_dvv)[0]:+.2f} dB")
    for n in [m["name"] for m in meta["events"]]:
        em, _ep, en = stat(L[f"urbinc_{n}"])
        v = L[f"urbinc_{n}"]
        n_above = int((dense & (v > cp)).sum())
        print(f"EVENT {n}")
        print(f"  urbinc  mean {em:.3f}  (control {cm:.3f}, excess {em - cm:+.3f})  n={en}")
        print(f"  dVV mean {stat(L[f'dvv_{n}'])[0]:+.2f} dB   dVH mean {stat(L[f'dvh_{n}'])[0]:+.2f} dB")
        print(f"  dense cells above the control's 95th percentile: {n_above} ({n_above / dense.sum():.1%}; "
              f"~5% expected by chance)")
        print("  -> flood signal in the city is credible only if the excess is clearly > 0 AND well above 5%.")

    if "wet_dvv" in L:
        print("\n--- Wet-season baseline (removes the monsoon-wetness shift) ---")
        w = L["wet_dvv"][dense & ~np.isnan(L["wet_dvv"])]
        print(f"Monsoon shift alone (pre-event wet baseline minus dry reference), dense built-up: "
              f"mean {w.mean():+.2f} dB")
        for n in [m["name"] for m in meta["events"]]:
            d = L[f"evwet_dvv_{n}"][dense & ~np.isnan(L[f"evwet_dvv_{n}"])]
            u = L[f"evwet_urbinc_{n}"][dense & ~np.isnan(L[f"evwet_urbinc_{n}"])]
            q5, q50, q95 = np.percentile(d, [5, 50, 95])
            print(f"EVENT {n} minus wet baseline: dVV mean {d.mean():+.2f} dB (p5 {q5:+.2f}, median {q50:+.2f}, "
                  f"p95 {q95:+.2f});  urbinc mean {u.mean():.3f}")
            print(f"  dense cells with dVV >= +3 dB vs wet baseline: {int((d >= 3).sum())} ({(d >= 3).mean():.1%})")
            print("  -> A real flood shows up as PATCHES far above the city-wide level (p95 much larger than the "
                  "median). A narrow spread (p95 close to median) means no localised flooding is visible.")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    n0 = meta["events"][0]["name"]
    panels = [(f"urbinc_{n0}", "event: built-up pixels with VV rise"), ("ctrl_urbinc", "dry control"),
              (f"dvv_{n0}", "event dVV (dB)"), (f"dvh_{n0}", "event dVH (dB)"), ("ctrl_dvv", "control dVV (dB)"),
              (f"flood_{n0}", "open-water flood share (old method)")]
    if f"evwet_dvv_{n0}" in L:
        panels += [(f"evwet_dvv_{n0}", "event minus WET baseline, dVV (dB)"),
                   (f"evwet_urbinc_{n0}", "event minus wet baseline: built-up VV rise"), ("wet_dvv", "monsoon shift (dB)")]
    fig, ax = plt.subplots(3 if len(panels) > 6 else 2, 3, figsize=(15, 15 if len(panels) > 6 else 10))
    for a_, (k, t) in zip(ax.ravel(), panels, strict=False):
        im = a_.imshow(L[k], cmap="viridis")
        a_.set_title(t)
        a_.axis("off")
        fig.colorbar(im, ax=a_, shrink=0.7)
    out = ROOT / "outputs" / "real_check"
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "flood_signal.png", dpi=110, bbox_inches="tight")
    print(f"\nSaved {out / 'flood_signal.png'}")


if __name__ == "__main__":
    main()
