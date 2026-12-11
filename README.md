# ER Wait Times Explorer

An interactive **Streamlit** dashboard of emergency department performance at
every U.S. hospital that reports to Medicare, built on **real, public CMS data**.

![Overview](assets/overview.png)

**Data:** CMS Hospital Care Compare, *Timely and Effective Care* (released
Oct 2026) · **4,655 hospitals** · 56 states and territories ·
ED times for calendar year 2025.

---

## What it shows

| Page | What you can do |
|---|---|
| **Overview** | KPIs and distributions for any slice of hospitals, with the CMS national figure as a reference |
| **State map** | Choropleth and full ranking of every state on five ED measures |
| **Hospital rankings** | Fastest and slowest EDs, compared **with EDs of the same size**, not with every hospital |
| **Mental-health waits** | How much longer psychiatric patients spend in the ED, by hospital and by state |
| **Hospital lookup** | Search any hospital and compare it with its state, the U.S., and same-size peers |
| **Data & methods** | The filtered table with CSV export, measure definitions, and method notes |

Sidebar filters (state, hospital type, ownership, ED volume, CMS star rating)
apply across the pages.

## Findings from the data

- **Size matters more than anything else.** The typical low-volume ED keeps
  patients **120 minutes**; the typical very-high-volume ED, **194 minutes**.
  That's why the rankings compare hospitals with same-size peers.
- **Mental-health patients wait far longer.** Nationally they spend
  **257 minutes** in the ED versus **162** for other patients, and at **92%**
  of hospitals that report both measures, they wait longer than everyone else.
- **Long waits drive walk-outs.** At hospitals where the typical visit runs
  under 2 hours, about **0.7%** of patients leave before being seen; at
  hospitals over 4 hours it's **3.8%** (correlation 0.51).
- **Geography:** North Dakota is the fastest state (110 min); Washington, D.C.
  is the slowest (293 min).

| State map | Same-size rankings |
|---|---|
| ![State map](assets/state_map.png) | ![Rankings](assets/rankings.png) |

| Mental-health waits | Hospital lookup |
|---|---|
| ![Mental health](assets/mental_health.png) | ![Lookup](assets/hospital_lookup.png) |

## Run it

```bash
git clone https://github.com/Kwame-Borngreat/er-wait-times-dashboard.git
cd er-wait-times-dashboard
pip install -r requirements.txt
streamlit run app.py
```

The processed data is in the repo, so the app runs straight away. To pull the
latest CMS release:

```bash
python scripts/download_data.py   # fetches the current CMS files (~41 MB) into data/raw/
python scripts/build_dataset.py   # rebuilds data/processed/
```

### Deploy for free
Push the repo to GitHub, then at [share.streamlit.io](https://share.streamlit.io)
choose **New app**, pick this repository and `app.py`.

## How it's built

```
er-wait-times-dashboard/
├─ app.py                      # Streamlit app: sidebar filters + six pages
├─ src/
│  ├─ data.py                  # loading (cached), filters, measure definitions
│  └─ charts.py                # Plotly chart builders with a shared style
├─ scripts/
│  ├─ download_data.py         # CMS Provider Data Catalog API -> data/raw
│  └─ build_dataset.py         # raw CMS files -> tidy tables + metadata
├─ data/
│  ├─ processed/               # hospitals.csv, states.csv, national.csv, metadata.json
│  └─ geo/                     # bundled U.S. state outlines (no map CDN needed)
├─ .streamlit/config.toml      # theme
└─ assets/                     # screenshots
```

- **Pipeline.** `build_dataset.py` pivots CMS's long-format measure file into
  one row per hospital, joins hospital attributes (type, ownership, star
  rating), groups ownership into readable categories, and adds the peer
  comparison columns.
- **Peer comparison.** CMS sorts EDs into four volume groups and publishes a
  national median for each. *Minutes vs. peers* is a hospital's median minus
  its group's median; *peer percentile* ranks it within its group.
- **Honest summaries.** Hospital-level "typical" values are medians of
  hospital medians and are labelled that way. CMS's pooled national figures are
  shown alongside them instead of being mixed in.
- **Self-contained map.** State shapes come from
  [us-atlas](https://github.com/topojson/us-atlas) (Census cartographic
  boundaries, ISC license) and are drawn as ordinary Plotly shapes, so the map
  works offline and behind firewalls.

## Measures

| CMS ID | Measure | Better |
|---|---|---|
| OP-18b | Median minutes from arrival to departure (excl. psychiatric and transfers) | Lower |
| OP-18a | Same, all patients | Lower |
| OP-18c | Median minutes, psychiatric / mental-health patients | Lower |
| OP-18d | Median minutes before transfer to another facility | Lower |
| OP-22 | % of patients who left before being seen (2024) | Lower |
| OP-23 | % of stroke-symptom patients with head CT read within 45 minutes | Higher |

## Data source and limitations

Source: [CMS Provider Data Catalog — Hospitals](https://data.cms.gov/provider-data/topics/hospitals),
public U.S. government data. CMS suppresses values for hospitals with too
few cases, so the number of hospitals differs by measure. Left-before-seen
covers 2024; the time measures cover 2025. These are reported quality
measures, not a judgement of individual hospitals, and they aren't adjusted
for patient acuity.

## License

Code: MIT (see [LICENSE](LICENSE)). Data: U.S. government work (CMS).
State outlines: us-atlas, ISC (see `data/geo/LICENSE-us-atlas.txt`).
