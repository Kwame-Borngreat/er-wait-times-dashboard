"""Data loading, filtering and measure definitions for the dashboard."""

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import streamlit as st

DATA = Path(__file__).resolve().parent.parent / "data" / "processed"

VOLUME_ORDER = ["low", "medium", "high", "very high"]


@dataclass(frozen=True)
class Measure:
    key: str
    cms_id: str
    label: str
    short: str
    unit: str            # "min" or "%"
    lower_is_better: bool
    description: str


MEASURES = {
    m.key: m for m in [
        Measure("ed_time", "OP-18b", "Median time in the ED", "ED time", "min", True,
                "Median minutes from arrival to departure, excluding psychiatric/mental-health "
                "patients and transfers. CMS's headline ED wait measure."),
        Measure("ed_time_all", "OP-18a", "Median time in the ED (all patients)", "ED time, all", "min", True,
                "Same as OP-18b but including psychiatric patients and transfers."),
        Measure("ed_time_psych", "OP-18c", "Median ED time, mental-health patients", "Psych ED time", "min", True,
                "Median minutes in the ED for psychiatric/mental-health patients."),
        Measure("ed_time_transfer", "OP-18d", "Median ED time before transfer", "Transfer ED time", "min", True,
                "Median minutes in the ED before being transferred to another facility."),
        Measure("left_before_seen_pct", "OP-22", "Left before being seen", "Left before seen", "%", True,
                "Percentage of ED patients who left before a provider saw them."),
        Measure("head_ct_45min_pct", "OP-23", "Stroke head CT within 45 min", "Head CT ≤45 min", "%", False,
                "Percentage of patients arriving with stroke symptoms whose brain-scan results were "
                "read within 45 minutes of arrival."),
    ]
}


@st.cache_data
def load():
    hosp = pd.read_csv(DATA / "hospitals.csv", dtype={"facility_id": str, "zip": str})
    hosp["ed_volume"] = pd.Categorical(hosp["ed_volume"], categories=VOLUME_ORDER, ordered=True)
    hosp["star_rating"] = hosp["star_rating"].astype("Int64")
    hosp["label"] = hosp["name"] + " — " + hosp["city"] + ", " + hosp["state"]
    short = hosp["name"].where(hosp["name"].str.len() <= 34, hosp["name"].str[:32].str.rstrip() + "…")
    hosp["short_label"] = short + ", " + hosp["state"]
    states = pd.read_csv(DATA / "states.csv")
    national = pd.read_csv(DATA / "national.csv").set_index("measure_id")["score"]
    meta = json.loads((DATA / "metadata.json").read_text(encoding="utf-8"))
    return hosp, states, national, meta


def apply_filters(hosp, states_sel, types_sel, owners_sel, volumes_sel, stars_sel):
    out = hosp
    if states_sel:
        out = out[out["state"].isin(states_sel)]
    if types_sel:
        out = out[out["hospital_type"].isin(types_sel)]
    if owners_sel:
        out = out[out["ownership"].isin(owners_sel)]
    if volumes_sel:
        out = out[out["ed_volume"].isin(volumes_sel)]
    if stars_sel:
        stars = [int(s[0]) for s in stars_sel if s[0].isdigit()]
        keep = out["star_rating"].isin(stars)
        if "Not rated" in stars_sel:
            keep = keep | out["star_rating"].isna()
        out = out[keep]
    return out


def fmt(value, unit):
    if value is None or pd.isna(value):
        return "—"
    return f"{value:,.0f} min" if unit == "min" else f"{value:,.0f}%"
