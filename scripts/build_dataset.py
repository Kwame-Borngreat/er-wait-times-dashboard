"""
Turn the raw CMS files into the three tidy tables the app reads.

    data/raw/*.csv  ->  data/processed/hospitals.csv   one row per hospital with an ED
                        data/processed/states.csv      official CMS state results
                        data/processed/national.csv    official CMS national results
                        data/processed/metadata.json   reporting periods + release dates

Every number shown in the dashboard comes straight from CMS. The only values
computed here are comparisons (a hospital's minutes above or below the
national median for EDs of its size, and its percentile among those peers).
"""

import json
import os

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
OUT = os.path.join(ROOT, "data", "processed")

ED_MEASURES = {
    "OP_18a": "ed_time_all",          # median minutes, all patients
    "OP_18b": "ed_time",              # median minutes, excl. psych & transfers (the headline CMS measure)
    "OP_18c": "ed_time_psych",        # median minutes, psychiatric / mental-health patients
    "OP_18d": "ed_time_transfer",     # median minutes before transfer to another facility
    "OP_22": "left_before_seen_pct",  # % of patients who left before being seen
    "OP_23": "head_ct_45min_pct",     # % of stroke-symptom patients with head CT read within 45 min
}
VOLUME_ORDER = ["low", "medium", "high", "very high"]
VOLUME_SUFFIX = {"low": "LOW_MIN", "medium": "MEDIUM_MIN", "high": "HIGH_MIN", "very high": "VERY_HIGH_MIN"}


# Words CMS publishes in capitals that str.title() would mangle ("Hca", "Llc", "Ahn" ...)
ACRONYMS = {
    "HCA", "AHN", "LLC", "UPMC", "CHI", "SSM", "OSF", "UNC", "UCLA", "UCSF", "UC", "USC", "MUSC", "VA",
    "NYU", "USA", "OHSU", "UT", "UAB", "UNM", "UVA", "UCHealth", "LP", "II", "III", "IV", "ER", "ED",
    "MD", "DC", "NE", "NW", "SE", "SW", "UH", "JFK", "CMC", "WVU", "OU", "KU", "LSU", "UMC", "UAMS",
    "ECU", "SUNY", "AMG", "PSL", "MCG", "HSHS", "BJC", "MedStar", "WakeMed", "OhioHealth", "TriStar", "PeaceHealth",
}
ACRONYM_LOOKUP = {a.upper(): a for a in ACRONYMS}


def tidy_name(name):
    if not isinstance(name, str):
        return name
    def fix(word):
        core = word.strip("(),.")
        fixed = ACRONYM_LOOKUP.get(core.upper())
        if fixed:
            return word.replace(core, fixed)
        if core == "Dba":
            return word.replace(core, "dba")
        if core.startswith("Mc") and len(core) > 3:
            return word.replace(core, "Mc" + core[2].upper() + core[3:])
        return word

    words = ["-".join(fix(part) for part in w.split("-")) for w in name.title().split(" ")]
    return " ".join(words).replace("'S ", "'s ")


def num(s):
    return pd.to_numeric(s.replace("Not Available", pd.NA), errors="coerce")


def main():
    os.makedirs(OUT, exist_ok=True)
    te = pd.read_csv(os.path.join(RAW, "Timely_and_Effective_Care-Hospital.csv"), dtype=str)
    gen = pd.read_csv(os.path.join(RAW, "Hospital_General_Information_2.csv"), dtype=str)
    st = pd.read_csv(os.path.join(RAW, "Timely_and_Effective_Care-State.csv"), dtype=str)
    nat = pd.read_csv(os.path.join(RAW, "Timely_and_Effective_Care-National.csv"), dtype=str)

    ed = te[te["Condition"] == "Emergency Department"].copy()

    # ---------------------------------------------------------------- hospitals
    scores = ed[ed["Measure ID"].isin(ED_MEASURES)].pivot(index="Facility ID", columns="Measure ID", values="Score")
    scores = scores.apply(num).rename(columns=ED_MEASURES)
    samples = ed[ed["Measure ID"] == "OP_18b"].set_index("Facility ID")["Sample"]
    volume = ed[ed["Measure ID"] == "EDV"].set_index("Facility ID")["Score"].replace("Not Available", pd.NA)

    hosp = gen.rename(columns={
        "Facility ID": "facility_id", "Facility Name": "name", "Address": "address", "City/Town": "city",
        "State": "state", "ZIP Code": "zip", "County/Parish": "county", "Telephone Number": "phone",
        "Hospital Type": "hospital_type", "Hospital Ownership": "ownership_detail",
        "Emergency Services": "emergency_services", "Hospital overall rating": "star_rating",
    })[["facility_id", "name", "address", "city", "state", "zip", "county", "phone",
        "hospital_type", "ownership_detail", "emergency_services", "star_rating"]]
    hosp = hosp[hosp["facility_id"].isin(ed["Facility ID"])].set_index("facility_id")
    hosp["ed_volume"] = volume
    hosp["ed_time_sample"] = num(samples)
    hosp = hosp.join(scores)
    hosp["star_rating"] = num(hosp["star_rating"]).astype("Int64")

    # Broad ownership groups for filtering (CMS publishes 12 detailed categories)
    def owner_group(o):
        if isinstance(o, str):
            if o.startswith("Voluntary non-profit"):
                return "Non-profit"
            if o == "Proprietary" or o == "Physician":
                return "For-profit"
            if o.startswith("Government") or o == "Tribal":
                return "Government"
            if o in ("Veterans Health Administration", "Department of Defense"):
                return "Federal (VA / DoD)"
        return "Other"
    hosp["ownership"] = hosp["ownership_detail"].map(owner_group)

    # Peer comparison: national median ED time for hospitals in the same volume group
    nat_ed = nat[nat["Condition"] == "Emergency Department"].set_index("Measure ID")["Score"]
    peer_bench = {v: float(nat_ed[f"OP_18b_{s}"]) for v, s in VOLUME_SUFFIX.items()}
    hosp["peer_median_ed_time"] = hosp["ed_volume"].map(peer_bench)
    hosp["minutes_vs_peers"] = hosp["ed_time"] - hosp["peer_median_ed_time"]
    hosp["peer_percentile"] = (
        hosp.groupby("ed_volume")["ed_time"].rank(pct=True, method="average") * 100
    ).round(0)  # 100 = slowest among same-size EDs
    hosp["psych_extra_minutes"] = hosp["ed_time_psych"] - hosp["ed_time"]

    hosp = hosp.reset_index()
    hosp["name"] = hosp["name"].map(tidy_name)
    hosp["city"] = hosp["city"].str.title()
    hosp["county"] = hosp["county"].str.title()
    hosp.to_csv(os.path.join(OUT, "hospitals.csv"), index=False)

    # ---------------------------------------------------------------- states
    st_ed = st[st["Condition"] == "Emergency Department"].copy()
    st_ed["Score"] = num(st_ed["Score"])
    states = st_ed.pivot(index="State", columns="Measure ID", values="Score")
    keep = {**ED_MEASURES}
    states = states[[c for c in keep if c in states.columns]].rename(columns=keep)
    counts = hosp.groupby("state").agg(
        hospitals=("facility_id", "count"),
        hospitals_reporting_ed_time=("ed_time", "count"),
    )
    states = states.join(counts).reset_index().rename(columns={"State": "state"})
    states.to_csv(os.path.join(OUT, "states.csv"), index=False)

    # ---------------------------------------------------------------- national
    nat_out = nat_ed.reset_index().rename(columns={"Measure ID": "measure_id", "Score": "score"})
    nat_out["score"] = num(nat_out["score"])
    nat_out.to_csv(os.path.join(OUT, "national.csv"), index=False)

    # ---------------------------------------------------------------- metadata
    periods = (ed[ed["Measure ID"].isin(list(ED_MEASURES) + ["EDV"])]
               .groupby("Measure ID")[["Start Date", "End Date"]].first())
    releases = {}
    rel_path = os.path.join(RAW, "releases.json")
    if os.path.exists(rel_path):
        releases = json.load(open(rel_path, encoding="utf-8"))
    meta = {
        "source": "CMS Provider Data Catalog — Hospitals (Timely and Effective Care; Hospital General Information)",
        "source_url": "https://data.cms.gov/provider-data/topics/hospitals",
        "releases": releases,
        "periods": {ED_MEASURES.get(m, "ed_volume"): f"{r['Start Date']} – {r['End Date']}" for m, r in periods.iterrows()},
        "national": {k: float(nat_ed[m]) for m, k in ED_MEASURES.items()},
        "national_peer_ed_time": peer_bench,
        "national_top10pct": {
            "ed_time": float(nat_ed["OP_18b_NINETIETH"]),
            "left_before_seen_pct": float(nat_ed["OP_22_NINETIETH"]),
        },
        "hospitals_with_ed_data": int(len(hosp)),
    }
    with open(os.path.join(OUT, "metadata.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    print(f"hospitals: {len(hosp):,} ({hosp['ed_time'].notna().sum():,} report ED time)")
    print(f"states/territories: {len(states)}")
    print("national:", meta["national"])


if __name__ == "__main__":
    main()
