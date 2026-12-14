# News-reported waterlogging spots

`waterlogging_spots.csv` lists place names copied from named news reports (source and date per row).
Nothing here is measured; it is **reported** waterlogging and is **not a complete list**.

Left out on purpose: whole-district names that are too coarse to map to roads
(Mirpur, Dhanmondi, Mohammadpur, Uttara, Banani, Kakoli, ECB Chattar appear in a list in the Dhaka Tribune
report but give no street). Re-add them with a street if a report names one.

`granularity`: `road` / `junction` can close the nearest road edges; `area` only marks a neighbourhood
(low confidence, use for sensitivity analysis, not for exact closures).

Run `python scripts/geocode_spots.py` to get coordinates, then review every `needs_review = yes` row by hand
(add corrections to `research/spot_overrides.csv` with columns `spot_id,lat,lon,note`).
Limitations to state in the paper: media coverage bias toward well-known places, timing differences between
reports (11:53, 20:58, next day) and the 18:03 local satellite pass, and geocoding error.
