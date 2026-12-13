"""Google Earth Engine workflow for Sentinel-1 flood mapping over Dhaka.

Requires ``earthengine-api`` and an authenticated, registered GEE project:

    pip install earthengine-api geemap
    earthengine authenticate
    python scripts/run_gee_flood.py --project YOUR_GEE_PROJECT

The functions here build Earth Engine objects and start Drive exports. They
do not download data by themselves, and nothing runs unless you call them.

Pick flood event windows from documented events (e.g. news, FFWC bulletins,
ReliefWeb reports) and record your choice and its source in
``research/data_inventory.md``.
"""
from __future__ import annotations

from collections.abc import Iterable

# Example structure only — replace with documented flood dates for Dhaka.
EXAMPLE_EVENTS = [
    # {"name": "event_01", "start": "YYYY-MM-DD", "end": "YYYY-MM-DD"},
]
DRY_SEASON = {"start_month": 1, "end_month": 3}  # Jan–Mar reference


def _ee():
    try:
        import ee  # type: ignore
    except ImportError as exc:  # pragma: no cover
        raise ImportError("Install earthengine-api: pip install earthengine-api") from exc
    return ee


def init(project: str):
    ee = _ee()
    ee.Initialize(project=project)
    return ee


def aoi_from_bbox(bbox: Iterable[float]):
    ee = _ee()
    return ee.Geometry.Rectangle(list(bbox))


def s1_collection(aoi, start: str, end: str, orbit: str | None = None, relative_orbit: int | None = None):
    """Sentinel-1 GRD IW VV collection, speckle-smoothed (focal median).

    SAR backscatter depends on viewing geometry, so a flood scene must only be
    compared with a dry reference from the SAME ``relative_orbit`` (track number).
    """
    ee = _ee()
    col = (
        ee.ImageCollection("COPERNICUS/S1_GRD")
        .filterBounds(aoi)
        .filterDate(start, end)
        .filter(ee.Filter.eq("instrumentMode", "IW"))
        .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VV"))
        .select("VV")
    )
    if orbit:
        col = col.filter(ee.Filter.eq("orbitProperties_pass", orbit))
    if relative_orbit is not None:
        col = col.filter(ee.Filter.eq("relativeOrbitNumber_start", int(relative_orbit)))
    return col.map(lambda img: img.focal_median(50, "circle", "meters").copyProperties(img, img.propertyNames()))


def dry_reference(aoi, years: Iterable[int], relative_orbit: int | None = None):
    """Median dry-season (Jan-Mar) VV; pass ``relative_orbit`` to match the flood scene's track."""
    cols = [
        s1_collection(aoi, f"{y}-{DRY_SEASON['start_month']:02d}-01", f"{y}-{DRY_SEASON['end_month']:02d}-28",
                      relative_orbit=relative_orbit)
        for y in years
    ]
    merged = cols[0]
    for c in cols[1:]:
        merged = merged.merge(c)
    return merged.median().rename("VV_ref")


def flood_mask(event_img, reference_img, water_db=-18.0, change_db=-3.0, permanent_water=None):
    """Server-side equivalent of :func:`urbanshield.geospatial.flood.detect_flood`."""
    water = event_img.lt(water_db)
    darkened = event_img.subtract(reference_img).lt(change_db)
    flood = water.And(darkened)
    if permanent_water is not None:
        flood = flood.And(permanent_water.Not())
    return flood.rename("flood")


def jrc_permanent_water(aoi, occurrence_threshold: int = 80):
    """Permanent water from JRC Global Surface Water (independent of S1)."""
    ee = _ee()
    gsw = ee.Image("JRC/GSW1_4/GlobalSurfaceWater").select("occurrence")
    return gsw.gte(occurrence_threshold).unmask(0).clip(aoi)


def export_to_drive(image, aoi, description: str, scale: int = 10, crs: str = "EPSG:32646"):
    ee = _ee()
    task = ee.batch.Export.image.toDrive(
        image=image.toFloat(),
        description=description,
        folder="UrbanShieldAI",
        region=aoi,
        scale=scale,
        crs=crs,
        maxPixels=1e10,
    )
    task.start()
    return task


def run_inventory(project: str, bbox, events: list[dict], ref_years: Iterable[int]):
    """Start Drive exports for every event.

    Each event dict needs: name, start, end (end is exclusive) and ``orbit``
    (relative orbit number of the flood scene, e.g. 114). The dry reference is
    built from the same relative orbit. Exports per event: flood mask, event VV
    (dB) and reference VV (dB) so the local pipeline can reuse them.
    """
    ee = init(project)
    aoi = aoi_from_bbox(bbox)
    pw = jrc_permanent_water(aoi)
    masks = []
    tasks = []
    for ev in events:
        orbit = int(ev["orbit"]) if ev.get("orbit") else None
        if orbit is None:
            raise ValueError(f"event {ev['name']}: add the relative orbit number (column 'orbit')")
        ref = dry_reference(aoi, ref_years, relative_orbit=orbit)
        img = s1_collection(aoi, ev["start"], ev["end"], relative_orbit=orbit).mean()
        fm = flood_mask(img, ref, permanent_water=pw)
        masks.append(fm)
        tasks.append(export_to_drive(fm, aoi, f"flood_{ev['name']}"))
        tasks.append(export_to_drive(img.rename("VV_event"), aoi, f"event_{ev['name']}"))
        tasks.append(export_to_drive(ref, aoi, f"ref_{ev['name']}"))
    if masks:
        freq = ee.ImageCollection(masks).mean().rename("flood_frequency")
        tasks.append(export_to_drive(freq, aoi, "flood_frequency"))
    return tasks
