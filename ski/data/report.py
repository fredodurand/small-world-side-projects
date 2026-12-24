"""Completeness report of the ski indexes: what is there, with which basis, by country and lift class.

Reads the built indexes, never the raw downloads. Writes `report/completeness.json` (the numbers) and
`report/completeness.md` (the same numbers as tables). Shares are strings with three decimals.

Usage:
    python3 ski/data/report.py                 both countries, from the work directory
    python3 ski/data/report.py --countries us
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import common
import crosswalk
import index as ski_index
import model
import pilots

REPORT_SCHEMA = "swside.ski-report/1"
REPORT_DIR = common.LANE_DIR / "report"
OBSERVATIONS = common.LANE_DIR / "observations" / "us-funiculars.json"

# The registry join rate measured by hand (ski/DATA-SOURCES.md section 2): 2,542 of 3,344 rows.
HAND_MEASURED_JOIN_RATE = "0.760"

# A lift counts as "all towers mapped" when it has pylons and no gap between neighbouring supports (the two
# ends count as supports) is longer than this. An estimate, to confirm on lifts whose towers are known to be
# complete: spans beyond 400 m exist on gondolas and tramways, so those classes will be under-counted.
MAX_PLAUSIBLE_SPAN_M = 400.0

ATTRIBUTES = ("class", "occupancy", "capacity", "duration", "speed", "grip", "year", "maker")
OPERATING = "operating"


def share(part: int, whole: int) -> str:
    return common.fixed(part / whole, 3) if whole else "n/a"


def _status(rec) -> str:
    return rec["tags"].get("openskidata:status", OPERATING)


def _best(bases) -> str | None:
    return "mapped" if "mapped" in bases else "inferred" if "inferred" in bases else None


def lift_facts(way: dict, links: list[tuple[str, dict]]) -> dict:
    """For one lift: the resolved class label and, per attribute, the basis with which it is known (or None).

    `links`: (crosswalk basis, registry row) for each registry row joined to the lift. An attribute read from
    the registry through an inferred crosswalk is itself `inferred`: the field is official, the link is not.
    """
    tags = way["tags"]
    tagged = model.lift_class_from_tags(tags)
    link_bases = [b for b, _row in links]
    facts = {}

    def from_registry(field):
        return _best([b for b, row in links if row["fields"].get(field) not in (None, "", "0")])

    reg_class = None
    for want in ("mapped", "inferred"):
        for b, row in links:
            if b == want and row["lift_class"]["value"] and reg_class is None:
                reg_class = (row["lift_class"]["value"],
                             "mapped" if b == "mapped" and row["lift_class"]["basis"] == "mapped" else "inferred")
    # A class tagged on the map and a class read from the registry are both `mapped`; the registry says more
    # (grip, hanger), so it names the class when both exist. A registry class that is itself a default
    # (basis `inferred`) gives way to a tag that decides the class.
    if tagged["value"] and (reg_class is None or reg_class[1] != "mapped"):
        label, facts["class"] = tagged["value"], "mapped"
    elif reg_class:
        label, facts["class"] = reg_class
    else:
        label, facts["class"] = f"{tagged['group']} (class not mapped)", None
    facts["occupancy"] = "mapped" if tags.get("aerialway:occupancy") else None
    facts["capacity"] = "mapped" if tags.get("aerialway:capacity") else from_registry("capacity_up_pph")
    facts["duration"] = "mapped" if (tags.get("aerialway:duration") or tags.get("openskidata:duration_s")) else None
    facts["speed"] = from_registry("speed_up_m_s")
    facts["grip"] = "mapped" if tags.get("aerialway:detachable") else _best(link_bases)
    facts["year"] = "mapped" if tags.get("start_date") else from_registry("year")
    facts["maker"] = "mapped" if tags.get("manufacturer") else from_registry("manufacturer")
    return {"label": label, "group": tagged["group"], "facts": facts}


def tower_facts(way: dict, max_span_m: float = MAX_PLAUSIBLE_SPAN_M) -> dict:
    nodes = way["nodes"]
    supports = [0] + [i for i, n in enumerate(nodes) if len(n) > 3 and n[3].get("aerialway") == "pylon"
                      and 0 < i < len(nodes) - 1] + [len(nodes) - 1]
    pylons = sum(1 for n in nodes if len(n) > 3 and n[3].get("aerialway") == "pylon")
    gaps = [model.polyline_m(nodes[a:b + 1]) for a, b in zip(supports, supports[1:])]
    return {"pylons": pylons, "complete": bool(pylons) and max(gaps) <= max_span_m}


def country_report(index: ski_index.Index) -> dict:
    meta = index.meta
    info = json.loads((index.dir / "build-info.json").read_text(encoding="utf-8"))
    have_towers = meta["layers"]["towers"]
    backbone = "osm" if meta["backbone"] == "osm" else "openskidata"

    rows, lifts, bd_lines, areas_of = {}, [], [], {}
    pistes = {u: {"count": 0, "difficulty": 0, "grooming": 0, "snowmaking_tagged": 0, "snowmaking_yes": 0,
                  "area_geometry": 0} for u in ("downhill", "nordic", "other")}
    areas = {"total": 0, "with_geometry": 0, "without_geometry": 0, "operating_downhill": 0,
             "operating_downhill_with_geometry": 0, "operating_downhill_by_source": {}}
    typed = {}
    xw_of: dict[tuple, list] = {}
    for rec in index.all_records():
        kind = rec["kind"]
        if kind == "row":
            rows[rec["id"]] = rec
        elif kind == "crosswalk":
            if rec["b"][0] == "cairn":
                xw_of.setdefault((rec["a"][0], rec["a"][2]), []).append((rec["basis"], rec["b"][2]))
        else:
            t = rec.get("type")
            if t:
                typed[f"{rec['ns']}.{t}"] = typed.get(f"{rec['ns']}.{t}", 0) + 1
            if kind == "way" and rec["ns"] == "bdtopo":
                bd_lines.append(rec)
            elif kind == "way" and t == "lift" and rec["ns"] == backbone:
                lifts.append(rec)
            elif t == "piste":
                uses = rec["tags"].get("piste:type", "").split(";")
                p = pistes["downhill" if "downhill" in uses else "nordic" if "nordic" in uses else "other"]
                p["count"] += 1
                p["difficulty"] += 1 if rec["tags"].get("piste:difficulty") else 0
                p["grooming"] += 1 if rec["tags"].get("piste:grooming") else 0
                p["snowmaking_tagged"] += 1 if rec["tags"].get("snowmaking") else 0
                p["snowmaking_yes"] += 1 if rec["tags"].get("snowmaking") == "yes" else 0
                p["area_geometry"] += 1 if rec["tags"].get("area") == "yes" else 0
            elif t == "resort_area" and rec["ns"] == "openskidata":
                areas["total"] += 1
                geom = rec["tags"].get("openskidata:geometry") == "area"
                areas["with_geometry" if geom else "without_geometry"] += 1
                if _status(rec) == OPERATING and "downhill" in rec["tags"].get("openskidata:activities", "").split(";"):
                    areas["operating_downhill"] += 1
                    areas["operating_downhill_with_geometry"] += 1 if geom else 0
                    src = rec["tags"].get("openskidata:source", "unknown")
                    by_src = areas["operating_downhill_by_source"]
                    by_src[src] = by_src.get(src, 0) + 1
                for m in rec["members"]:
                    if m["role"] == "lift":
                        areas_of.setdefault((m["ref"][0], m["ref"][2]), []).append(rec["id"])

    by_status: dict[str, int] = {}
    by_class: dict[str, dict] = {}
    for way in lifts:
        status = _status(way)
        by_status[status] = by_status.get(status, 0) + 1
        if status != OPERATING:
            continue
        links = [(b, rows[rid]) for b, rid in xw_of.get((way["ns"], way["id"]), [])]
        f = lift_facts(way, links)
        c = by_class.setdefault(f["label"], {
            "lifts": 0, "in_a_ski_area": 0, "length_km": 0.0, "pylons": 0, "with_pylons": 0,
            "all_towers_mapped": 0, "length_with_pylons_km": 0.0,
            **{a: {"mapped": 0, "inferred": 0} for a in ATTRIBUTES}})
        c["lifts"] += 1
        c["in_a_ski_area"] += 1 if areas_of.get((way["ns"], way["id"])) else 0
        length = model.polyline_m(way["nodes"]) / 1000.0
        c["length_km"] += length
        for a in ATTRIBUTES:
            if f["facts"][a]:
                c[a][f["facts"][a]] += 1
        if have_towers:
            t = tower_facts(way)
            c["pylons"] += t["pylons"]
            if t["pylons"]:
                c["with_pylons"] += 1
                c["length_with_pylons_km"] += length
            c["all_towers_mapped"] += 1 if t["complete"] else 0

    def finish(c):
        n = c["lifts"]
        out = {"lifts": n, "in_a_ski_area": c["in_a_ski_area"], "length_km": common.fixed(c["length_km"], 1)}
        for a in ATTRIBUTES:
            out[a] = {"mapped": c[a]["mapped"], "inferred": c[a]["inferred"],
                      "share": share(c[a]["mapped"] + c[a]["inferred"], n)}
        if have_towers:
            out["towers"] = {"lifts_with_pylons": c["with_pylons"], "share_with_pylons": share(c["with_pylons"], n),
                             "lifts_all_towers_mapped": c["all_towers_mapped"],
                             "share_all_towers_mapped": share(c["all_towers_mapped"], n),
                             "pylons": c["pylons"],
                             "pylons_per_km": (common.fixed(c["pylons"] / c["length_with_pylons_km"], 2)
                                               if c["length_with_pylons_km"] else "n/a")}
        else:
            out["towers"] = None
        return out

    total = {"lifts": 0, "in_a_ski_area": 0, "length_km": 0.0, "pylons": 0, "with_pylons": 0,
             "all_towers_mapped": 0, "length_with_pylons_km": 0.0,
             **{a: {"mapped": 0, "inferred": 0} for a in ATTRIBUTES}}
    for c in by_class.values():
        for k, v in c.items():
            if isinstance(v, dict):
                for b in v:
                    total[k][b] += v[b]
            else:
                total[k] += v

    out = {
        "snapshot": meta["snapshot"], "backbone": meta["backbone"], "layers": meta["layers"],
        "inputs": meta["inputs"], "record_counts": meta["counts"], "omitted": meta["omitted"],
        "openskidata_lift_features": {k: info.get("openskidata", {}).get(k) for k in
                                      ("lifts_in_country", "lift_status", "lift_types", "lift_types_operating")},
        "lifts": {
            "total": len(lifts), "by_status": by_status, "operating": by_status.get(OPERATING, 0),
            "by_class": {k: finish(by_class[k]) for k in sorted(by_class)}, "all_classes": finish(total),
            "towers_note": None if have_towers else
            "not available: pylons come from OpenStreetMap extracts only, and none was read for this index",
        },
        "pistes": {u: {**p, "share_difficulty": share(p["difficulty"], p["count"]),
                       "share_grooming": share(p["grooming"], p["count"]),
                       "share_snowmaking_tagged": share(p["snowmaking_tagged"], p["count"]),
                       "share_area_geometry": share(p["area_geometry"], p["count"])}
                   for u, p in pistes.items()},
        "ski_areas": areas,
        "snow_guns": typed.get("osm.snow_gun") if meta["layers"]["snow_guns"] else None,
        "openskidata_crosscheck": crosscheck(info, lifts, meta),
    }
    if "crosswalk" in info:
        out["registry"] = registry_report(info["crosswalk"], lifts, list(rows.values()), bd_lines, areas_of)
    if meta["country"] == "us":
        out["funiculars"] = funicular_report(index, lifts, areas_of)
    return out


def registry_report(stats: dict, lifts, rows, bd_lines, areas_of) -> dict:
    n = stats["rows"]
    by_cat = {}
    for code in sorted(stats["by_category"]):
        c = stats["by_category"][code]
        by_cat[code] = {**c, "share_by_number": share(c["mapped"], c["rows"]),
                        "share_joined": share(c["mapped"] + c["inferred"], c["rows"]),
                        "share_with_bdtopo_line": share(c["bdtopo"], c["rows"])}
    by_number = stats["rows_joined_by_number"]
    out = {k: v for k, v in stats.items() if k != "by_category"}
    out.update({
        "by_category": by_cat,
        "join_rate_by_number": share(by_number, n),
        "join_rate_with_inferred": share(stats["rows_joined_to_a_map_lift"], n),
        "share_with_map_lift_or_bdtopo_line": share(stats["rows_with_map_lift_or_bdtopo"], n),
        "hand_measured_join_rate": HAND_MEASURED_JOIN_RATE,
        "at_least_hand_measured": by_number / n >= float(HAND_MEASURED_JOIN_RATE) - 0.0005,
        "holdout": crosswalk.holdout(lifts, rows, bd_lines, areas_of),
    })
    return out


def crosscheck(info: dict, lifts: list[dict], meta: dict) -> dict:
    """OpenSkiData's lifts against our own extraction from OpenStreetMap, with the differences classified.

    Only meaningful when the backbone is an OpenStreetMap extract; otherwise the two are the same data."""
    if meta["backbone"] != "osm":
        return {"status": "not run",
                "reason": "the index was built from OpenSkiData itself; no OpenStreetMap extract was read"}
    theirs = {row[0]: (row[1], row[2]) for row in info.get("openskidata", {}).get("osm_lift_ways", [])}
    ours = {w["id"] for w in lifts}
    only_theirs: dict[str, int] = {}
    for wid, (status, lift_type) in sorted(theirs.items()):
        if wid in ours:
            continue
        if status != OPERATING:
            reason = f"not operating ({status}): the tags-filter keeps the key `aerialway` only"
        elif lift_type in ("funicular", "railway"):
            reason = f"{lift_type}: `railway=*` is not in the tags-filter"
        else:
            reason = "operating lift missing from the extracts read (outside their regions, or newer than them)"
        only_theirs[reason] = only_theirs.get(reason, 0) + 1
    return {"status": "run", "openskidata_lifts": len(theirs), "extracted_lifts": len(ours),
            "in_both": len(ours & set(theirs)), "only_in_openskidata": only_theirs,
            "only_in_extraction": len(ours - set(theirs))}


def funicular_report(index: ski_index.Index, lifts, areas_of) -> dict:
    """The US "funicular" class (ski/DATA-SOURCES.md says its count looks too high)."""
    fun = sorted((w for w in lifts if w["tags"].get("railway") == "funicular" and _status(w) == OPERATING),
                 key=lambda w: str(w["id"]))
    lengths = sorted(model.polyline_m(w["nodes"]) for w in fun)
    in_area = [w for w in fun if areas_of.get((w["ns"], w["id"]))]
    step = max(1, len(fun) // 10)
    sample = []
    for w in fun[::step][:10]:
        osm = [index.record(i)["b"] for i in index.meta["links"].get(ski_index.key_text(w["ns"], "way", w["id"]), ())
               if index.record(i)["b"][0] == "osm"]
        sample.append({"record": model.ident_text([w["ns"], "way", w["id"]]),
                       "osm": [model.ident_text(t) for t in osm], "name": w["tags"].get("name", ""),
                       "state": w["tags"].get("openskidata:iso3166_2", ""),
                       "length_m": common.fixed(model.polyline_m(w["nodes"]), 0),
                       "in_a_ski_area": bool(areas_of.get((w["ns"], w["id"])))})
    out = {"operating": len(fun), "in_a_ski_area": len(in_area),
           "median_length_m": common.fixed(lengths[len(lengths) // 2], 0) if lengths else "n/a",
           "shorter_than_100_m": sum(1 for x in lengths if x < 100.0),
           "sample_rule": "sorted by record id, every (count // 10)-th, first ten", "sample": sample}
    if OBSERVATIONS.exists():
        seen = json.loads(OBSERVATIONS.read_text(encoding="utf-8"))
        by_osm = {o["osm"]: o for o in seen["observations"]}
        for s in sample:
            hit = next((by_osm[o] for o in s["osm"] if o in by_osm), None)
            s["observed"] = {"what": hit["what"], "basis": hit["basis"], "note": hit["note"]} if hit else None
        out["conclusion"] = seen["conclusion"]
    return out


def pilot_report(indexes: dict, manifest=None) -> list[dict]:
    out = []
    for pilot in (pilots.load_manifest() if manifest is None else manifest):
        idx = indexes.get(pilot["country"])
        if idx is None:
            continue
        counts = pilots.area_counts(idx, pilot["ski_area"])
        fixture = pilots.FIXTURES / f"{pilot['slug']}.json"
        entry = {"slug": pilot["slug"], "country": pilot["country"], "ski_area": pilot["ski_area"],
                 "counts": counts, "documented": pilot.get("documented", {}), "notes": pilot.get("notes", [])}
        if counts["registry_resorts_of_joined_lifts"]:
            rows_by_resort: dict[str, int] = {}
            for rec in idx.all_records():
                if rec["kind"] == "row" and rec["fields"].get("resort") in counts["registry_resorts_of_joined_lifts"]:
                    r = rec["fields"]["resort"]
                    rows_by_resort[r] = rows_by_resort.get(r, 0) + 1
            entry["registry_rows_by_resort"] = rows_by_resort
        if fixture.exists():
            text = fixture.read_text(encoding="utf-8")
            page = json.loads(text)
            entry["fixture"] = {"file": f"fixtures/{fixture.name}", "bytes": len(text.encode("utf-8")),
                                "sha256": common.sha256_text(text), "cut": page["source"]["cut"],
                                "complete": page["complete"], "counts": ski_index.page_counts(page)}
        doc = entry["documented"]
        checks = {}
        if "mapped_lifts_operating" in doc:
            checks["mapped_lifts_operating"] = {"documented": doc["mapped_lifts_operating"],
                                                "found": counts["lifts_operating"],
                                                "equal": doc["mapped_lifts_operating"] == counts["lifts_operating"]}
        if "by_type" in doc:
            checks["by_type"] = {"documented": doc["by_type"], "found": counts["by_type"],
                                 "equal": doc["by_type"] == counts["by_type"]}
        if "downhill_runs_with_difficulty" in doc:
            found = [counts["downhill_runs_with_difficulty"], counts["downhill_runs"]]
            checks["downhill_runs_with_difficulty"] = {"documented": doc["downhill_runs_with_difficulty"],
                                                       "found": found,
                                                       "equal": doc["downhill_runs_with_difficulty"] == found}
        if "registry_lifts" in doc:
            found = entry.get("registry_rows_by_resort", {}).get(doc.get("registry_resort", ""), 0)
            checks["registry_lifts"] = {"documented": doc["registry_lifts"], "found": found,
                                        "equal": doc["registry_lifts"] == found}
        if "towers" in doc:
            checks["towers"] = {"documented": doc["towers"], "found": counts["towers"],
                                "equal": doc["towers"] == counts["towers"]}
        entry["checks"] = checks
        out.append(entry)
    return out


def build(countries=("fr", "us"), manifest=None) -> dict:
    """`manifest`: the pilot list; None reads fixtures/pilots.json."""
    indexes = {}
    for cc in countries:
        d = common.work_dir() / "index" / cc
        if (d / "index.json").exists():
            indexes[cc] = ski_index.Index(d)
    report = {"schema": REPORT_SCHEMA, "generator": ski_index.GENERATOR,
              "countries": {cc: country_report(idx) for cc, idx in sorted(indexes.items())},
              "pilots": pilot_report(indexes, manifest),
              "parameters": {"max_plausible_span_m": common.fixed(MAX_PLAUSIBLE_SPAN_M, 0),
                             "hand_measured_join_rate": HAND_MEASURED_JOIN_RATE}}
    return report


# --- markdown ----------------------------------------------------------------------------------------------

def _table(header, rows) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return out + [""]


def _pct(s: str) -> str:
    return s if s == "n/a" else f"{float(s) * 100:.1f} %"


def _attr(c, a) -> str:
    v = c[a]
    return _pct(v["share"]) + (f" ({v['inferred']} inf.)" if v["inferred"] else "")


def markdown(report: dict) -> str:
    names = {"fr": "France", "us": "United States"}
    md = ["# Ski index: completeness report", "",
          "Generated by `python3 ski/data/report.py` from the built indexes; the numbers are in "
          "`completeness.json`. Do not edit by hand.", "",
          "Basis words are those of `contracts/CONVENTIONS.md` section 2. An attribute is *mapped* when a map "
          "tag carries it, or a registry field reached through a crosswalk of basis `mapped`; it is "
          "*inferred* (\"inf.\") when the registry field is reached through an inferred crosswalk. Everything "
          "not counted here is left to the completion rules of lane S4 (`inferred` or `prior`).", ""]
    for cc, c in report["countries"].items():
        md += [f"## {names.get(cc, cc)}", "",
               f"Snapshot {c['snapshot']}; backbone **{c['backbone']}**; layers present: "
               + ", ".join(f"{k} {'yes' if v else 'NO'}" for k, v in sorted(c["layers"].items())) + ".", ""]
        if c["backbone"] != "osm":
            md += ["**No OpenStreetMap extract was read for this index** (`download.geofabrik.de` was not "
                   "reachable, see `tools/cloud/BLOCKED.md`). Lifts, stations and runs come from OpenSkiData, "
                   "which is derived from OpenStreetMap but carries neither pylons nor snow guns nor the "
                   "`manufacturer` tag. The tower columns are therefore empty, not zero.", ""]
        L = c["lifts"]
        md += [f"### Lifts: {L['total']} records, {L['operating']} operating", "",
               "By status: " + ", ".join(f"{k} {v}" for k, v in sorted(L["by_status"].items())) + ".", ""]
        osd = c["openskidata_lift_features"]
        if osd.get("lift_types"):
            md += [f"OpenSkiData lists {osd['lifts_in_country']} lift features in the country, "
                   f"{osd['lift_status'].get('operating', 0)} operating. Features of type `railway` (rack "
                   "railways and the like) are kept as ways but not typed as lifts, which is the difference "
                   "from the record count above. By OpenSkiData type:", ""]
            md += _table(["Type", "All statuses", "Operating"],
                         [[t, n, osd["lift_types_operating"].get(t, 0)]
                          for t, n in sorted(osd["lift_types"].items(), key=lambda kv: (-kv[1], kv[0]))])
        rows = []
        for label, k in list(L["by_class"].items()) + [("**all classes**", L["all_classes"])]:
            t = k["towers"]
            rows.append([label, k["lifts"], k["in_a_ski_area"], k["length_km"], _attr(k, "class"),
                         _attr(k, "occupancy"), _attr(k, "capacity"), _attr(k, "duration"), _attr(k, "speed"),
                         _attr(k, "grip"), _attr(k, "year"), _attr(k, "maker"),
                         _pct(t["share_with_pylons"]) if t else "–",
                         _pct(t["share_all_towers_mapped"]) if t else "–", t["pylons_per_km"] if t else "–"])
        md += _table(["Lift class (operating)", "Lifts", "In a ski area", "km", "Class", "Occupancy", "Capacity",
                      "Duration", "Speed", "Grip", "Year", "Maker", "With pylons", "All towers", "Pylons/km"], rows)
        if L["towers_note"]:
            md += [f"Towers: {L['towers_note']}.", ""]
        md += ["### Pistes", ""]
        md += _table(["Use", "Count", "Difficulty", "Grooming", "Snowmaking tagged", "of which yes", "Area geometry"],
                     [[u, p["count"], _pct(p["share_difficulty"]), _pct(p["share_grooming"]),
                       _pct(p["share_snowmaking_tagged"]), p["snowmaking_yes"], _pct(p["share_area_geometry"])]
                      for u, p in c["pistes"].items()])
        a = c["ski_areas"]
        md += ["### Ski areas", "",
               f"{a['total']} ski-area records: {a['with_geometry']} with an OpenStreetMap outline, "
               f"{a['without_geometry']} without (kept as names that group lifts and runs, no geometry). "
               f"Operating downhill areas: {a['operating_downhill']}, of which "
               f"{a['operating_downhill_with_geometry']} with an outline; by origin of the record: "
               + ", ".join(f"{k} {v}" for k, v in sorted(a["operating_downhill_by_source"].items())) + ".", ""]
        x = c["openskidata_crosscheck"]
        md += ["### OpenSkiData against our own extraction", ""]
        if x["status"] == "run":
            md += [f"OpenSkiData lists {x['openskidata_lifts']} lift ways; the extraction has "
                   f"{x['extracted_lifts']}; {x['in_both']} are in both; {x['only_in_extraction']} only in the "
                   "extraction. Only in OpenSkiData:", ""]
            md += _table(["Reason", "Lifts"], sorted(x["only_in_openskidata"].items()))
        else:
            md += [f"Not run: {x['reason']}.", ""]
        if "registry" in c:
            r = c["registry"]
            md += ["### Registry join (CAIRN)", "",
                   f"- Rows: {r['rows']}. Joined to a map lift by registry number (`mapped`): "
                   f"**{r['rows_joined_by_number']} = {_pct(r['join_rate_by_number'])}**; hand-measured "
                   f"{_pct(r['hand_measured_join_rate'])}; at least as good: "
                   f"**{'yes' if r['at_least_hand_measured'] else 'NO'}**.",
                   f"- Joined by the inferred passes: {r['rows_joined_by_bdtopo_geometry']} by BD TOPO geometry, "
                   f"class and length; {r['rows_joined_by_resort_and_name']} by resort, class, length and name; "
                   f"{r['rows_joined_by_resort']} by resort, class and length alone. With them: "
                   f"**{r['rows_joined_to_a_map_lift']} = {_pct(r['join_rate_with_inferred'])}**.",
                   f"- Not joined: {r['rows_ambiguous_by_bdtopo_geometry']} ambiguous by geometry, "
                   f"{r['rows_ambiguous_by_resort']} ambiguous by resort, "
                   f"{r['rows_single_candidate_by_resort_unconfirmed']} with a single candidate by resort that "
                   "the name does not confirm (rule switched off, see hold-out).",
                   f"- Rows with a map lift or a BD TOPO line (so with some geometry): "
                   f"{r['rows_with_map_lift_or_bdtopo']} = {_pct(r['share_with_map_lift_or_bdtopo_line'])}.",
                   f"- Map lifts whose registry number is not in the registry: {r['map_refs_not_in_registry']}. "
                   f"Rows joined by number to more than one map lift: {r['rows_joined_by_number_to_several_lifts']}.",
                   f"- BD TOPO: {r['bdtopo']['lines']} lines, {r['bdtopo']['rows_joined']} registry rows joined "
                   f"by `STRMTG:<number>`; {r['bdtopo']['identifiers_not_in_registry']} identifiers not in the "
                   f"registry; {r['bdtopo']['identifiers_other_prefix']} with another prefix.",
                   "- Parameters: " + ", ".join(f"`{k}` = {v}" for k, v in sorted(r["parameters"].items())) + ".", ""]
            md += _table(["Category", "Lift class", "Rows", "By number", "Inferred", "Joined", "With BD TOPO line"],
                         [[code, k["class"], k["rows"], f"{k['mapped']} ({_pct(k['share_by_number'])})",
                           k["inferred"], _pct(k["share_joined"]), _pct(k["share_with_bdtopo_line"])]
                          for code, k in sorted(r["by_category"].items(), key=lambda t: (-t[1]["rows"], t[0]))])
            h = r["holdout"]
            md += ["**Hold-out check of the inferred passes.** The registry number was hidden on the map lifts "
                   f"of {h['rows_hidden']} number-joined rows ({h['folds']} groups, each row hidden once) and "
                   f"the inferred passes had to find them again: {h['joined']} joined, {h['right']} right, "
                   f"{h['wrong']} wrong ({_pct(share(h['right'], h['joined']))} right).", ""]
            md += _table(["Rule", "Right", "Wrong", "Right share"],
                         [[rule, v["right"], v["wrong"], _pct(share(v["right"], v["right"] + v["wrong"]))]
                          for rule, v in sorted(h["by_rule"].items())])
        if "funiculars" in c:
            f = c["funiculars"]
            md += ["### The US \"funicular\" class", "",
                   f"{f['operating']} operating records are tagged `railway=funicular`; "
                   f"**{f['in_a_ski_area']} are grouped in a ski area**; median length {f['median_length_m']} m; "
                   f"{f['shorter_than_100_m']} are shorter than 100 m. Ten looked at ({f['sample_rule']}):", ""]
            md += _table(["OpenStreetMap way", "Name", "State", "Length m", "In a ski area", "What it is", "Basis"],
                         [[", ".join(s["osm"]), s["name"] or "(none)", s["state"], s["length_m"],
                           "yes" if s["in_a_ski_area"] else "no",
                           (s.get("observed") or {}).get("what", "not looked at"),
                           (s.get("observed") or {}).get("basis", "")] for s in f["sample"]])
            if f.get("conclusion"):
                md += [f["conclusion"], ""]
    md += ["## Pilot places", "",
           "Counts are of the lifts and runs the ski-area record groups, compared with "
           "`ski/DATA-SOURCES.md` section 5.", ""]
    rows = []
    for p in report["pilots"]:
        c = p["counts"]
        j = c["lifts_joined_to_registry"]
        fx = p.get("fixture")
        rows.append([p["slug"], p["ski_area"], c["lifts_operating"],
                     ", ".join(f"{k} {v}" for k, v in sorted(c["by_type"].items())),
                     f"{j['mapped']} + {j['inferred']} inf." if p["country"] == "fr" else "–",
                     "–" if c["towers"] is None else f"{c['lifts_with_towers']} lifts, {c['towers']} towers",
                     f"{c['downhill_runs_with_difficulty']} of {c['downhill_runs']}",
                     f"{fx['bytes']} B, " + ("ski area's lifts only" if fx["cut"]["members_only"]
                                              else "window: " + "+".join(fx["cut"]["layers"])) if fx else "–"])
    md += _table(["Pilot", "Ski area record", "Operating lifts", "By map type", "Joined to registry",
                  "Towers mapped", "Downhill runs with difficulty", "Fixture"], rows)
    rows = []
    for p in report["pilots"]:
        for name, chk in sorted(p["checks"].items()):
            rows.append([p["slug"], name, json.dumps(chk["documented"], ensure_ascii=False, sort_keys=True),
                         json.dumps(chk["found"], ensure_ascii=False, sort_keys=True),
                         "same" if chk["equal"] else "**differs**"])
    md += _table(["Pilot", "Check", "Documented", "Found", "Result"], rows)
    for p in report["pilots"]:
        for note in p["notes"]:
            md.append(f"- **{p['slug']}**: {note}")
    md.append("")
    return "\n".join(md)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--countries", nargs="+", default=["fr", "us"])
    ap.add_argument("--out", type=Path, default=REPORT_DIR)
    args = ap.parse_args(argv)
    report = build(tuple(args.countries))
    if not report["countries"]:
        print("no index found in the work directory: run index.py build first", file=sys.stderr)
        return 1
    common.write_canonical(args.out / "completeness.json", report, indent=1)
    (args.out / "completeness.md").write_text(markdown(report), encoding="utf-8")
    print(f"wrote {args.out / 'completeness.md'} and completeness.json for {', '.join(report['countries'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
