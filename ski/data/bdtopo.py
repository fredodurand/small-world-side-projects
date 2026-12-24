"""IGN BD TOPO `transport_par_cable` lines as records in namespace `bdtopo`.

Each line becomes a way. Its vertices have no identity of their own in the source, so a vertex is identified
by its owner and ordinal (`<cleabs>#<i>`, contracts/CONVENTIONS.md section 1). The source's altitude stays a
string tag on the vertex (`bdtopo:z`, metres as published by IGN).
"""
from __future__ import annotations

import re
from pathlib import Path

import common

NS = "bdtopo"

# `nature` -> (map tags that say the same thing, lift group, is it a passenger lift).
# "Télécabine, téléphérique" covers gondolas and tramways alike, so no `aerialway` value is claimed for it.
NATURE = {
    "Télésiège": ({"aerialway": "chair_lift"}, "chair", True),
    "Téléski": ({"aerialway": "drag_lift"}, "surface", True),
    "Télécabine, téléphérique": ({}, "gondola_or_tram", True),
    "Tapis roulant de stations de montagne": ({"aerialway": "magic_carpet"}, "carpet", True),
    "Autre remontée mécanique": ({}, "other", True),
    "Câble transporteur": ({"aerialway": "goods"}, "other", False),
    "Tyrolienne géante": ({"aerialway": "zip_line"}, "other", False),
}

_SOURCE_ID = re.compile(r"^\s*([A-Za-z_]+)\s*:\s*([0-9A-Za-z]+)\s*$")


class FormatError(Exception):
    pass


def source_identifiers(text) -> list[tuple[str, str]]:
    """`identifiants_sources` to (prefix, number) pairs: "STRMTG:740037/STRMTG:740038" has two."""
    out = []
    for part in (text or "").split("/"):
        m = _SOURCE_ID.match(part)
        if m:
            out.append((m.group(1).upper(), m.group(2).upper()))
    return out


def record(feature: dict) -> dict:
    props = feature.get("properties") or {}
    geom = feature.get("geometry") or {}
    cleabs = props.get("cleabs")
    if not cleabs or geom.get("type") != "LineString":
        raise FormatError(f"unexpected BD TOPO feature: {str(feature)[:120]}")
    nature = props.get("nature")
    if nature not in NATURE:
        raise FormatError(f"BD TOPO nature not in the table: {nature!r}")
    mapped_tags, _group, is_lift = NATURE[nature]
    tags = dict(mapped_tags)
    if props.get("toponyme"):
        tags["name"] = str(props["toponyme"])
    for k, v in props.items():
        if v is not None and v != "" and k != "cleabs":
            tags[f"bdtopo:{k}"] = str(v)
    nodes = []
    for i, c in enumerate(geom["coordinates"]):
        node = [f"{cleabs}#{i}", common.e7(str(c[0])), common.e7(str(c[1]))]
        if len(c) > 2:
            node.append({"bdtopo:z": str(c[2])})
        nodes.append(node)
    rec = {"kind": "way", "ns": NS, "id": cleabs, "basis": "mapped", "tags": tags, "nodes": nodes}
    if is_lift:
        rec["type"] = "lift"
    return rec


def lift_group(rec: dict) -> str:
    return NATURE[rec["tags"]["bdtopo:nature"]][1]


def read_pages(paths) -> list[dict]:
    """The WFS pages written by fetch.py, to records sorted by identity. A feature seen twice (a paging
    overlap) must be identical, else the read fails."""
    by_id = {}
    for p in sorted(Path(x) for x in paths):
        doc = common.loads_keep_decimals(p.read_text(encoding="utf-8"))
        for feat in doc.get("features", []):
            rec = record(feat)
            if rec["id"] in by_id and by_id[rec["id"]] != rec:
                raise FormatError(f"BD TOPO feature {rec['id']} differs between pages")
            by_id[rec["id"]] = rec
    return [by_id[k] for k in sorted(by_id)]
