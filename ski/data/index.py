"""One ski index per country, and the page cut that writes `swside.ski-input/1`.

The index is two files in `<work>/index/<country>/`:
- `records.jsonl`: every record, one canonical JSON object per line, sorted by kind and identity;
- `index.json`: byte offsets of the lines, a spatial grid over record bounds, identity and crosswalk lookups.
A page cut reads only the lines the grid points at, so it does not load the country.

Nothing is prepared per resort: the index covers a country and a page is cut from it when asked.

Usage:
    python3 ski/data/index.py build --country fr|us [--backbone osm|openskidata]
    python3 ski/data/index.py cut --country us --window WEST SOUTH EAST NORTH --out page.json
    python3 ski/data/index.py cut --country fr --ski-area "Col de Porte" --out page.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import bdtopo
import cairn
import common
import crosswalk
import extract
import model
import openskidata

INDEX_SCHEMA = "swside.ski-index/1"
PAGE_SCHEMA = "swside.ski-input/1"
GENERATOR = "ski-data/1"

# Grid cell, in 1e-7 degree: 0.05 degree, about 5.5 km north-south. A resort touches a handful of cells and a
# cell holds a few hundred records, so a cut reads little; the value affects speed only, never the result.
CELL_E7 = 500_000

# Margin added around a ski area's lifts and runs when a page is cut by ski-area name: 0.002 degree, about
# 200 m, so that station buildings beside the outermost lift ends fall inside the window.
AREA_MARGIN_E7 = 20_000

KIND_ORDER = {"node": 0, "way": 1, "relation": 2, "row": 3, "crosswalk": 4}
LAYERS = ("lifts", "pistes", "snow_guns", "areas", "other")
LAYER_OF_TYPE = {"lift": "lifts", "tower": "lifts", "station": "lifts", "piste": "pistes",
                 "snow_gun": "snow_guns", "resort_area": "areas", None: "other"}
COUNTRY_ISO = {"fr": "FR", "us": "US"}


def key_text(ns, kind, ident) -> str:
    return f"{ns}:{kind}/{ident}"


# --- gathering records -----------------------------------------------------------------------------------------

def gather(country: str, *, osm_files=(), openskidata_dir: Path | None = None, cairn_file: Path | None = None,
           bdtopo_files=(), scratch: Path | None = None) -> tuple[list[dict], dict]:
    """Every record of a country, from whichever sources are given, plus what the report needs to know."""
    info = {"backbone": "osm" if osm_files else "openskidata", "omitted": {}, "namespaces": []}
    records: list[dict] = []
    areas_of: dict[tuple, list] = {}

    if osm_files:
        osm_records, omitted = extract.records_from_files(osm_files, scratch or common.work_dir() / "scratch")
        records.extend(osm_records)
        info["omitted"].update({f"osm.{k}": v for k, v in omitted.items()})
        info["namespaces"].append("osm")
    present = {(r["ns"], r["kind"], r["id"]) for r in records}

    if openskidata_dir is not None:
        osd, osd_info = _gather_openskidata(country, Path(openskidata_dir), bool(osm_files), present, areas_of)
        records.extend(osd)
        info["openskidata"] = osd_info
        info["namespaces"].append("openskidata")

    if cairn_file is not None:
        rows = cairn.read_spreadsheet(Path(cairn_file))
        bd_lines = bdtopo.read_pages(bdtopo_files) if bdtopo_files else []
        backbone_ns = "osm" if osm_files else "openskidata"
        lifts = [r for r in records if r["kind"] == "way" and r.get("type") == "lift" and r["ns"] == backbone_ns]
        xws, stats = crosswalk.build(lifts, rows, bd_lines, areas_of)
        records.extend(rows)
        records.extend(bd_lines)
        records.extend(xws)
        info["crosswalk"] = stats
        info["namespaces"].append("cairn")
        if bd_lines:
            info["namespaces"].append("bdtopo")

    info["layers"] = {
        "lifts": True, "pistes": True, "areas": openskidata_dir is not None,
        # OpenSkiData carries neither pylons nor snow guns: without an OpenStreetMap extract these layers
        # are not merely sparse, they are absent, and every page says so.
        "towers": bool(osm_files), "snow_guns": bool(osm_files), "stations": True,
    }
    return records, info


def _gather_openskidata(country, d: Path, have_osm: bool, present: set, areas_of: dict):
    """OpenSkiData's part: ski areas always; lifts, stations and runs when it is the backbone."""
    iso = COUNTRY_ISO[country]
    out: list[dict] = []
    members: dict[str, list] = {}
    info = {"lifts_in_country": 0, "lift_status": {}, "lift_types_operating": {}, "lift_types": {},
            "runs_in_country": 0,
            "osm_lift_ways": [], "members_not_in_extract": 0}

    def note_members(rec, kind_role, props):
        if have_osm:
            refs = [["osm", k, n] for k, n in openskidata.osm_sources(props)]
            kept = [r for r in refs if tuple(r) in present]
            info["members_not_in_extract"] += len(refs) - len(kept)
        else:
            kept = [[rec["ns"], rec["kind"], rec["id"]]]
        for area in rec.pop("areas", []):
            members.setdefault(area, []).extend({"ref": r, "role": kind_role} for r in kept)
        return kept

    for feat in openskidata.iter_features(d / "lifts.geojson"):
        props = feat["properties"]
        if iso not in openskidata.countries(props):
            continue
        recs = openskidata.lift_records(feat)
        way = recs[0]
        info["lifts_in_country"] += 1
        status = way["tags"]["openskidata:status"]
        info["lift_status"][status] = info["lift_status"].get(status, 0) + 1
        t = props["liftType"]
        info["lift_types"][t] = info["lift_types"].get(t, 0) + 1
        if status == "operating":
            info["lift_types_operating"][t] = info["lift_types_operating"].get(t, 0) + 1
        area_ids = list(way.get("areas", []))
        kept = note_members(way, "lift", props)
        for ref in kept:
            areas_of[(ref[0], ref[2])] = area_ids
        info["osm_lift_ways"].extend([n, status, props["liftType"]] for k, n in openskidata.osm_sources(props)
                                     if k == "way")
        if not have_osm:
            out.extend(recs)

    for feat in openskidata.iter_features(d / "runs.geojson"):
        props = feat["properties"]
        if iso not in openskidata.countries(props):
            continue
        info["runs_in_country"] += 1
        recs = openskidata.run_records(feat)
        note_members(recs[0], "run", props)
        if not have_osm:
            out.extend(recs)

    n_areas = {"area": 0, "none": 0}
    for feat in openskidata.iter_features(d / "ski_areas.geojson"):
        props = feat["properties"]
        if iso not in openskidata.countries(props) and props["id"] not in members:
            continue
        recs = openskidata.ski_area_record(feat)
        area = recs[0]
        area["members"].extend(sorted(members.get(area["id"], []),
                                      key=lambda m: (m["role"], m["ref"][0], m["ref"][1],
                                                     common.id_key(m["ref"][2]))))
        n_areas[area["tags"]["openskidata:geometry"]] += 1
        out.extend(recs)
    info["ski_areas"] = {"with_geometry": n_areas["area"], "without_geometry": n_areas["none"]}
    info["osm_lift_ways"].sort()
    return out, info


# --- building --------------------------------------------------------------------------------------------------

def _record_sort_key(rec):
    if rec["kind"] == "crosswalk":
        return (KIND_ORDER["crosswalk"], "", (0, 0, ""), crosswalk.sort_key(rec))
    return (KIND_ORDER[rec["kind"]], rec["ns"], common.id_key(rec["id"]), ())


def _bounds(records: list[dict]) -> list:
    """Bounds [w, s, e, n] per record, None for rows and crosswalks. A relation's bounds are its members'."""
    where = {(r["ns"], r["kind"], r["id"]): i for i, r in enumerate(records) if r["kind"] != "crosswalk"}
    out: list = [None] * len(records)
    for i, r in enumerate(records):
        if r["kind"] == "node":
            out[i] = [r["lonE7"], r["latE7"], r["lonE7"], r["latE7"]]
        elif r["kind"] == "way":
            out[i] = model.bounds_of_nodes(r["nodes"])

    def relation_bounds(i, seen):
        if out[i] is not None or i in seen:
            return out[i]
        seen.add(i)
        b = None
        for m in records[i]["members"]:
            j = where.get(tuple(m["ref"]))
            if j is None:
                continue
            b = model.bounds_union(b, relation_bounds(j, seen) if records[j]["kind"] == "relation" else out[j])
        out[i] = b
        return b

    for i, r in enumerate(records):
        if r["kind"] == "relation":
            relation_bounds(i, set())
    return out


def write_index(out_dir: Path, country: str, records: list[dict], info: dict, inputs: list[dict],
                cell_e7: int = CELL_E7) -> dict:
    """Sort, write `records.jsonl` and `index.json`. The same records give the same bytes in any order."""
    records = sorted(records, key=_record_sort_key)
    for a, b in zip(records, records[1:]):
        if a["kind"] != "crosswalk" and _record_sort_key(a) == _record_sort_key(b):
            raise ValueError(f"two records share the identity {key_text(a['ns'], a['kind'], a['id'])}")
    bounds = _bounds(records)
    out_dir.mkdir(parents=True, exist_ok=True)
    offsets, cells, lookup, links, attached, areas = [], {}, {}, {}, {}, {}
    pos = 0
    with open(out_dir / "records.jsonl", "wb") as f:
        for i, rec in enumerate(records):
            line = (common.canonical(rec) + "\n").encode("utf-8")
            f.write(line)
            offsets.append(pos)
            pos += len(line)
            if rec["kind"] == "crosswalk":
                for side in (rec["a"], rec["b"]):
                    links.setdefault(key_text(*side), []).append(i)
                continue
            lookup[key_text(rec["ns"], rec["kind"], rec["id"])] = i
            owner = rec.get("tags", {}).get("openskidata:lift") if rec["kind"] == "node" else None
            if owner:
                attached.setdefault(key_text(rec["ns"], "way", owner), []).append(i)
            if rec["kind"] == "relation" and rec.get("type") == "resort_area" and bounds[i]:
                areas[key_text(rec["ns"], "relation", rec["id"])] = {
                    "name": rec["tags"].get("name", ""), "bounds": _lift_run_bounds(rec, records, lookup, bounds)}
            b = bounds[i]
            if b is None:
                continue
            for cx in range(b[0] // cell_e7, b[2] // cell_e7 + 1):
                for cy in range(b[1] // cell_e7, b[3] // cell_e7 + 1):
                    cells.setdefault(f"{cx},{cy}", []).append(i)
    counts: dict[str, int] = {}
    for rec in records:
        label = rec["kind"] if rec["kind"] in ("row", "crosswalk") else f"{rec['ns']}.{rec.get('type') or rec['kind']}"
        counts[label] = counts.get(label, 0) + 1
    dates = sorted(e["date"] for e in inputs)
    meta = {
        "schema": INDEX_SCHEMA, "generator": GENERATOR, "country": country,
        "snapshot": dates[-1] if dates else "",
        "backbone": info["backbone"], "layers": info["layers"],
        "attribution": sorted({common.ATTRIBUTION[ns] for ns in info["namespaces"]}),
        "inputs": sorted(({"key": e["key"], "date": e["date"], "sha256": e["sha256"]} for e in inputs),
                         key=lambda e: e["key"]),
        "cell_e7": cell_e7, "records": len(records), "records_bytes": pos,
        "counts": counts, "omitted": info["omitted"],
        "offsets": offsets, "cells": cells, "lookup": lookup, "links": links, "attached": attached,
        "areas": areas,
    }
    common.write_canonical(out_dir / "index.json", meta)
    # The report's inputs: numbers gathered while building, too bulky or too specific for the index itself.
    common.write_canonical(out_dir / "build-info.json", {k: v for k, v in info.items()
                                                         if k in ("backbone", "crosswalk", "openskidata", "omitted")})
    return meta


def _lift_run_bounds(area, records, lookup, bounds):
    """Bounds of a ski area's lifts and runs (not of its outline, which may be far wider or absent)."""
    b = None
    for m in area["members"]:
        if m["role"] in ("lift", "run"):
            j = lookup.get(key_text(*m["ref"]))
            if j is not None:
                b = model.bounds_union(b, bounds[j])
    return b


def default_inputs(country: str, backbone: str | None = None) -> dict:
    """Find the downloaded files in the work directory and their inventory lines."""
    import fetch
    inv = fetch.load_inventory()
    raw, used, args = fetch.raw_dir(), [], {}
    osm = sorted((common.work_dir() / "filtered" / country).glob("*.ski.osm.pbf"))
    if backbone == "osm" and not osm:
        raise SystemExit("no filtered OpenStreetMap extract in the work directory: run fetch.py osm first")
    if osm and backbone != "openskidata":
        args["osm_files"] = osm
        for p in osm:
            e = fetch.latest(inv, f"geofabrik/{country}/{p.name.removesuffix('.ski.osm.pbf')}")
            if e:
                used.append(e)
    osd = raw / "openskidata"
    if (osd / "ski_areas.geojson").exists():
        args["openskidata_dir"] = osd
        used.extend(e for e in (fetch.latest(inv, f"openskidata/{n}") for n in
                                ("ski_areas.geojson", "lifts.geojson", "runs.geojson")) if e)
    if country == "fr":
        e = fetch.latest(inv, "cairn/registry")
        if e:
            name = Path(e["url"]).name
            if (raw / "cairn" / name).exists():
                args["cairn_file"] = raw / "cairn" / name
                used.append(e)
        pages = sorted((raw / "bdtopo").glob("transport_par_cable.*.json"))
        if pages:
            args["bdtopo_files"] = pages
            day = max(e["date"] for e in fetch.entries_with_prefix(inv, "bdtopo/transport_par_cable/"))
            used.extend(fetch.entries_with_prefix(inv, "bdtopo/transport_par_cable/", day))
    return {"gather": args, "inputs": used}


# --- reading ---------------------------------------------------------------------------------------------------

class Index:
    def __init__(self, directory: Path):
        self.dir = Path(directory)
        self.meta = json.loads((self.dir / "index.json").read_text(encoding="utf-8"))
        if self.meta["schema"] != INDEX_SCHEMA:
            raise ValueError(f"not a {INDEX_SCHEMA} index: {self.dir}")
        self._f = open(self.dir / "records.jsonl", "rb")
        self._cache: dict[int, dict] = {}

    def close(self):
        self._f.close()

    def record(self, n: int) -> dict:
        rec = self._cache.get(n)
        if rec is None:
            self._f.seek(self.meta["offsets"][n])
            rec = json.loads(self._f.readline())
            self._cache[n] = rec
        return rec

    def find(self, triple):
        n = self.meta["lookup"].get(key_text(*triple))
        return None if n is None else self.record(n)

    def all_records(self):
        self._f.seek(0)
        for line in self._f:
            yield json.loads(line)

    def candidates(self, box) -> list[int]:
        c = self.meta["cell_e7"]
        hits = set()
        for cx in range(box[0] // c, box[2] // c + 1):
            for cy in range(box[1] // c, box[3] // c + 1):
                hits.update(self.meta["cells"].get(f"{cx},{cy}", ()))
        return sorted(hits)

    def area_window(self, name_or_id: str, margin_e7: int = AREA_MARGIN_E7) -> tuple[list[int], list[str]]:
        """Window around the lifts and runs of the ski area(s) with this exact name (case ignored) or id.

        Two areas may carry one name (the downhill and the nordic side of a small resort): the window then
        covers both and both keys are returned."""
        want = name_or_id.casefold()
        hits = [(k, a) for k, a in sorted(self.meta["areas"].items())
                if a["bounds"] and (k.rsplit("/", 1)[1] == name_or_id or a["name"].casefold() == want)]
        if not hits:
            raise LookupError(f"no ski area with lifts or runs is named {name_or_id!r}")
        b = None
        for _k, a in hits:
            b = model.bounds_union(b, a["bounds"])
        return [b[0] - margin_e7, b[1] - margin_e7, b[2] + margin_e7, b[3] + margin_e7], [k for k, _ in hits]


# --- the page cut ----------------------------------------------------------------------------------------------

def _ring_contains(nodes, x, y) -> bool:
    """Is the point strictly inside the closed way? Integer ray casting: exact."""
    inside = False
    for a, b in zip(nodes, nodes[1:]):
        x1, y1, x2, y2 = a[1], a[2], b[1], b[2]
        if (y1 > y) != (y2 > y):
            # x of the crossing compared with x without dividing
            lhs = (x - x1) * (y2 - y1)
            rhs = (x2 - x1) * (y - y1)
            if (lhs < rhs) == (y2 > y1):
                inside = not inside
    return inside


def _way_hits(rec, box) -> bool:
    nodes = rec["nodes"]
    if model.nodes_hit_box(nodes, box):
        return True
    closed = len(nodes) > 3 and nodes[0][0] == nodes[-1][0]
    # An area that surrounds the whole window has no edge in it, yet the window is inside the area.
    return closed and _ring_contains(nodes, box[0], box[1])


def _relation_hits(index: Index, rec, box, seen=None) -> bool:
    seen = seen or set()
    for m in rec["members"]:
        other = index.find(m["ref"])
        if other is None:
            continue
        if other["kind"] == "way" and _way_hits(other, box):
            return True
        if other["kind"] == "node" and box[0] <= other["lonE7"] <= box[2] and box[1] <= other["latE7"] <= box[3]:
            return True
        if other["kind"] == "relation":
            k = key_text(other["ns"], "relation", other["id"])
            if k not in seen and _relation_hits(index, other, box, seen | {k}):
                return True
    return False


def cut_page(index: Index, window: list[int], layers=LAYERS, members_of=None) -> dict:
    """The records touching `window` = [westE7, southE7, eastE7, northE7], as one page.

    A way that crosses the window carries all of its nodes. A relation that outlines an area brings its ring
    ways. A registry row comes with the crosswalk that links it to a record of the page.

    `members_of` (ski-area keys) trims the page to the lifts those areas group, with their towers, their
    stations and their registry rows. Lines of other namespaces (BD TOPO) are not members of a ski area and
    are left out. Such a page is not complete for its window and says so.
    """
    w, s, e, n = window
    if not (w < e and s < n):
        raise ValueError("window must have west < east and south < north")
    layers = tuple(layers)
    meta = index.meta
    chosen: dict[str, dict] = {}

    def choose(rec):
        chosen.setdefault(key_text(rec["ns"], rec["kind"], rec["id"]), rec)

    member_keys = None
    if members_of is not None:
        member_keys = set()
        for area_key in members_of:
            area = index.record(meta["lookup"][area_key])
            member_keys.update(key_text(*m["ref"]) for m in area["members"] if m["role"] == "lift")

    for i in index.candidates(window):
        rec = index.record(i)
        if LAYER_OF_TYPE[rec.get("type")] not in layers:
            continue
        if member_keys is not None and key_text(rec["ns"], rec["kind"], rec["id"]) not in member_keys:
            continue
        if rec["kind"] == "node":
            hit = w <= rec["lonE7"] <= e and s <= rec["latE7"] <= n
        elif rec["kind"] == "way":
            hit = _way_hits(rec, window)
        else:
            hit = _relation_hits(index, rec, window)
        if hit:
            choose(rec)

    for key in sorted(chosen):
        rec = chosen[key]
        if rec["kind"] == "relation":
            for m in rec["members"]:
                if m["role"] in ("outer", "inner"):
                    ring = index.find(m["ref"])
                    if ring is not None and ring["kind"] == "way":
                        choose(ring)
        elif rec["kind"] == "way":
            for i in meta["attached"].get(key, ()):
                choose(index.record(i))

    # Nodes: every node of every chosen way, plus the chosen stand-alone nodes.
    nodes: dict[tuple, dict] = {}
    for key in sorted(chosen):
        rec = chosen[key]
        if rec["kind"] == "node":
            nodes[(rec["ns"], rec["id"])] = _page_node(rec)
        elif rec["kind"] == "way":
            for node in rec["nodes"]:
                k = (rec["ns"], node[0])
                if k in nodes:
                    continue
                own = index.find([rec["ns"], "node", node[0]]) if len(node) > 3 else None
                nodes[k] = _page_node(own) if own else _page_node(
                    {"ns": rec["ns"], "id": node[0], "lonE7": node[1], "latE7": node[2], "basis": rec["basis"],
                     "tags": node[3] if len(node) > 3 else {}})
    node_list = [nodes[k] for k in sorted(nodes, key=lambda k: (k[0], common.id_key(k[1])))]
    position = {(nd["ns"], nd["id"]): i for i, nd in enumerate(node_list)}

    ways, relations = [], []
    for key in sorted(chosen):
        rec = chosen[key]
        if rec["kind"] == "way":
            way = {k: v for k, v in rec.items() if k not in ("kind", "nodes")}
            way["refs"] = [position[(rec["ns"], node[0])] for node in rec["nodes"]]
            ways.append(way)
        elif rec["kind"] == "relation":
            relations.append({k: v for k, v in rec.items() if k != "kind"})
    ways.sort(key=common.ns_id_key)
    relations.sort(key=common.ns_id_key)

    crosswalks, rows = {}, {}
    for key in sorted(chosen):
        for i in meta["links"].get(key, ()):
            xw = index.record(i)
            crosswalks[i] = {k: v for k, v in xw.items() if k != "kind"}
            for side in (xw["a"], xw["b"]):
                if side[1] == "row":
                    row = index.find(side)
                    rows[(row["ns"], row["id"])] = {k: v for k, v in row.items() if k != "kind"}

    have = meta["layers"]
    whole = member_keys is None
    complete = {
        "lifts": have["lifts"] and "lifts" in layers and whole,
        "towers": have["towers"] and "lifts" in layers and whole,
        "stations": have["stations"] and "lifts" in layers and whole,
        "pistes": have["pistes"] and "pistes" in layers,
        "snow_guns": have["snow_guns"] and "snow_guns" in layers,
        "areas": have["areas"] and "areas" in layers,
        "terrain": False,
    }
    return {
        "schema": PAGE_SCHEMA,
        "source": {"snapshot": meta["snapshot"], "attribution": meta["attribution"], "generator": GENERATOR,
                   "country": meta["country"], "backbone": meta["backbone"], "inputs": meta["inputs"]},
        "window": {"westE7": w, "southE7": s, "eastE7": e, "northE7": n},
        "complete": complete,
        "nodes": node_list,
        "ways": ways,
        "relations": relations,
        "registry": [rows[k] for k in sorted(rows)],
        "crosswalks": [crosswalks[i] for i in sorted(crosswalks)],
    }


def _page_node(rec: dict) -> dict:
    node = {k: v for k, v in rec.items() if k != "kind"}
    node.setdefault("tags", {})
    return node


def check_page(page: dict) -> list[str]:
    """What a JSON Schema cannot state about a page. Returns the problems found (empty when sound)."""
    problems = []
    win = page["window"]
    if not (win["westE7"] < win["eastE7"] and win["southE7"] < win["northE7"]):
        problems.append("window is empty or inverted")
    for name in ("nodes", "ways", "relations", "registry"):
        keys = [common.ns_id_key(r) for r in page[name]]
        if keys != sorted(keys):
            problems.append(f"{name} are not sorted by (ns, id)")
        if len(set(keys)) != len(keys):
            problems.append(f"{name} hold a duplicate identity")
    xkeys = [crosswalk.sort_key(x) for x in page["crosswalks"]]
    if xkeys != sorted(xkeys):
        problems.append("crosswalks are not sorted")
    n = len(page["nodes"])
    for way in page["ways"]:
        if any(not 0 <= r < n for r in way["refs"]):
            problems.append(f"way {way['ns']}:{way['id']} has a ref outside nodes")
        elif any(page["nodes"][r]["ns"] != way["ns"] for r in way["refs"]):
            problems.append(f"way {way['ns']}:{way['id']} uses a node of another namespace")
    have = {(r["ns"], kind, r["id"]) for group, kind in (("nodes", "node"), ("ways", "way"),
                                                         ("relations", "relation"), ("registry", "row"))
            for r in page[group]}
    for rel in page["relations"]:
        for m in rel["members"]:
            if m["role"] in ("outer", "inner") and tuple(m["ref"]) not in have:
                problems.append(f"relation {rel['ns']}:{rel['id']} lacks its ring {m['ref']}")
    linked = set()
    for x in page["crosswalks"]:
        if tuple(x["a"]) not in have and tuple(x["b"]) not in have:
            problems.append(f"crosswalk {x['a']} - {x['b']} names nothing in the page")
        linked.update((tuple(x["a"]), tuple(x["b"])))
    for row in page["registry"]:
        if (row["ns"], "row", row["id"]) not in linked:
            problems.append(f"registry row {row['id']} is in the page without a crosswalk")
    if page["source"].get("backbone") == "openskidata" and (page["complete"].get("towers")
                                                            or page["complete"].get("snow_guns")):
        problems.append("towers or snow guns declared complete on a page without an OpenStreetMap extract")
    return problems


def write_page(path: Path, page: dict) -> None:
    common.write_canonical(Path(path), page)


def page_counts(page: dict) -> dict:
    """What a page holds, by typed role: the numbers the pilot check compares with ski/DATA-SOURCES.md."""
    out = {"nodes": len(page["nodes"]), "ways": len(page["ways"]), "relations": len(page["relations"]),
           "registry": len(page["registry"]), "crosswalks": len(page["crosswalks"])}
    for group in ("nodes", "ways", "relations"):
        for rec in page[group]:
            if rec.get("type"):
                out[rec["type"]] = out.get(rec["type"], 0) + 1
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--country", choices=sorted(COUNTRY_ISO), required=True)
    b.add_argument("--backbone", choices=("osm", "openskidata"))
    c = sub.add_parser("cut")
    c.add_argument("--country", choices=sorted(COUNTRY_ISO), required=True)
    c.add_argument("--window", nargs=4, metavar=("WEST", "SOUTH", "EAST", "NORTH"),
                   help="decimal degrees, parsed as text")
    c.add_argument("--ski-area", help="cut the window around this ski area's lifts and runs (name or id)")
    c.add_argument("--layers", nargs="+", choices=LAYERS, default=list(LAYERS))
    c.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    directory = common.work_dir() / "index" / args.country
    if args.cmd == "build":
        found = default_inputs(args.country, args.backbone)
        records, info = gather(args.country, **found["gather"])
        meta = write_index(directory, args.country, records, info, found["inputs"])
        print(f"{args.country}: {meta['records']} records, backbone {meta['backbone']}, "
              f"{meta['records_bytes']} bytes; counts {meta['counts']}")
        return 0
    index = Index(directory)
    if args.ski_area:
        window, keys = index.area_window(args.ski_area)
        print("ski areas", ", ".join(keys))
    elif args.window:
        window = [common.e7(v) for v in args.window]
    else:
        ap.error("cut needs --window or --ski-area")
    page = cut_page(index, window, args.layers)
    write_page(args.out, page)
    print(args.out, args.out.stat().st_size, "bytes", page_counts(page))
    return 0


if __name__ == "__main__":
    sys.exit(main())
