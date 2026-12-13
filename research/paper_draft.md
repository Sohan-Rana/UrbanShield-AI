# UrbanShield AI: An Explainable Geospatial Framework for Assessing Flood-Induced Disruptions in Essential Urban Service Accessibility in Dhaka, Bangladesh

**Author:** Sohan Rana — Department of Software Engineering, Daffodil International University, Dhaka, Bangladesh

> Skeleton for the conference paper (IEEE two-column, ~6–8 pages). Write sections in this order: Methodology → Results → Discussion → Introduction → Related Work → Conclusion → Abstract. Insert numbers **only from real-data runs** (`outputs/real/`), never from the synthetic demo.

---

## Abstract (≤ 200 words — write last)
_Context (1 sentence) · gap (1) · what we do (2) · data & methods (2) · key results with numbers (2) · implication (1)._

**Keywords:** urban flooding, service accessibility, Sentinel-1, road network, explainable AI, SHAP, spatial inequality, Dhaka

## I. Introduction
1. Urban flooding in rapidly growing deltaic megacities; Dhaka context.
2. Most studies map *where* it floods; fewer measure *consequences* for access to essential services.
3. Gap (from `literature_review.md`).
4. Contributions (bullet list — only claims supported by results):
   - a reproducible SAR-to-network pipeline that quantifies flood-induced access loss;
   - evidence on indirect impact (people cut off without being flooded);
   - explainable, spatially validated vulnerability modelling;
   - equity-aware prioritisation of road-protection interventions.
5. Paper structure.

## II. Related Work
A. SAR urban flood mapping · B. Flood susceptibility in Bangladesh · C. Flood impacts on accessibility · D. Equity · E. XAI & spatial validation.
End with a comparison table (from the matrix).

## III. Study Area and Data
- Map of study area (Fig. 1).
- Table: datasets, resolution, period, licence (from `data_inventory.md`).
- Flood events table.

## IV. Methodology
Framework diagram (Fig. 2). Then sections mirroring `methodology.md` §2–§7.

## V. Results
A. Flood inventory and validation (Table: precision/recall/F1/IoU/κ; Fig. 3 frequency map)
B. Baseline vs flood accessibility (Fig. 4 maps; Table: population cut off, indirect impact)
C. Model comparison (Table: spatial vs random CV) and SHAP (Fig. 5)
D. Spatial clustering and inequality (Moran's I, LISA map, Gini, CI, quintile chart)
E. Prioritisation and interventions (Fig. 6, Table: top 10)
F. Sensitivity analysis

## VI. Discussion
- Interpretation vs prior studies.
- Planning implications (what DNCC/DSCC could use).
- Limitations: SAR urban under-detection, OSM completeness, static speeds, binary closure, ward-level deprivation, no depth data.
- Ethics: aggregated data; not emergency guidance.

## VII. Conclusion and Future Work
Summary of contributions; next steps (multi-hazard, multi-city, near-real-time).

## Data and Code Availability
Code: https://github.com/Sohan-Rana/UrbanShield-AI (MIT). Processed data: released where licences allow.

## References
_IEEE style, from Zotero → `references.bib`._

---

### Figure / table checklist
- [ ] Fig. 1 Study area
- [ ] Fig. 2 Framework
- [ ] Fig. 3 Flood frequency
- [ ] Fig. 4 Accessibility normal vs flood
- [ ] Fig. 5 SHAP
- [ ] Fig. 6 Priority + interventions
- [ ] Table 1 Literature comparison
- [ ] Table 2 Datasets
- [ ] Table 3 Flood validation
- [ ] Table 4 Model comparison
- [ ] Table 5 Inequality metrics
