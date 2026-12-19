"""Turn the four archived Excel workbooks of Arias-Sanchez et al. (2024) into tidy
CSV tables under results/tables/.

Every sheet is read read-only; raw files are never modified. The script writes an
input manifest with SHA-256 hashes and row counts, and pre-shapes the per-contrast
CSV files consumed by the sci-repro-viz CLI (`groups`, `trend`, `compare`).
"""
import csv
import hashlib
import json
import os

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJ = ROOT
RAW = os.path.join(PROJ, "raw")
TAB = os.path.join(PROJ, "results", "tables")
os.makedirs(TAB, exist_ok=True)

SPECIES = {
    "1w": ("Sw", "Staphylococcus warneri"),
    "1": ("At1", "Agrobacterium tumefaciens MWF001"),
    "2": ("Ct", "Comamonas testosteroni"),
    "3": ("Ml", "Microbacterium liquefaciens"),
    "101": ("Af", "Alcaligenes faecalis"),
    "103": ("Ac", "Aeromonas caviae"),
    "108": ("Ea", "Enterococcus avium"),
    "109": ("Kp", "Klebsiella pneumoniae"),
    "114": ("Pf", "Pseudomonas fulva"),
    "119": ("Pr", "Providencia rettgeri"),
    "122": ("At2", "Agrobacterium tumefaciens C58"),
}
EXPECTED_SPECIES = ["Pf", "Ct", "At1", "Af", "Ea", "At2", "Ac", "Sw", "Pr", "Kp", "Ml"]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_csv(path, rows, fields):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    print("wrote", os.path.relpath(path, PROJ), len(rows), "rows")


# --------------------------------------------------------------------------- #
# 1. evolution experiment
# --------------------------------------------------------------------------- #
def build_evolution():
    src = os.path.join(RAW, "evolutionexperiment.xlsx")
    df = pd.read_excel(src, sheet_name="evolutionexperiment")
    df["is_control"] = (df["community_identity"] == "0_0_0_0").astype(int)
    df["extinction_nsp"] = df["extinction_nsp"].fillna(0).astype(int)
    df["contamination_nsp"] = df["contamination_nsp"].fillna(0).astype(int)
    df["sp_richness_real"] = df["sp_richness_real"].fillna(0).astype(int)

    tubes = []
    for _, r in df.iterrows():
        tubes.append({
            "round": int(r["round"]),
            "treatment": "Selection" if r["selection_treatment"] == "Selection" else "Random",
            "tube": int(r["tube"]),
            "community_identity": r["community_identity"],
            "is_control": int(r["is_control"]),
            "cod_day4_control": round(float(r["cod_day4_control"]), 4),
            "cod_day4": round(float(r["cod_day4"]), 4),
            "degradation_percent": round(float(r["degradation_percent"]), 6),
            "rank_cod": int(r["Rank_CODonly"]),
            "disassembly_agar": int(r["disassembly_agar"]),
            "selectedfortransfer": int(r["selectedfortransfer"]),
            "extinction_nsp": int(r["extinction_nsp"]),
            "contamination_nsp": int(r["contamination_nsp"]),
            "sp_richness_real": int(r["sp_richness_real"]),
        })
    write_csv(os.path.join(TAB, "tubes.csv"), tubes, list(tubes[0].keys()))

    comm = pd.DataFrame(tubes)
    comm = comm[comm["is_control"] == 0].copy()

    # per-round top-x summaries, x = 1..10
    topn_rows = []
    topx_values = []
    for (rnd, tr), g in comm.groupby(["round", "treatment"]):
        vals = np.sort(g["degradation_percent"].to_numpy())[::-1]
        for x in range(1, 11):
            sub = vals[:x]
            topn_rows.append({
                "round": int(rnd), "treatment": tr, "x": x, "n_communities": int(vals.size),
                "mean": round(float(sub.mean()), 4),
                "sd": round(float(sub.std(ddof=1)), 4) if x > 1 else "",
                "median": round(float(np.median(sub)), 4),
                "min": round(float(sub.min()), 4), "max": round(float(sub.max()), 4),
            })
    write_csv(os.path.join(TAB, "topn_by_round.csv"), topn_rows, list(topn_rows[0].keys()))

    top5 = [r for r in topn_rows if r["x"] == 5]
    write_csv(os.path.join(TAB, "top5_rounds.csv"), top5, list(top5[0].keys()))

    # contrast inputs (primary)
    def top_values(rnd, tr, x=5):
        g = comm[(comm["round"] == rnd) & (comm["treatment"] == tr)]
        return sorted(g["degradation_percent"].nlargest(x).tolist(), reverse=True)

    contrast_defs = [
        ("c_r0sel_vs_r18sel.csv", "round0_selection", top_values(0, "Selection"), "round18_selection", top_values(18, "Selection")),
        ("c_r18sel_vs_r18rand.csv", "round18_selection", top_values(18, "Selection"), "round18_random", top_values(18, "Random")),
        ("c_r0sel_vs_r18rand.csv", "round0_selection", top_values(0, "Selection"), "round18_random", top_values(18, "Random")),
    ]
    for fn, la, va, lb, vb in contrast_defs:
        rows = [{"group": la, "value": round(v, 6)} for v in va] + [{"group": lb, "value": round(v, 6)} for v in vb]
        write_csv(os.path.join(TAB, fn), rows, ["group", "value"])

    # sensitivity: top-x means for the three key groups -> contrast files for x = 1..10
    groups = {"round0_selection": (0, "Selection"), "round18_selection": (18, "Selection"), "round18_random": (18, "Random")}
    sens = []
    for x in range(1, 11):
        raw = {}
        for gname, (rnd, tr) in groups.items():
            vals = top_values(rnd, tr, x)
            raw[gname] = vals
            sens.append({"x": x, "group": gname, "value": round(float(np.mean(vals)), 6)})
        write_csv(os.path.join(TAB, "sensitivity", "x%02d_sel_vs_initial.csv" % x),
                  [{"group": "round0_selection", "value": round(v, 6)} for v in raw["round0_selection"]] +
                  [{"group": "round18_selection", "value": round(v, 6)} for v in raw["round18_selection"]],
                  ["group", "value"])
        write_csv(os.path.join(TAB, "sensitivity", "x%02d_sel_vs_random.csv" % x),
                  [{"group": "round18_random", "value": round(v, 6)} for v in raw["round18_random"]] +
                  [{"group": "round18_selection", "value": round(v, 6)} for v in raw["round18_selection"]],
                  ["group", "value"])
    write_csv(os.path.join(TAB, "topx_means.csv"), sens, ["x", "group", "value"])

    # extinctions / contaminations per round (community tubes only)
    ext_rows = []
    for rnd in range(19):
        rec = {"round": rnd}
        for tr in ("Selection", "Random"):
            g = comm[(comm["round"] == rnd) & (comm["treatment"] == tr)]
            rec["%s_ext_events" % tr] = int(g["extinction_nsp"].sum())
            rec["%s_cont_events" % tr] = int(g["contamination_nsp"].sum())
            rec["%s_tubes_with_ext" % tr] = int((g["extinction_nsp"] > 0).sum())
            rec["%s_tubes_with_cont" % tr] = int((g["contamination_nsp"] > 0).sum())
        ext_rows.append(rec)
    fields = ["round"] + ["%s_%s" % (t, k) for t in ("Selection", "Random")
                          for k in ("ext_events", "cont_events", "tubes_with_ext", "tubes_with_cont")]
    write_csv(os.path.join(TAB, "events_per_round.csv"), ext_rows, fields)
    for metric, fn in (("ext_events", "c_ext_events_per_round.csv"), ("cont_events", "c_cont_events_per_round.csv")):
        rows = []
        for r in ext_rows:
            rows.append({"group": "Selection", "value": r["Selection_" + metric]})
            rows.append({"group": "Random", "value": r["Random_" + metric]})
        write_csv(os.path.join(TAB, fn), rows, ["group", "value"])

    # species representation: last 5 rounds (14-18), plated communities (disassembly_agar == 1)
    cf_cols = [c for c in df.columns if c.startswith("cfuml_")]
    pres_rows = []
    last = df[(df.is_control == 0) & (df["round"] >= 14) & (df["disassembly_agar"] == 1)]
    counts = {}
    for tr in ("Selection", "Random"):
        g = last[last["selection_treatment"] == tr]
        for c in cf_cols:
            code = c.replace("cfuml_", "")
            counts[(tr, code)] = int((g[c].fillna(0) > 0).sum())
        for c in cf_cols:
            code = c.replace("cfuml_", "")
            short, full = SPECIES[code]
            pres_rows.append({"treatment": tr, "species_code": code, "species": short,
                              "present_count": counts[(tr, code)], "n_plated": int(len(g)),
                              "pct": round(100.0 * counts[(tr, code)] / len(g), 2)})
    all_counts = np.array([r["present_count"] for r in pres_rows], dtype=float)
    exp_count = len(last[last["selection_treatment"] == "Selection"]) * 4.0 / 11.0
    sd_counts = float(all_counts.std(ddof=1))
    for r in pres_rows:
        r["expected_count"] = round(exp_count, 2)
        if r["present_count"] > exp_count + sd_counts:
            r["flag"] = "over"
        elif r["present_count"] < exp_count - sd_counts:
            r["flag"] = "under"
        else:
            r["flag"] = "within"
    write_csv(os.path.join(TAB, "species_representation.csv"), pres_rows,
              ["treatment", "species", "species_code", "present_count", "n_plated", "pct",
               "expected_count", "flag"])
    return {"expected_count": round(exp_count, 2), "sd_counts": round(sd_counts, 2),
            "n_plated_per_treatment": int(len(last) / 2)}


# --------------------------------------------------------------------------- #
# 2. free-rider experiment
# --------------------------------------------------------------------------- #
def build_freerider():
    f = pd.read_excel(os.path.join(RAW, "freerider.xlsx"), sheet_name="freerider")
    f = f.dropna(subset=["Degradation"]).copy()
    name_map = {"Ct,Af,Ac,Ea": "Ct+Af+Ac+Ea", "Ct,Af,Ea": "Ct+Af+Ea", "Af,Ac,Ea": "Af+Ac+Ea"}
    rows = []
    for _, r in f[f["Culture 2"].isin(name_map)].iterrows():
        rows.append({"culture": name_map[r["Culture 2"]], "tube": int(r["Tube"]),
                     "degradation": round(float(r["Degradation"]), 4)})
    # keep only the three focal cultures of Fig. 3c
    rows = [r for r in rows if r["culture"] in name_map.values()]
    write_csv(os.path.join(TAB, "freerider.csv"), rows, ["culture", "tube", "degradation"])
    q = [r for r in rows if r["culture"] == "Ct+Af+Ac+Ea"]
    for other, fn in (("Ct+Af+Ea", "c_freerider_removeAc.csv"), ("Af+Ac+Ea", "c_freerider_dropCt.csv")):
        o = [r for r in rows if r["culture"] == other]
        write_csv(os.path.join(TAB, fn),
                  [{"group": "Ct+Af+Ac+Ea", "value": r["degradation"]} for r in q] +
                  [{"group": other, "value": r["degradation"]} for r in o], ["group", "value"])


# --------------------------------------------------------------------------- #
# 3. mono-culture degradation and growth (interactions.xlsx)
# --------------------------------------------------------------------------- #
def build_mono():
    c = pd.read_excel(os.path.join(RAW, "interactions.xlsx"), sheet_name="CFUsCODs")
    c["deg"] = (1.0 - c["CODD3"] / c["CODD3Control"]) * 100.0
    mono = c[c["NumberOfSpecies"] == 1].copy()
    wells = []
    for _, r in mono.iterrows():
        code = str(r["FocalSpecies"])
        if code not in SPECIES:
            continue
        short, full = SPECIES[code]
        d = r["deg"]
        wells.append({
            "species_code": code, "species": short, "species_full": full,
            "treatment": r["Treatment"], "biorep": int(r["BioRep"]), "techrep": int(r["TechRep"]),
            "experimenter": r["Experimenter"],
            "cod_d3_control": r["CODD3Control"], "cod_d3": r["CODD3"],
            "degradation": round(float(d), 4) if pd.notna(d) else "",
            "cfu_d3": float(r["CFUD3"]) if pd.notna(r["CFUD3"]) else "",
            "log10_cfu_d3": round(float(np.log10(r["CFUD3"])), 4) if pd.notna(r["CFUD3"]) and r["CFUD3"] > 0 else "",
        })
    write_csv(os.path.join(TAB, "mono_wells.csv"), wells, list(wells[0].keys()))

    agg = []
    for (code, tr), g in pd.DataFrame(wells).groupby(["species_code", "treatment"]):
        short, full = SPECIES[code]
        v = pd.to_numeric(g["degradation"], errors="coerce").dropna().to_numpy(float)
        agg.append({"species_code": code, "species": short, "species_full": full, "treatment": tr,
                    "n": int(v.size), "mean": round(float(v.mean()), 4),
                    "sd": round(float(v.std(ddof=1)), 4) if v.size > 1 else ""})
    write_csv(os.path.join(TAB, "mono_degradation.csv"), agg,
              ["species_code", "species", "species_full", "treatment", "n", "mean", "sd"])
    write_csv(os.path.join(TAB, "species_reference.csv"),
              [{"species_code": k, "species": v[0], "species_full": v[1]} for k, v in SPECIES.items()],
              ["species_code", "species", "species_full"])


# --------------------------------------------------------------------------- #
# 4. comparison with Piccardi et al. 2019
# --------------------------------------------------------------------------- #
def build_piccardi():
    p = pd.read_excel(os.path.join(RAW, "comparison_Piccardietal.xlsx"), sheet_name="Degradation")
    rows = [{"experiment": str(r["Experiment"]).strip(), "degradation": round(float(r["Degradation"]), 4)}
            for _, r in p.iterrows() if pd.notna(r["Degradation"])]
    write_csv(os.path.join(TAB, "piccardi_degradation.csv"), rows, ["experiment", "degradation"])
    best = [r for r in rows if r["experiment"] == "Best"]
    pic = [r for r in rows if r["experiment"].startswith("Piccardi")]
    w18 = [r for r in rows if r["experiment"] == "Week 18"]
    w0 = [r for r in rows if r["experiment"] == "Week 0"]
    write_csv(os.path.join(TAB, "c_best_vs_piccardi.csv"),
              [{"group": "best_community", "value": r["degradation"]} for r in best] +
              [{"group": "piccardi2019", "value": r["degradation"]} for r in pic], ["group", "value"])
    write_csv(os.path.join(TAB, "c_week18_vs_week0.csv"),
              [{"group": "week18", "value": r["degradation"]} for r in w18] +
              [{"group": "week0", "value": r["degradation"]} for r in w0], ["group", "value"])


def main():
    info = {"evolution": build_evolution()}
    build_freerider()
    build_mono()
    build_piccardi()

    manifest = []
    for fn in sorted(os.listdir(RAW)):
        p = os.path.join(RAW, fn)
        manifest.append({"file": fn, "bytes": os.path.getsize(p), "sha256": sha256(p)})
    write_csv(os.path.join(TAB, "input_manifest.csv"), manifest, ["file", "bytes", "sha256"])
    with open(os.path.join(TAB, "prepare_info.json"), "w", encoding="utf-8") as fh:
        json.dump(info, fh, indent=2)
    print(json.dumps(info))


if __name__ == "__main__":
    main()
