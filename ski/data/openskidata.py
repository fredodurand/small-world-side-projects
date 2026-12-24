"""Reader for OpenSkiData's GeoJSON files (ski_areas, lifts, runs, spots).

The format is declared unstable by its publisher, so this module is the only place that knows it and
`check_feature` is the schema check asked for in ski/DATA-SOURCES.md: a file that stops matching fails loudly
instead of producing an index with silent holes.

The files are large (runs is about 0.9 GB), so they are read one feature per line, never loaded whole.
Coordinates are kept as the file's own decimal text (`common.loads_keep_decimals`).
"""
from __future__ import annotations

from pathlib import Path

import common


class FormatError(Exception):
    pass


def iter_features(path: Path):
    """Yield features one at a time. The publisher writes one feature per line inside a FeatureCollection;
    a file in another layout is read whole as a fallback when it is small, and refused when it is not."""
    with open(path, "r", encoding="utf-8") as f:
        first = f.readline()
        if first.replace(" ", "").strip() == '{"type":"FeatureCollection","features":[':
            for line in f:
                # A feature per line; the separating comma is on a line of its own or at either end.
                line = line.strip().strip(",")
                if not line or line in ("]}", "]", "}"):
                    continue
                if not line.startswith("{"):
                    raise FormatError(f"{path.name}: unexpected line start {line[:40]!r}")
                yield common.loads_keep_decimals(line)
            return
        rest_limit = 64 << 20
        text = first + f.read(rest_limit + 1)
        if len(text) > rest_limit:
            raise FormatError(f"{path.name}: not one feature per line and too large to read whole")
        doc = common.loads_keep_decimals(text)
        if doc.get("type") != "FeatureCollection":
            raise FormatError(f"{path.name}: not a FeatureCollection")
        yield from doc["features"]


def places(props: dict) -> list[dict]:
    """The geocoded places of a feature. The key has been `location` (one object) and `places` (a list) in
    different releases; both are accepted."""
    if isinstance(props.get("places"), list):
        return [p for p in props["places"] if isinstance(p, dict)]
    loc = props.get("location")
    return [loc] if isinstance(loc, dict) else []


def countries(props: dict) -> set[str]:
    return {p["iso3166_1Alpha2"] for p in places(props) if p.get("iso3166_1Alpha2")}


def osm_sources(props: dict) -> list[tuple[str, int]]:
    """OpenStreetMap identities a feature was built from, as (kind, id)."""
    out = []
    for s in props.get("sources") or []:
        if s.get("type") == "openstreetmap":
            kind, _, num = str(s.get("id", "")).partition("/")
            if kind in ("node", "way", "relation") and num.isdigit():
                out.append((kind, int(num)))
    return out


REQUIRED = {
    "lift": ("id", "liftType", "status", "sources"),
    "run": ("id", "uses", "sources"),
    "skiArea": ("id", "status", "sources"),
}


def check_feature(feat: dict, kind: str) -> None:
    props = feat.get("properties")
    if feat.get("type") != "Feature" or not isinstance(props, dict):
        raise FormatError("not a GeoJSON feature")
    if props.get("type") != kind:
        raise FormatError(f"expected properties.type {kind!r}, got {props.get('type')!r}")
    missing = [k for k in REQUIRED[kind] if k not in props]
    if missing:
        raise FormatError(f"{kind} {props.get('id')}: missing {missing}")
    geom = feat.get("geometry")
    if not isinstance(geom, dict) or "type" not in geom or "coordinates" not in geom:
        raise FormatError(f"{kind} {props.get('id')}: no geometry")


# --- adapter: features -> records in namespace `openskidata` ---------------------------------------------------
#
# Used for two things. Always: ski areas, which group lifts and runs (raw OpenStreetMap does not do that
# reliably). As the stand-in backbone when no OpenStreetMap extract is available: lifts, their stations and
# runs. OpenSkiData is derived from OpenStreetMap, so its attributes are written back in OpenStreetMap's tag
# vocabulary where the translation is exact; the rest stays under `openskidata:`. It does not carry pylons,
# snow guns, node identities or object versions, so a page built from it says `complete.towers = false`.

NS = "openskidata"

_BOOL_TAGS_LIFT = {"detachable": "aerialway:detachable", "bubble": "aerialway:bubble",
                   "heating": "aerialway:heating", "oneway": "oneway", "tunnel": "tunnel"}
_TEXT_TAGS_LIFT = {"name": "name", "ref": "ref", "refFRCAIRN": "ref:FR:CAIRN", "occupancy": "aerialway:occupancy",
                   "capacity": "aerialway:capacity", "access": "access", "operator": "operator",
                   "startDate": "start_date", "colour": "colour", "description": "description",
                   "wikidataID": "wikidata"}
_BOOL_TAGS_RUN = {"lit": "piste:lit", "gladed": "gladed", "oneway": "piste:oneway", "patrolled": "patrolled",
                  "snowmaking": "snowmaking", "snowfarming": "snowfarming", "tunnel": "tunnel"}
_TEXT_TAGS_RUN = {"name": "name", "ref": "ref", "difficulty": "piste:difficulty", "grooming": "piste:grooming",
                  "description": "description", "wikidataID": "wikidata"}


def _text(v) -> str:
    return "yes" if v is True else "no" if v is False else str(v)


def _duration_tag(seconds) -> tuple[str, str]:
    """OpenSkiData gives a ride time in seconds; the map tag is written as minutes and seconds. Whole
    seconds are rewritten exactly; anything else stays under the source's own key."""
    s = str(seconds)
    if s.isdigit():
        n = int(s)
        h, m, sec = n // 3600, n % 3600 // 60, n % 60
        return "aerialway:duration", (f"{h}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}")
    return "openskidata:duration_s", s


def _common_tags(props: dict, tags: dict) -> None:
    tags["openskidata:status"] = str(props.get("status"))
    codes = sorted({p["iso3166_2"] for p in places(props) if p.get("iso3166_2")})
    if codes:
        tags["openskidata:iso3166_2"] = ";".join(codes)
    sites = [w for w in props.get("websites") or [] if w]
    if sites:
        tags["website"] = ";".join(sites)


def _area_ids(props: dict) -> list[str]:
    return sorted(a["properties"]["id"] for a in props.get("skiAreas") or [])


def _nodes(owner: str, coords) -> list:
    return [[f"{owner}#{i}", common.e7(str(c[0])), common.e7(str(c[1]))] for i, c in enumerate(coords)]


def _crosswalks(rec: dict, props: dict) -> list[dict]:
    """A record of this namespace and the OpenStreetMap objects the publisher says it was built from."""
    return [{"kind": "crosswalk", "a": [NS, rec["kind"], rec["id"]], "b": ["osm", kind, num],
             "basis": "mapped", "rule": "openskidata.sources"} for kind, num in osm_sources(props)]


def lift_records(feat: dict) -> list[dict]:
    """One lift feature to a way, its station nodes and their crosswalks to OpenStreetMap identities."""
    check_feature(feat, "lift")
    props, geom = feat["properties"], feat["geometry"]
    if geom["type"] != "LineString":
        raise FormatError(f"lift {props['id']}: geometry {geom['type']}")
    lift_type = props["liftType"]
    tags = {}
    if lift_type == "funicular":
        tags["railway"] = "funicular"
    elif lift_type == "railway":
        tags["openskidata:liftType"] = "railway"  # rack railways and the like: no lift tag is claimed
    else:
        tags["aerialway"] = lift_type
    for src, key in _TEXT_TAGS_LIFT.items():
        if props.get(src) not in (None, ""):
            tags[key] = _text(props[src])
    for src, key in _BOOL_TAGS_LIFT.items():
        if props.get(src) is not None:
            tags[key] = _text(props[src])
    if props.get("duration") is not None:
        k, v = _duration_tag(props["duration"])
        tags[k] = v
    _common_tags(props, tags)
    way = {"kind": "way", "ns": NS, "id": props["id"], "basis": "mapped", "tags": tags,
           "nodes": _nodes(props["id"], geom["coordinates"]), "areas": _area_ids(props)}
    if "aerialway" in tags and tags["aerialway"] not in _LIFT_VALUES and "railway" not in tags:
        raise FormatError(f"lift {props['id']}: liftType {lift_type!r} is not in the table")
    if "aerialway" in tags or "railway" in tags:
        way["type"] = "lift"
    out = [way] + _crosswalks(way, props)
    for st in props.get("stations") or []:
        sp, sg = st["properties"], st["geometry"]
        if sg["type"] != "Point":
            raise FormatError(f"station {sp.get('id')}: geometry {sg['type']}")
        stags = {"aerialway": "station", "openskidata:lift": props["id"]}
        if sp.get("name"):
            stags["name"] = str(sp["name"])
        if sp.get("position"):
            stags["openskidata:position"] = str(sp["position"])
        entry, exit_ = sp.get("entry"), sp.get("exit")
        if entry is not None or exit_ is not None:
            stags["aerialway:access"] = ("both" if entry and exit_ else "entry" if entry else
                                         "exit" if exit_ else "no")
        b = sp.get("building")
        if isinstance(b, dict):
            if b.get("buildingType"):
                stags["building"] = str(b["buildingType"])
            for k in ("footprintInSquareMeters", "levels", "material", "colour", "roofColour"):
                if b.get(k) is not None:
                    stags[f"openskidata:building:{k}"] = str(b[k])
        node = {"kind": "node", "ns": NS, "id": sp["id"], "lonE7": common.e7(str(sg["coordinates"][0])),
                "latE7": common.e7(str(sg["coordinates"][1])), "basis": "mapped", "tags": stags,
                "type": "station"}
        out.append(node)
        out.extend(_crosswalks(node, sp))
        if isinstance(b, dict):
            out.extend({"kind": "crosswalk", "a": [NS, "node", sp["id"]], "b": ["osm", kind, num],
                        "basis": "mapped", "rule": "openskidata.station.building"}
                       for kind, num in osm_sources(b))
    return out


def run_records(feat: dict) -> list[dict]:
    """One run feature to a way (a line, or a closed way with `area=yes`), or to a multipolygon relation with
    one way per ring when the area has holes."""
    check_feature(feat, "run")
    props, geom = feat["properties"], feat["geometry"]
    tags = {"piste:type": ";".join(props["uses"])}
    for src, key in _TEXT_TAGS_RUN.items():
        if props.get(src) not in (None, ""):
            tags[key] = _text(props[src])
    for src, key in _BOOL_TAGS_RUN.items():
        if props.get(src) is not None:
            tags[key] = _text(props[src])
    if props.get("difficultyConvention"):
        tags["openskidata:difficultyConvention"] = str(props["difficultyConvention"])
    _common_tags(props, tags)
    rid, areas = props["id"], _area_ids(props)
    if geom["type"] == "LineString":
        main = {"kind": "way", "ns": NS, "id": rid, "basis": "mapped", "tags": tags, "type": "piste",
                "nodes": _nodes(rid, geom["coordinates"]), "areas": areas}
        return [main] + _crosswalks(main, props)
    if geom["type"] != "Polygon":
        raise FormatError(f"run {rid}: geometry {geom['type']}")
    rings = geom["coordinates"]
    tags["area"] = "yes"
    if len(rings) == 1:
        main = {"kind": "way", "ns": NS, "id": rid, "basis": "mapped", "tags": tags, "type": "piste",
                "nodes": _ring_nodes(rid, rings[0]), "areas": areas}
        return [main] + _crosswalks(main, props)
    tags["type"] = "multipolygon"
    members, out = [], []
    for k, ring in enumerate(rings):
        wid = f"{rid}#ring/{k}"
        out.append({"kind": "way", "ns": NS, "id": wid, "basis": "mapped", "tags": {},
                    "nodes": _ring_nodes(wid, ring)})
        members.append({"ref": [NS, "way", wid], "role": "outer" if k == 0 else "inner"})
    main = {"kind": "relation", "ns": NS, "id": rid, "basis": "mapped", "tags": tags, "type": "piste",
            "members": members, "areas": areas}
    return [main] + out + _crosswalks(main, props)


def _ring_nodes(owner: str, ring) -> list:
    """A GeoJSON ring repeats its first point at the end; a closed way repeats the first node instead."""
    nodes = _nodes(owner, ring)
    if len(nodes) > 1 and nodes[0][1:3] == nodes[-1][1:3]:
        nodes[-1] = list(nodes[0])
    return nodes


def ski_area_record(feat: dict) -> list[dict]:
    """One ski area to a relation of type `resort_area`. Members (its lifts and runs) are added by the index.

    Geometry is kept only when the area is built from an OpenStreetMap object. Point-only areas, some of
    which come from a third-party list with restrictive terms, are kept as names without geometry and without
    that list's identifiers (ski/DATA-SOURCES.md section 1)."""
    check_feature(feat, "skiArea")
    props, geom = feat["properties"], feat["geometry"]
    aid = props["id"]
    tags = {"openskidata:type": "skiArea"}
    if props.get("name"):
        tags["name"] = str(props["name"])
    if props.get("activities"):
        tags["openskidata:activities"] = ";".join(props["activities"])
    if props.get("runConvention"):
        tags["openskidata:runConvention"] = str(props["runConvention"])
    if props.get("wikidataID"):
        tags["wikidata"] = str(props["wikidataID"])
    _common_tags(props, tags)
    has_osm = bool(osm_sources(props))
    # Where the area comes from, without the third-party list's identifiers.
    tags["openskidata:source"] = ("openstreetmap" if has_osm else
                                  "third-party-list" if props.get("sources") else "generated")
    rec = {"kind": "relation", "ns": NS, "id": aid, "basis": "mapped", "tags": tags, "type": "resort_area",
           "members": []}
    out = [rec]
    if has_osm and geom["type"] in ("Polygon", "MultiPolygon"):
        polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        k = 0
        for poly in polys:
            for r, ring in enumerate(poly):
                wid = f"{aid}#ring/{k}"
                out.append({"kind": "way", "ns": NS, "id": wid, "basis": "mapped", "tags": {},
                            "nodes": _ring_nodes(wid, ring)})
                rec["members"].append({"ref": [NS, "way", wid], "role": "outer" if r == 0 else "inner"})
                k += 1
        tags["openskidata:geometry"] = "area"
    else:
        tags["openskidata:geometry"] = "none"
    out.extend(_crosswalks(rec, props))
    return out


_LIFT_VALUES = ("cable_car", "chair_lift", "drag_lift", "gondola", "j-bar", "magic_carpet", "mixed_lift",
                "platter", "rope_tow", "t-bar")
