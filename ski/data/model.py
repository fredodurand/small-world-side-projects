"""The record model shared by every adapter, the index and the page cut.

Records are plain dicts shaped like the map source (ski/DESIGN.md section 2). Inside the index a way carries
its nodes inline, `[id, lonE7, latE7]` or `[id, lonE7, latE7, tags]`, so that a page can be cut by reading
only the records it needs; the page cut turns them into the page's shared `nodes` array and `refs` indices.

Every adapter writes OpenStreetMap's tag vocabulary for the attributes it can translate exactly, so that the
consumer never branches on the source; what cannot be translated stays under a `<namespace>:` prefix.
"""
from __future__ import annotations

import math

# aerialway values that are passenger lifts. Deliberately a closed list: `zip_line`, `goods`, `explosive`,
# `canopy`, `yes` and the like are kept with their tags but are not typed as lifts.
LIFT_AERIALWAY = ("cable_car", "chair_lift", "drag_lift", "gondola", "j-bar", "magic_carpet", "mixed_lift",
                  "platter", "rope_tow", "t-bar")

RECORD_TYPES = ("lift", "tower", "station", "piste", "snow_gun", "resort_area")

# The lift classes of ski/DESIGN.md section 3.
LIFT_CLASSES = ("chair_fixed", "chair_detachable", "gondola", "chair_gondola_mix", "tram_reversible",
                "multi_rope_gondola", "funicular", "t_bar", "platter", "platter_detachable", "j_bar",
                "rope_tow", "carpet")

# Coarser groups, used where the grip or the hanger is not known and for the class test of the crosswalk.
CLASS_GROUP = {
    "chair_fixed": "chair", "chair_detachable": "chair",
    "gondola": "gondola", "multi_rope_gondola": "gondola",
    "chair_gondola_mix": "mix",
    "tram_reversible": "tram",
    "funicular": "funicular",
    "t_bar": "surface", "platter": "surface", "platter_detachable": "surface", "j_bar": "surface",
    "rope_tow": "rope_tow",
    "carpet": "carpet",
}
GROUPS = ("chair", "gondola", "mix", "tram", "funicular", "surface", "rope_tow", "carpet", "other")


def record_type(kind: str, tags: dict):
    """The typed role of a map record, from its tags alone. None for plain vertices and member ways."""
    aw = tags.get("aerialway")
    if aw == "station":
        return "station"
    if kind == "node":
        if aw == "pylon":
            return "tower"
        if tags.get("man_made") == "snow_cannon":
            return "snow_gun"
        return None
    if kind == "way" and (aw in LIFT_AERIALWAY or tags.get("railway") == "funicular"):
        return "lift"
    if "piste:type" in tags:
        return "piste"
    if tags.get("landuse") == "winter_sports" or (kind == "relation" and tags.get("site") == "piste"):
        return "resort_area"
    return None


_YES = ("yes", "true", "1")
_NO = ("no", "false", "0")


def lift_class_from_tags(tags: dict) -> dict:
    """Lift class and group from map tags, with the rule that produced them.

    `value` is a class of ski/DESIGN.md only when the tags decide it. A chairlift without
    `aerialway:detachable` has no class here (group `chair`): the tagging convention that an untagged
    chairlift is detachable is not used (ski/DATA-SOURCES.md). The same holds for platters, whose grip the
    map does not record, and for `drag_lift`, which does not say which surface lift it is.
    """
    aw = tags.get("aerialway")
    det = (tags.get("aerialway:detachable") or "").strip().lower()
    value, group = None, "other"
    if aw == "chair_lift":
        group = "chair"
        value = "chair_detachable" if det in _YES else "chair_fixed" if det in _NO else None
    elif aw == "gondola":
        value, group = "gondola", "gondola"
    elif aw == "mixed_lift":
        value, group = "chair_gondola_mix", "mix"
    elif aw == "cable_car":
        value, group = "tram_reversible", "tram"
    elif aw == "t-bar":
        value, group = "t_bar", "surface"
    elif aw == "j-bar":
        value, group = "j_bar", "surface"
    elif aw in ("platter", "drag_lift"):
        group = "surface"
    elif aw == "rope_tow":
        value, group = "rope_tow", "rope_tow"
    elif aw == "magic_carpet":
        value, group = "carpet", "carpet"
    elif tags.get("railway") == "funicular":
        value, group = "funicular", "funicular"
    rule = f"aerialway={aw}" if aw else "railway=funicular" if group == "funicular" else "no lift tag"
    if group == "chair" and value:
        rule += f"+aerialway:detachable={det}"
    return {"value": value, "group": group, "basis": "mapped", "rule": rule}


# --- geometry on integer coordinates -------------------------------------------------------------------------

EARTH_RADIUS_M = 6371008.8  # mean radius; lengths here feed a tolerance test and a report, not a survey


def segment_m(lon1: int, lat1: int, lon2: int, lat2: int) -> float:
    """Great-circle distance between two E7 points, in metres (haversine)."""
    k = math.pi / 180.0 / 1e7
    p1, p2 = lat1 * k, lat2 * k
    dp, dl = p2 - p1, (lon2 - lon1) * k
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(a)))


def polyline_m(nodes) -> float:
    """Horizontal length of a way's inline nodes."""
    return sum(segment_m(a[1], a[2], b[1], b[2]) for a, b in zip(nodes, nodes[1:]))


def bounds_of_nodes(nodes):
    lons = [n[1] for n in nodes]
    lats = [n[2] for n in nodes]
    return [min(lons), min(lats), max(lons), max(lats)]


def bounds_union(a, b):
    if a is None:
        return list(b) if b is not None else None
    if b is None:
        return list(a)
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]


def bounds_intersect(a, b) -> bool:
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def _segment_hits_box(x1, y1, x2, y2, box) -> bool:
    """Exact integer test: does the closed segment touch the closed box? (Liang-Barsky on integers.)"""
    w, s, e, n = box
    dx, dy = x2 - x1, y2 - y1
    # t0/t1 kept as fractions num/den with den > 0, compared by cross-multiplication
    t0n, t0d, t1n, t1d = 0, 1, 1, 1
    for p, q in ((-dx, x1 - w), (dx, e - x1), (-dy, y1 - s), (dy, n - y1)):
        if p == 0:
            if q < 0:
                return False
            continue
        if p < 0:  # entering: t >= q/p
            num, den = -q, -p
            if num * t0d > t0n * den:
                t0n, t0d = num, den
        else:  # leaving: t <= q/p
            num, den = q, p
            if num * t1d < t1n * den:
                t1n, t1d = num, den
        if t0n * t1d > t1n * t0d:
            return False
    return True


def nodes_hit_box(nodes, box) -> bool:
    """Does a way (its vertices and segments) touch the window? Integer arithmetic, so the answer is the
    same on every machine."""
    if len(nodes) == 1:
        return box[0] <= nodes[0][1] <= box[2] and box[1] <= nodes[0][2] <= box[3]
    return any(_segment_hits_box(a[1], a[2], b[1], b[2], box) for a, b in zip(nodes, nodes[1:]))


def ident(rec) -> list:
    """Owner identity `[ns, kind, id]` of a record."""
    return [rec["ns"], rec["kind"], rec["id"]]


def ident_text(triple) -> str:
    return f"{triple[0]}:{triple[1]}/{triple[2]}"
