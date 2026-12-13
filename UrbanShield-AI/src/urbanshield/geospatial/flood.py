"""Array-based Sentinel-1 SAR flood mapping.

These functions work on numpy arrays of VV backscatter in dB that are
already aligned to the analysis grid. For real data, export the arrays
from Google Earth Engine with :mod:`urbanshield.geospatial.gee_flood`
(or read GeoTIFFs with rasterio) and pass them in here.

Method (standard change-detection approach):
1. A pixel is *water* in a scene if VV < ``vv_water_threshold_db``.
2. A pixel is *newly flooded* if it is water AND it darkened by more than
   ``change_threshold_db`` relative to the dry-season reference.
3. Permanent water = water in >= ``permanent_water_frequency`` of dry scenes.
4. Flood frequency = share of flood events in which a pixel is flooded
   (permanent water excluded).
"""
from __future__ import annotations

import numpy as np


def detect_flood(
    event_db: np.ndarray,
    reference_db: np.ndarray,
    water_threshold_db: float = -18.0,
    change_threshold_db: float = -3.0,
    permanent_water: np.ndarray | None = None,
) -> np.ndarray:
    """Return a boolean flood mask for a single event scene."""
    event_db = np.asarray(event_db, dtype=float)
    reference_db = np.asarray(reference_db, dtype=float)
    if event_db.shape != reference_db.shape:
        raise ValueError("event and reference arrays must have the same shape")
    water = event_db < water_threshold_db
    darkened = (event_db - reference_db) < change_threshold_db
    flood = water & darkened
    if permanent_water is not None:
        flood &= ~np.asarray(permanent_water, dtype=bool)
    return flood


def permanent_water_mask(
    dry_stack_db: np.ndarray,
    water_threshold_db: float = -18.0,
    min_frequency: float = 0.8,
) -> np.ndarray:
    """Pixels that are water in most dry-season scenes."""
    dry_stack_db = np.asarray(dry_stack_db, dtype=float)
    if dry_stack_db.ndim != 3:
        raise ValueError("dry_stack_db must be (n_scenes, rows, cols)")
    freq = (dry_stack_db < water_threshold_db).mean(axis=0)
    return freq >= min_frequency


def flood_frequency(flood_masks: np.ndarray) -> np.ndarray:
    """Share of events in which each pixel was flooded (0-1)."""
    flood_masks = np.asarray(flood_masks, dtype=bool)
    if flood_masks.ndim != 3:
        raise ValueError("flood_masks must be (n_events, rows, cols)")
    return flood_masks.mean(axis=0)


def flood_inventory(
    events_db: np.ndarray,
    reference_db: np.ndarray,
    dry_stack_db: np.ndarray,
    cfg_flood: dict,
) -> dict[str, np.ndarray]:
    """Build a multi-event flood inventory.

    Returns a dict with ``permanent_water``, ``masks`` (n_events, rows, cols),
    ``frequency`` (rows, cols) and ``worst_event`` index (largest extent).
    """
    pw = permanent_water_mask(
        dry_stack_db,
        cfg_flood["vv_water_threshold_db"],
        cfg_flood["permanent_water_frequency"],
    )
    masks = np.stack(
        [
            detect_flood(
                ev,
                reference_db,
                cfg_flood["vv_water_threshold_db"],
                cfg_flood["change_threshold_db"],
                pw,
            )
            for ev in events_db
        ]
    )
    extents = masks.reshape(len(masks), -1).sum(axis=1)
    return {
        "permanent_water": pw,
        "masks": masks,
        "frequency": flood_frequency(masks),
        "worst_event": int(np.argmax(extents)),
        "extent_cells": extents,
    }


def agreement_metrics(pred: np.ndarray, truth: np.ndarray) -> dict[str, float]:
    """Pixel-wise agreement between a predicted and a reference flood mask
    (e.g. a manually digitised or optical-derived validation map)."""
    p = np.asarray(pred, dtype=bool).ravel()
    t = np.asarray(truth, dtype=bool).ravel()
    tp = float(np.sum(p & t))
    fp = float(np.sum(p & ~t))
    fn = float(np.sum(~p & t))
    tn = float(np.sum(~p & ~t))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    iou = tp / (tp + fp + fn) if tp + fp + fn else 0.0
    n = tp + fp + fn + tn
    po = (tp + tn) / n
    pe = ((tp + fp) * (tp + fn) + (fn + tn) * (fp + tn)) / (n * n)
    kappa = (po - pe) / (1 - pe) if pe != 1 else 0.0
    return {"precision": precision, "recall": recall, "f1": f1, "iou": iou,
            "overall_accuracy": po, "kappa": kappa}
