# Literature Review — Working Document

**Phase A · Weeks 1–2 · Target: 25–35 papers**

> Rule for this file: add a paper only after you have opened and read it. Record the DOI. Do not copy citations from AI tools or from other papers' reference lists without checking the original.

---

## 1. Search strategy

**Databases:** Scopus, Web of Science, IEEE Xplore, ScienceDirect, Google Scholar, NHESS / Copernicus journals, MDPI Remote Sensing, Springer Nature Link.

**Time window:** 2015 – present (Sentinel-1 era), plus older foundational methods papers.

**Search strings (combine with AND / OR):**

| Theme | Query |
|---|---|
| SAR flood mapping | `"Sentinel-1" AND (flood OR inundation) AND (urban OR city)` |
| Dhaka floods | `(Dhaka OR Bangladesh) AND (flood OR waterlogging) AND (mapping OR susceptibility OR vulnerability)` |
| Flood + accessibility | `flood AND (accessibility OR "travel time" OR "road network") AND (hospital OR "emergency services")` |
| Network disruption | `"road network" AND (flood OR inundation) AND (disruption OR resilience OR criticality)` |
| Equity | `flood AND accessibility AND (equity OR inequality OR "environmental justice")` |
| Explainable GeoAI | `(SHAP OR "explainable AI") AND (flood OR "urban vulnerability") AND ("machine learning")` |
| Spatial CV | `"spatial cross-validation" AND ("machine learning" OR "random forest") AND (environmental OR geospatial)` |

**Inclusion:** peer-reviewed; method or study area relevant; quantitative.
**Exclusion:** no method detail; non-urban without transferable method; predatory venues.

Log every search (date, database, query, hits, kept) in the table below for a reproducible PRISMA-style flow.

| Date | Database | Query ID | Hits | Screened | Kept |
|---|---|---|---|---|---|
| | | | | | |

---

## 2. Comparison matrix

Fill one row per paper. This matrix becomes Table 1 of the paper ("Comparison with existing studies").

| # | Authors (year) | Venue | DOI | Study area | Hazard data | Accessibility? | Network model | ML / XAI | Equity analysis | Spatial validation | Key finding | Gap vs UrbanShield |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | | | | | | | | | | | | |
| 2 | | | | | | | | | | | | |
| 3 | | | | | | | | | | | | |

Column guide:
- **Hazard data:** SAR / optical / hydrodynamic model / historical records
- **Accessibility?:** none / distance-based / network travel time / scenario comparison
- **Network model:** none / closure / speed reduction / depth–speed function
- **ML / XAI:** e.g. RF + SHAP, XGBoost, none
- **Spatial validation:** random CV / spatial CV / independent area / none

---

## 3. Thematic synthesis (write after ~20 papers)

### 3.1 Urban flood mapping with SAR
- What thresholds / change-detection approaches are used?
- How do studies handle double-bounce in dense urban areas?

### 3.2 Flood susceptibility and vulnerability in Dhaka
- Which factors and data are used? Which models?
- How does UrbanShield differ? (consequence-focused, network-based)

### 3.3 Flood impacts on accessibility to essential services
- Which cities? Which facility types? Closure vs speed reduction?

### 3.4 Equity and environmental justice
- Which inequality metrics (Gini, concentration index, group comparisons)?

### 3.5 Explainable ML and spatial validation
- Is spatial CV used? Is SHAP interpreted carefully (correlated features)?

---

## 4. Research gap statement (draft after synthesis)

> _Draft only after Section 3 is complete. Template:_
> "While prior work has mapped flood susceptibility in Dhaka [refs] and flood impacts on accessibility in other cities [refs], few studies have ___ . This study addresses this gap by ___ ."

---

## 5. Reference manager

Use Zotero (free). Export BibTeX to `research/references.bib` for LaTeX / Overleaf.
