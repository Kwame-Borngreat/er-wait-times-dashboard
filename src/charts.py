"""Plotly chart builders with a shared visual style."""

import json
from functools import lru_cache
from pathlib import Path

import plotly.express as px
import plotly.graph_objects as go

GEO = Path(__file__).resolve().parent.parent / "data" / "geo" / "us_states_albers.geojson"
STATE_FIPS = {
    "AL": "01", "AK": "02", "AZ": "04", "AR": "05", "CA": "06", "CO": "08", "CT": "09", "DE": "10", "DC": "11",
    "FL": "12", "GA": "13", "HI": "15", "ID": "16", "IL": "17", "IN": "18", "IA": "19", "KS": "20", "KY": "21",
    "LA": "22", "ME": "23", "MD": "24", "MA": "25", "MI": "26", "MN": "27", "MS": "28", "MO": "29", "MT": "30",
    "NE": "31", "NV": "32", "NH": "33", "NJ": "34", "NM": "35", "NY": "36", "NC": "37", "ND": "38", "OH": "39",
    "OK": "40", "OR": "41", "PA": "42", "RI": "44", "SC": "45", "SD": "46", "TN": "47", "TX": "48", "UT": "49",
    "VT": "50", "VA": "51", "WA": "53", "WV": "54", "WI": "55", "WY": "56", "PR": "72",
}


@lru_cache(maxsize=1)
def us_states_geojson():
    """Pre-projected (Albers USA, with Alaska and Hawaii insets) U.S. state outlines from us-atlas,
    built on Census cartographic boundaries. Bundled so the map never depends on a CDN."""
    return json.loads(GEO.read_text(encoding="utf-8"))

INK = "#14262E"
MUTED = "#6B7F87"
GRID = "#E4EBED"
TEAL = "#0E6E72"
CORAL = "#E0684B"
SAND = "#D9A441"
VOLUME_COLORS = {"low": "#9CC7C4", "medium": "#4FA3A0", "high": "#0E6E72", "very high": "#0A4448"}
DIVERGING = ["#0E6E72", "#7FB8B4", "#F1EEE6", "#EDA28D", "#C2452D"]


def style(fig, height=380, legend=True):
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=56, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Segoe UI, sans-serif", color=INK, size=13),
        title_font=dict(size=15),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="top", y=-0.18, x=0, title=None),
        hoverlabel=dict(bgcolor="white", font_size=12),
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False, linecolor=GRID)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=GRID)
    return fig


def histogram_with_refs(df, col, unit, refs, title, nbins=60):
    fig = px.histogram(df, x=col, nbins=nbins, color_discrete_sequence=[TEAL])
    fig.update_traces(marker_line_width=0, opacity=0.85,
                      hovertemplate=f"%{{x}} {unit}<br>%{{y}} hospitals<extra></extra>")
    for i, (label, value, color) in enumerate(refs):
        fig.add_vline(x=value, line_dash="dash", line_color=color, line_width=2,
                      annotation_text=f"{label}: {value:.0f}",
                      annotation_position="top right" if i == 0 else "top left",
                      annotation_font_color=color)
    fig.update_layout(title=title, bargap=0.05)
    fig.update_xaxes(title=f"Minutes" if unit == "min" else "Percent")
    fig.update_yaxes(title="Hospitals")
    return style(fig, legend=False)


def box_by(df, col, by, title, order=None, color_map=None):
    fig = px.box(df.dropna(subset=[col]), x=by, y=col, color=by, points=False,
                 category_orders={by: order} if order else None,
                 color_discrete_map=color_map,
                 color_discrete_sequence=[TEAL, CORAL, SAND, "#3B5B92", "#7A9E7E"])
    fig.update_layout(title=title)
    fig.update_xaxes(title=None)
    fig.update_yaxes(title="Minutes")
    return style(fig, legend=False)


def state_map(states, col, label, unit, lower_is_better):
    """Choropleth drawn as filled shapes on a plain chart (no geo subplot, so no map tiles to fetch)."""
    from plotly.colors import sample_colorscale

    scale = DIVERGING if lower_is_better else DIVERGING[::-1]
    d = states.dropna(subset=[col]).set_index("state")
    by_fips = {STATE_FIPS[st]: (st, row) for st, row in d.iterrows() if st in STATE_FIPS}
    lo, hi = d[col].min(), d[col].max()
    fig = go.Figure()
    for feat in us_states_geojson()["features"]:
        geom = feat["geometry"]
        polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        xs, ys = [], []
        for poly in polys:
            ring = poly[0]  # outer ring is enough at this scale
            xs += [pt[0] for pt in ring] + [None]
            ys += [pt[1] for pt in ring] + [None]
        hit = by_fips.get(feat["id"])
        if hit:
            st, row = hit
            t = 0.5 if hi == lo else (row[col] - lo) / (hi - lo)
            fill = sample_colorscale(scale, [t])[0]
            text = f"<b>{feat['properties']['name']}</b><br>{row[col]:.0f} {unit}<br>{int(row['hospitals'])} hospitals"
        else:
            fill, text = "#E4EBED", f"<b>{feat['properties']['name']}</b><br>not reported"
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", fill="toself", fillcolor=fill,
                                 line=dict(color="white", width=0.8), hoveron="fills",
                                 text=text, hoverinfo="text", showlegend=False))
    # invisible trace that carries the color bar
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", showlegend=False, hoverinfo="skip",
                             marker=dict(colorscale=scale, cmin=lo, cmax=hi, color=[lo],
                                         colorbar=dict(title=unit, thickness=12, len=0.7))))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False, autorange="reversed", scaleanchor="x", scaleratio=1)
    fig.update_layout(title=label)
    return style(fig, height=500, legend=False)


def ranked_bars(df, value_col, label_col, title, unit, reference=None, height=None):
    df = df.sort_values(value_col)
    fig = go.Figure(go.Bar(
        x=df[value_col], y=df[label_col], orientation="h",
        marker_color=[CORAL if reference is not None and v > reference else TEAL for v in df[value_col]],
        hovertemplate=f"%{{y}}<br>%{{x:.0f}} {unit}<extra></extra>",
    ))
    if reference is not None:
        fig.add_vline(x=reference, line_dash="dash", line_color=MUTED,
                      annotation_text=f"U.S. {reference:.0f}", annotation_position="top")
    fig.update_layout(title=title)
    fig.update_xaxes(title=unit)
    fig.update_yaxes(title=None, tickfont=dict(size=11))
    return style(fig, height=height or max(380, 18 * len(df) + 80), legend=False)


def diverging_bars(df, value_col, label_col, title, best_on_top=False):
    # Plotly draws the first row at the bottom, so sort so the most extreme bar lands on top.
    df = df.sort_values(value_col, ascending=not best_on_top)
    fig = go.Figure(go.Bar(
        x=df[value_col], y=df[label_col], orientation="h",
        marker_color=[TEAL if v < 0 else CORAL for v in df[value_col]],
        customdata=df[["ed_time", "peer_median_ed_time", "ed_volume"]].astype(str),
        hovertemplate=("%{y}<br>%{customdata[0]} min vs %{customdata[1]} min for "
                       "%{customdata[2]}-volume EDs<br>%{x:+.0f} min<extra></extra>"),
    ))
    fig.update_layout(title=title)
    fig.update_xaxes(title="Minutes vs. same-size EDs")
    fig.update_yaxes(title=None, tickfont=dict(size=11))
    return style(fig, height=max(380, 22 * len(df) + 90), legend=False)


def scatter_wait_vs_lwbs(df):
    d = df.dropna(subset=["ed_time", "left_before_seen_pct", "ed_volume"])
    fig = px.scatter(d, x="ed_time", y="left_before_seen_pct", color="ed_volume",
                     color_discrete_map=VOLUME_COLORS, opacity=0.6,
                     category_orders={"ed_volume": list(VOLUME_COLORS)},
                     hover_name="label",
                     hover_data={"ed_time": ":.0f", "left_before_seen_pct": ":.0f", "ed_volume": True},
                     labels={"ed_time": "Median time in ED (min)",
                             "left_before_seen_pct": "Left before being seen (%)",
                             "ed_volume": "ED volume"})
    fig.update_traces(marker=dict(size=6, line=dict(width=0)))
    # CMS rounds OP-22 to whole percents, so overlay the average per 20-minute band to show the trend.
    bands = (d.assign(band=(d["ed_time"] // 20) * 20 + 10)
               .groupby("band").filter(lambda g: len(g) >= 15)
               .groupby("band")["left_before_seen_pct"].mean().reset_index())
    fig.add_trace(go.Scatter(x=bands["band"], y=bands["left_before_seen_pct"], mode="lines+markers",
                             line=dict(color=CORAL, width=3), marker=dict(size=7, color=CORAL),
                             name="Average per 20-min band",
                             hovertemplate="%{x:.0f} min: %{y:.1f}% left<extra></extra>"))
    fig.update_layout(title="Longer waits, more walk-outs")
    return style(fig, height=420)


def psych_scatter(df):
    d = df.dropna(subset=["ed_time", "ed_time_psych"])
    d = d[d["ed_time_psych"] <= 1200]  # a handful of extreme outliers would flatten the chart
    fig = px.scatter(d, x="ed_time", y="ed_time_psych", color="ed_volume",
                     color_discrete_map=VOLUME_COLORS, opacity=0.55,
                     category_orders={"ed_volume": list(VOLUME_COLORS)},
                     hover_name="label",
                     labels={"ed_time": "All other patients (min)", "ed_time_psych": "Mental-health patients (min)",
                             "ed_volume": "ED volume"})
    lim = max(d["ed_time"].max(), 600)
    fig.add_trace(go.Scatter(x=[0, lim], y=[0, lim], mode="lines", line=dict(color=MUTED, dash="dot"),
                             name="Equal wait", hoverinfo="skip"))
    fig.update_traces(selector=dict(mode="markers"), marker=dict(size=6, line=dict(width=0)))
    fig.update_layout(title="Almost every hospital keeps mental-health patients longer")
    return style(fig, height=440)


def comparison_bars(rows, unit, title):
    labels = [r[0] for r in rows]
    values = [r[1] for r in rows]
    colors = [CORAL, TEAL, "#7FB8B4", "#B9CFD2"][: len(rows)]
    fig = go.Figure(go.Bar(x=values, y=labels, orientation="h", marker_color=colors,
                           text=[f"{v:.0f}" if v == v else "n/a" for v in values], textposition="outside",
                           hovertemplate=f"%{{y}}: %{{x:.0f}} {unit}<extra></extra>"))
    fig.update_layout(title=title)
    fig.update_yaxes(autorange="reversed", title=None)
    top = max([v for v in values if v == v] or [1])
    fig.update_xaxes(title=unit, range=[0, top * 1.15])
    return style(fig, height=250, legend=False)
