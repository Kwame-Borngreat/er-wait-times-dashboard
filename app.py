"""
ER Wait Times Explorer — U.S. hospital emergency department performance.

Real data: CMS Hospital Care Compare (Provider Data Catalog), every
Medicare-certified hospital that reports emergency department measures.

Run locally:  streamlit run app.py
"""

import pandas as pd
import streamlit as st

from src import charts
from src.data import MEASURES, VOLUME_ORDER, apply_filters, fmt, load

st.set_page_config(page_title="ER Wait Times Explorer", page_icon="🏥", layout="wide")

st.markdown(
    """
    <style>
      .block-container {padding-top: 1.6rem; padding-bottom: 2rem;}
      [data-testid="stMetricValue"] {font-size: 1.9rem;}
      .eyebrow {font-size: .78rem; letter-spacing: .08em; text-transform: uppercase; color: #6B7F87; margin-bottom: .1rem;}
      .note {color: #6B7F87; font-size: .86rem;}
      .card {border: 1px solid #E4EBED; border-radius: 12px; padding: 1rem 1.2rem; background: #FFFFFF;}
    </style>
    """,
    unsafe_allow_html=True,
)


def show(fig):
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


hosp_all, states, national, meta = load()
NAT = meta["national"]
P = meta["periods"]

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown("## 🏥 ER Wait Times Explorer")
    st.caption("Real CMS data for every U.S. hospital that reports emergency department measures.")
    st.divider()
    states_sel = st.multiselect("State", sorted(hosp_all["state"].unique()), placeholder="All states")
    types_sel = st.multiselect("Hospital type", sorted(hosp_all["hospital_type"].unique()), placeholder="All types")
    owners_sel = st.multiselect("Ownership", sorted(hosp_all["ownership"].unique()), placeholder="All ownership")
    volumes_sel = st.multiselect("ED volume (visits per year)", VOLUME_ORDER, placeholder="All sizes",
                                 help="CMS groups each ED by its annual number of visits (low, medium, high, very high).")
    stars_sel = st.multiselect("CMS overall star rating", ["5 ★", "4 ★", "3 ★", "2 ★", "1 ★", "Not rated"],
                               placeholder="Any rating")
    st.divider()
    rel = meta["releases"].get("Timely_and_Effective_Care-Hospital.csv", {})
    st.caption(
        f"**Source:** [CMS Provider Data Catalog]({meta['source_url']}) · "
        f"Timely and Effective Care, released {rel.get('modified', 'n/a')}. "
        f"ED times cover {P['ed_time']}; left-before-seen covers {P['left_before_seen_pct']}."
    )

hosp = apply_filters(hosp_all, states_sel, types_sel, owners_sel, volumes_sel, stars_sel)
filtered = len(hosp) != len(hosp_all)
scope = "the selected hospitals" if filtered else "all U.S. hospitals"

st.markdown('<div class="eyebrow">U.S. emergency departments · CMS Hospital Care Compare</div>',
            unsafe_allow_html=True)
st.title("How long do patients wait in the ER?")

if hosp.empty:
    st.warning("No hospitals match these filters. Clear one of the filters in the sidebar.")
    st.stop()

tab_over, tab_map, tab_rank, tab_psych, tab_lookup, tab_data = st.tabs(
    ["Overview", "State map", "Hospital rankings", "Mental-health waits", "Hospital lookup", "Data & methods"]
)

# ------------------------------------------------------------------ overview
with tab_over:
    med_all = hosp_all["ed_time"].median()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Hospitals", f"{len(hosp):,}",
              help="Hospitals in the current filter that appear in the CMS ED data.")
    c1.caption(f"{hosp['ed_time'].notna().sum():,} report ED time")
    m = hosp["ed_time"].median()
    c2.metric("Typical hospital: time in ED", fmt(m, "min"),
              delta=None if not filtered else f"{m - med_all:+.0f} min vs all hospitals",
              delta_color="inverse")
    c2.caption(f"Median across hospitals · CMS national figure: {NAT['ed_time']:.0f} min")
    lw = hosp["left_before_seen_pct"].median()
    c3.metric("Typical hospital: left before seen", fmt(lw, "%"))
    c3.caption(f"CMS national figure: {NAT['left_before_seen_pct']:.0f}%")
    ps = hosp["ed_time_psych"].median()
    c4.metric("Typical hospital: mental-health patients", fmt(ps, "min"),
              delta=f"+{ps - m:.0f} min longer" if pd.notna(ps) and pd.notna(m) else None,
              delta_color="inverse")
    c4.caption(f"CMS national figure: {NAT['ed_time_psych']:.0f} min")

    left, right = st.columns([3, 2])
    with left:
        show(charts.histogram_with_refs(
            hosp.dropna(subset=["ed_time"]), "ed_time", "min",
            [("U.S.", NAT["ed_time"], charts.CORAL),
             ("Top 10%", meta["national_top10pct"]["ed_time"], charts.TEAL)],
            f"Median time in the ED across {scope}"))
    with right:
        show(charts.box_by(hosp, "ed_time", "ed_volume", "Bigger EDs keep patients longer",
                           order=VOLUME_ORDER, color_map=charts.VOLUME_COLORS))

    left, right = st.columns([3, 2])
    with left:
        show(charts.scatter_wait_vs_lwbs(hosp))
    with right:
        show(charts.box_by(hosp, "ed_time", "ownership", "Time in ED by ownership"))
    st.markdown(
        '<p class="note">Each hospital reports one median, so "typical hospital" values are the median of those '
        "hospital medians. CMS's national figures pool patients across all hospitals, which weights busy EDs "
        "more heavily, so they run a little higher.</p>",
        unsafe_allow_html=True,
    )

# ------------------------------------------------------------------ state map
with tab_map:
    choices = {MEASURES[k].label: k for k in
               ["ed_time", "ed_time_psych", "left_before_seen_pct", "ed_time_transfer", "head_ct_45min_pct"]}
    pick = st.radio("Measure", list(choices), horizontal=True, label_visibility="collapsed")
    key = choices[pick]
    mea = MEASURES[key]
    st.caption(f"{mea.cms_id} · {mea.description} Official CMS state results, {P[key]}. "
               "Sidebar filters don't apply to this page. Puerto Rico appears in the rankings below the map.")
    st_valid = states.dropna(subset=[key])
    show(charts.state_map(st_valid, key, f"{mea.label} by state", mea.unit, mea.lower_is_better))
    a, b = st.columns(2)
    order = st_valid.sort_values(key, ascending=mea.lower_is_better)
    best, worst = order.head(10), order.tail(10).iloc[::-1]
    with a:
        st.markdown(f"**Best 10** {'(lowest)' if mea.lower_is_better else '(highest)'}")
        st.dataframe(best[["state", key, "hospitals"]].rename(
                         columns={"state": "State", key: mea.short, "hospitals": "Hospitals"}),
                     hide_index=True, width="stretch")
    with b:
        st.markdown(f"**Worst 10** {'(highest)' if mea.lower_is_better else '(lowest)'}")
        st.dataframe(worst[["state", key, "hospitals"]].rename(
                         columns={"state": "State", key: mea.short, "hospitals": "Hospitals"}),
                     hide_index=True, width="stretch")
    show(charts.ranked_bars(st_valid, key, "state", f"{mea.label}: every state and territory",
                            mea.unit, reference=NAT[key], height=1000))

# ------------------------------------------------------------------ rankings
with tab_rank:
    st.markdown(
        "A large urban ED and a small rural one aren't comparable, so hospitals are ranked against the "
        "**CMS national median for EDs of the same size**. Negative numbers mean faster than peers."
    )
    c1, c2 = st.columns([1, 2])
    min_n = c1.slider("Minimum patients sampled", 0, 500, 100, step=25,
                      help="CMS reports how many patient records each hospital's median is based on. "
                           "Small samples are noisy.")
    n_show = c2.slider("Hospitals to show", 5, 30, 15)
    ranked = hosp.dropna(subset=["minutes_vs_peers"])
    ranked = ranked[ranked["ed_time_sample"].fillna(0) >= min_n]
    if ranked.empty:
        st.info("No hospitals with enough sampled patients. Lower the minimum.")
    else:
        a, b = st.columns(2)
        with a:
            show(charts.diverging_bars(ranked.nsmallest(n_show, "minutes_vs_peers"), "minutes_vs_peers",
                                       "short_label", f"Fastest {n_show} vs. same-size EDs",
                                       best_on_top=True))
        with b:
            show(charts.diverging_bars(ranked.nlargest(n_show, "minutes_vs_peers"), "minutes_vs_peers",
                                       "short_label", f"Slowest {n_show} vs. same-size EDs"))
        st.markdown(f"**All {len(ranked):,} ranked hospitals**")
        table = ranked.sort_values("minutes_vs_peers")[
            ["name", "city", "state", "ed_volume", "ed_time", "peer_median_ed_time", "minutes_vs_peers",
             "peer_percentile", "left_before_seen_pct", "star_rating"]]
        st.dataframe(
            table, hide_index=True, width="stretch", height=420,
            column_config={
                "name": "Hospital", "city": "City", "state": "State", "ed_volume": "ED volume",
                "ed_time": st.column_config.NumberColumn("ED time (min)", format="%d"),
                "peer_median_ed_time": st.column_config.NumberColumn("Same-size median", format="%d"),
                "minutes_vs_peers": st.column_config.NumberColumn("vs. peers (min)", format="%+d"),
                "peer_percentile": st.column_config.ProgressColumn(
                    "Peer pctile", min_value=0, max_value=100, format="%d",
                    help="Rank among same-size EDs: 0 = fastest, 100 = slowest."),
                "left_before_seen_pct": st.column_config.NumberColumn("Left before seen %", format="%d%%"),
                "star_rating": st.column_config.NumberColumn("Stars", format="%d ★"),
            },
        )

# ------------------------------------------------------------------ psych
with tab_psych:
    both = hosp.dropna(subset=["ed_time", "ed_time_psych"])
    share_longer = (both["ed_time_psych"] > both["ed_time"]).mean() if len(both) else float("nan")
    c1, c2, c3 = st.columns(3)
    c1.metric("U.S. median, mental-health patients", f"{NAT['ed_time_psych']:.0f} min",
              delta=f"+{NAT['ed_time_psych'] - NAT['ed_time']:.0f} min vs other patients", delta_color="inverse")
    c2.metric("Hospitals where they wait longer", f"{share_longer:.0%}" if len(both) else "—")
    c2.caption(f"of {len(both):,} hospitals reporting both measures")
    extra = both["psych_extra_minutes"].median() if len(both) else float("nan")
    c3.metric("Typical extra wait", fmt(extra, "min"))
    st.markdown(
        "Patients in a mental-health crisis often wait in the ED for a psychiatric bed or a transfer, a pattern "
        "known as *psychiatric boarding*. The gap is one of the clearest signals in the CMS data."
    )
    a, b = st.columns([3, 2])
    with a:
        show(charts.psych_scatter(hosp))
    with b:
        gap = states.dropna(subset=["ed_time_psych", "ed_time"]).assign(
            psych_gap=lambda d: d["ed_time_psych"] - d["ed_time"])
        show(charts.ranked_bars(gap.nlargest(15, "psych_gap"), "psych_gap", "state",
                                "States with the biggest extra wait", "extra minutes", height=440))

# ------------------------------------------------------------------ lookup
with tab_lookup:
    options = hosp.sort_values("label")
    choice = st.selectbox("Find a hospital", options["label"], index=None,
                          placeholder="Start typing a hospital name or city…")
    if choice is None:
        st.info("Pick a hospital to see how its emergency department compares with its state, "
                "the nation, and EDs of the same size.")
    else:
        h = options[options["label"] == choice].iloc[0]
        st_row = states.set_index("state").loc[h["state"]] if h["state"] in set(states["state"]) else None
        left, right = st.columns([2, 3])
        with left:
            stars = "★" * int(h["star_rating"]) if pd.notna(h["star_rating"]) else "Not rated"
            st.markdown(
                f"""<div class="card">
                <div class="eyebrow">{h['hospital_type']}</div>
                <h3 style="margin:.2rem 0 .4rem 0">{h['name']}</h3>
                <div>{h['address'].title()}, {h['city']}, {h['state']} {h['zip']}</div>
                <div class="note">{h['county']} County · {h['phone']}</div>
                <hr style="border:none;border-top:1px solid #E4EBED">
                <div><b>Ownership:</b> {h['ownership_detail']}</div>
                <div><b>ED volume:</b> {h['ed_volume'] if pd.notna(h['ed_volume']) else 'not reported'}</div>
                <div><b>CMS star rating:</b> {stars}</div>
                </div>""",
                unsafe_allow_html=True,
            )
            if pd.notna(h["peer_percentile"]):
                pct = int(h["peer_percentile"])
                verdict = "faster than" if pct <= 50 else "slower than"
                st.markdown(f"<br>Among **{h['ed_volume']}-volume EDs**, this hospital is {verdict} "
                            f"**{max(pct, 100 - pct)}%** of its peers.", unsafe_allow_html=True)
        with right:
            rows = [("This hospital", h["ed_time"]),
                    (f"{h['state']} (state)", st_row["ed_time"] if st_row is not None else float("nan")),
                    ("U.S.", NAT["ed_time"])]
            if pd.notna(h["peer_median_ed_time"]):
                rows.append((f"Same-size EDs ({h['ed_volume']})", h["peer_median_ed_time"]))
            show(charts.comparison_bars(rows, "minutes", "Median time in the ED"))
        cols = st.columns(len(MEASURES))
        for col, (k, mea) in zip(cols, MEASURES.items()):
            val = h[k]
            nat_v = NAT[k]
            delta = None
            if pd.notna(val):
                diff = val - nat_v
                delta = f"{diff:+.0f}{' min' if mea.unit == 'min' else ' pts'} vs U.S."
            col.metric(mea.short, fmt(val, mea.unit), delta=delta,
                       delta_color="inverse" if mea.lower_is_better else "normal", help=mea.description)
        st.caption("A dash means CMS didn't publish a value (too few cases or not reported). "
                   f"Facility ID {h['facility_id']}.")

# ------------------------------------------------------------------ data & methods
with tab_data:
    st.markdown(f"**{len(hosp):,} hospitals** in the current filter.")
    cols = ["facility_id", "name", "city", "state", "county", "hospital_type", "ownership", "ed_volume",
            "star_rating", "ed_time", "ed_time_all", "ed_time_psych", "ed_time_transfer",
            "left_before_seen_pct", "head_ct_45min_pct", "ed_time_sample", "peer_median_ed_time",
            "minutes_vs_peers", "peer_percentile"]
    st.dataframe(hosp[cols], hide_index=True, width="stretch", height=380)
    st.download_button("Download this table (CSV)", hosp[cols].to_csv(index=False).encode("utf-8"),
                       file_name="er_wait_times_filtered.csv", mime="text/csv")

    st.subheader("Measures")
    st.dataframe(
        pd.DataFrame([{"CMS ID": m.cms_id, "Measure": m.label, "Definition": m.description,
                       "Period": P.get(k, ""), "U.S. value": fmt(NAT[k], m.unit),
                       "Better": "Lower" if m.lower_is_better else "Higher"} for k, m in MEASURES.items()]),
        hide_index=True, width="stretch",
    )
    st.subheader("Method notes")
    st.markdown(
        f"""
- **Source.** CMS Provider Data Catalog, Hospitals topic: *Timely and Effective Care* (hospital, state and
  national files) and *Hospital General Information*. Public U.S. government data; refresh with
  `python scripts/download_data.py && python scripts/build_dataset.py`.
- **Coverage.** {meta['hospitals_with_ed_data']:,} hospitals appear in the CMS ED data; CMS withholds a value when a
  hospital has too few cases, so counts differ by measure.
- **Peer comparison.** CMS groups EDs by annual volume ({P['ed_volume']}) and publishes a national median for
  each group. *vs. peers* is a hospital's median minus its group's median; *peer percentile* ranks it among
  hospitals in the same group (100 = slowest).
- **Periods differ.** ED times cover {P['ed_time']}; left-before-seen covers {P['left_before_seen_pct']}.
- **State map** uses CMS's official state results rather than averaging hospitals.
"""
    )
