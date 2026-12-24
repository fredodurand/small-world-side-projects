"""Explicit links between namespaces, each with a basis and the rule that made it.

Three passes over the French data, strongest evidence first. A row or a lift joined by an earlier pass is
never offered to a later one.

1. `ref:FR:CAIRN` on a map lift equals a registry number                         -> basis `mapped`
   `identifiants_sources = STRMTG:<number>` on a BD TOPO line                     -> basis `mapped`
2. `bdtopo-geometry+class+length`: the row has a BD TOPO line (pass 1); a map lift of a compatible class,
   with the registry length, ends where that line ends                            -> basis `inferred`
3. `resort+class+length+name`: a map lift in a ski area that speaks for the row's resort, of a compatible
   class, with the registry length and the row's name                             -> basis `inferred`

Passes 2 and 3 accept a pair only when it is unique both ways (one candidate lift for the row, one candidate
row for the lift). Nothing is ever joined by position alone. `holdout` measures how often each rule is
right by hiding registry numbers that are mapped.
"""
from __future__ import annotations

import math
import re
import unicodedata

import bdtopo
import cairn
import model

# --- parameters (tools, not policies: each has a default and the reason for it) -----------------------------

# Relative difference allowed between the registry length and the map lift's length along the slope.
# Measured on 2,463 lifts joined by number (24 December 2026): the registry length agrees with the slope
# length sqrt(horizontal^2 + drop^2), median ratio 0.994, and 88 % of pairs fall within 10 %.
LENGTH_TOLERANCE = 0.10

# Largest distance allowed between the ends of a map lift and the ends of the BD TOPO line of the same lift.
# Measured on 2,152 lifts that carry the registry number in both sources: median 8 m, 95 % within 60 m.
ENDPOINT_TOLERANCE_M = 60.0

# A ski area speaks for a registry resort when at least this share of the area's number-joined lifts belong
# to that resort. Keeps a linked domain (several resorts under one lift pass) from offering one resort's
# lifts to another resort's rows.
MIN_RESORT_SHARE = 0.5

# Whether pass 3 may join a row to the single lift left by resort, class and length when the names do not
# agree. Off: on the hold-out of 24 December 2026 this rule alone was right 48 times and wrong 23 times
# (68 %), against 173 and 9 (95 %) with the name and 1,890 and 50 (97 %) for the BD TOPO geometry pass.
# Such rows are counted as `rows_single_candidate_by_resort_unconfirmed` instead of joined.
ACCEPT_RESORT_WITHOUT_NAME = False

# Lifts in these states are not offered to the inferred passes: the registry is a stock of existing lifts.
EXCLUDED_STATUS = ("abandoned", "proposed", "planned", "construction")

# Registry class -> map lift values accepted as the same kind of lift. From the lifts joined by number:
# RDP is mapped as platter 618, drag_lift 327, j-bar 14; RCOB as rope_tow 22, platter 7, drag_lift 5;
# TMV as cable_car 3, gondola 2; TBP as cable_car 3; TSCD as mixed_lift 23 of 24.
COMPATIBLE = {
    "chair_fixed": ("chair_lift",),
    "chair_detachable": ("chair_lift",),
    "chair_gondola_mix": ("mixed_lift",),
    "gondola": ("gondola",),
    "multi_rope_gondola": ("gondola", "cable_car"),
    "tram_reversible": ("cable_car", "gondola"),
    "funicular": ("funicular",),
    "t_bar": ("t-bar", "platter", "drag_lift", "j-bar"),
    "platter": ("t-bar", "platter", "drag_lift", "j-bar"),
    "platter_detachable": ("t-bar", "platter", "drag_lift", "j-bar"),
    "j_bar": ("t-bar", "platter", "drag_lift", "j-bar"),
    "rope_tow": ("rope_tow", "drag_lift", "platter"),
    "carpet": ("magic_carpet",),
}
BDTOPO_COMPATIBLE = {  # BD TOPO lift group -> map lift values
    "chair": ("chair_lift", "mixed_lift"),
    "surface": ("t-bar", "platter", "drag_lift", "j-bar", "rope_tow"),
    "gondola_or_tram": ("gondola", "cable_car"),
    "carpet": ("magic_carpet",),
    "other": ("rope_tow", "drag_lift", "platter", "funicular", "magic_carpet"),
}

# Words that say what kind of lift it is, dropped before two lift names are compared.
_NAME_STOP = frozenset("telesiege teleski telecabine telepherique telecorde tapis roulant funiculaire tk ts "
                       "tsd tsf tc tcd tph tsdb de du des d la le les l a au aux et".split())


def split_refs(text) -> list[str]:
    """A `ref:FR:CAIRN` value may hold several numbers."""
    return [cairn.normalise_number(p) for p in re.split(r"[;,/\s]+", text or "") if p.strip()]


def normalise_name(text) -> frozenset:
    """A lift name as a set of significant words: accents and case dropped, type words removed."""
    s = unicodedata.normalize("NFKD", str(text or "")).casefold()
    s = "".join(c for c in s if not unicodedata.combining(c))
    return frozenset(w for w in re.split(r"[^0-9a-z]+", s) if w and w not in _NAME_STOP)


def lift_value(way: dict) -> str | None:
    tags = way["tags"]
    return tags.get("aerialway") or ("funicular" if tags.get("railway") == "funicular" else None)


def lift_status(way: dict) -> str:
    return way["tags"].get("openskidata:status", "operating")


def slope_length_m(way: dict, drop_text) -> float:
    try:
        drop = float(drop_text or 0)
    except ValueError:
        drop = 0.0
    return math.hypot(model.polyline_m(way["nodes"]), drop)


def length_ratio(way: dict, row: dict):
    """Map slope length over registry length, or None when the registry has no usable length."""
    try:
        reg = float(row["fields"].get("length_m", ""))
    except ValueError:
        return None
    if reg <= 0:
        return None
    return slope_length_m(way, row["fields"].get("drop_m")) / reg


def class_compatible(way: dict, row: dict) -> bool:
    cls = row["lift_class"]["value"]
    if cls is None or lift_value(way) not in COMPATIBLE[cls]:
        return False
    # A grip tagged on the map outranks our inference: never join a lift tagged fixed to a detachable row.
    tagged = model.lift_class_from_tags(way["tags"])["value"]
    if tagged in ("chair_fixed", "chair_detachable") and cls in ("chair_fixed", "chair_detachable"):
        return tagged == cls
    return True


def endpoint_distance_m(a_nodes, b_nodes) -> float:
    """How far apart two lines' ends are, in the better of the two orientations."""
    def d(p, q):
        return model.segment_m(p[1], p[2], q[1], q[2])
    same = max(d(a_nodes[0], b_nodes[0]), d(a_nodes[-1], b_nodes[-1]))
    flipped = max(d(a_nodes[0], b_nodes[-1]), d(a_nodes[-1], b_nodes[0]))
    return min(same, flipped)


def _xw(way, row_id, basis, rule, evidence=None) -> dict:
    rec = {"kind": "crosswalk", "a": [way["ns"], "way", way["id"]], "b": [cairn.NS, "row", row_id],
           "basis": basis, "rule": rule}
    if evidence:
        rec["evidence"] = evidence
    return rec


def _mutual(candidates: dict) -> list[tuple]:
    """`candidates`: row id -> list of (lift key, way, evidence). Keep the pairs unique in both directions."""
    rows_of_lift = {}
    for rid, cands in candidates.items():
        for key, _way, _ev in cands:
            rows_of_lift.setdefault(key, set()).add(rid)
    return [(rid, cands[0][1], cands[0][2]) for rid, cands in sorted(candidates.items())
            if len(cands) == 1 and len(rows_of_lift[cands[0][0]]) == 1]


def build(lifts: list[dict], rows: list[dict], bd_lines: list[dict], areas_of: dict | None = None,
          *, length_tolerance: float = LENGTH_TOLERANCE, endpoint_tolerance_m: float = ENDPOINT_TOLERANCE_M,
          min_resort_share: float = MIN_RESORT_SHARE,
          accept_resort_without_name: bool = ACCEPT_RESORT_WITHOUT_NAME) -> tuple[list[dict], dict]:
    """All crosswalks to the registry, and the numbers the completeness report needs.

    `lifts`: map lift ways (any map namespace). `areas_of`: lift key `(ns, id)` -> ski-area ids, for pass 3.
    """
    areas_of = areas_of or {}
    row_by_id = {r["id"]: r for r in rows}
    out: list[dict] = []
    stats = {"rows": len(rows), "lifts": len(lifts),
             "parameters": {"length_tolerance": f"{length_tolerance:.2f}",
                            "endpoint_tolerance_m": f"{endpoint_tolerance_m:.1f}",
                            "min_resort_share": f"{min_resort_share:.2f}",
                            "accept_resort_without_name": "yes" if accept_resort_without_name else "no"}}

    # ---- pass 1: registry number on the map lift ------------------------------------------------------------
    row_rule: dict[str, str] = {}          # row id -> rule of its first (strongest) join to a map lift
    lifts_of_row: dict[str, list] = {}
    claimed = set()                        # lift keys that state a registry number, valid or not
    dangling = 0
    for way in lifts:
        refs = split_refs(way["tags"].get("ref:FR:CAIRN"))
        if refs:
            claimed.add((way["ns"], way["id"]))
        for ref in refs:
            if ref in row_by_id:
                out.append(_xw(way, ref, "mapped", "ref:FR:CAIRN"))
                row_rule.setdefault(ref, "ref:FR:CAIRN")
                lifts_of_row.setdefault(ref, []).append(way)
            else:
                dangling += 1
    stats["map_refs_not_in_registry"] = dangling
    stats["rows_joined_by_number"] = len(row_rule)
    stats["rows_joined_by_number_to_several_lifts"] = sum(1 for v in lifts_of_row.values() if len(v) > 1)

    # ---- pass 1 for BD TOPO: its source identifier ----------------------------------------------------------
    bd_of_row: dict[str, list] = {}
    bd_stats = {"lines": len(bd_lines), "identifiers_not_in_registry": 0, "identifiers_other_prefix": 0}
    for line in bd_lines:
        for prefix, number in bdtopo.source_identifiers(line["tags"].get("bdtopo:identifiants_sources")):
            if prefix != "STRMTG":
                bd_stats["identifiers_other_prefix"] += 1
                continue
            rid = cairn.normalise_number(number)
            if rid not in row_by_id:
                bd_stats["identifiers_not_in_registry"] += 1
                continue
            out.append({"kind": "crosswalk", "a": [line["ns"], "way", line["id"]], "b": [cairn.NS, "row", rid],
                        "basis": "mapped", "rule": "bdtopo.identifiants_sources=STRMTG"})
            bd_of_row.setdefault(rid, []).append(line)
    bd_stats["rows_joined"] = len(bd_of_row)
    stats["bdtopo"] = bd_stats

    def free_lifts():
        return [w for w in lifts if (w["ns"], w["id"]) not in claimed
                and lift_status(w) not in EXCLUDED_STATUS and lift_value(w)]

    def test(way, row):
        """Class and length test shared by the inferred passes. Returns the length ratio or None."""
        if not class_compatible(way, row):
            return None
        ratio = length_ratio(way, row)
        if ratio is None or abs(ratio - 1.0) > length_tolerance:
            return None
        return ratio

    # ---- pass 2: BD TOPO geometry + class + length ----------------------------------------------------------
    candidates = {}
    for rid in sorted(bd_of_row):
        if rid in row_rule:
            continue
        row, cands = row_by_id[rid], []
        for way in free_lifts():
            ratio = test(way, row)
            if ratio is None:
                continue
            best = min(((endpoint_distance_m(way["nodes"], line["nodes"]), line) for line in bd_of_row[rid]),
                       key=lambda t: (t[0], t[1]["id"]))
            if best[0] <= endpoint_tolerance_m:
                cands.append(((way["ns"], way["id"]), way,
                              {"bdtopo": best[1]["id"], "endpoint_distance_m": f"{best[0]:.1f}",
                               "length_ratio": f"{ratio:.3f}"}))
        if cands:
            candidates[rid] = cands
    accepted = _mutual(candidates)
    for rid, way, ev in accepted:
        out.append(_xw(way, rid, "inferred", "bdtopo-geometry+class+length", ev))
        row_rule[rid] = "bdtopo-geometry+class+length"
        claimed.add((way["ns"], way["id"]))
    stats["rows_joined_by_bdtopo_geometry"] = len(accepted)
    stats["rows_ambiguous_by_bdtopo_geometry"] = len(candidates) - len(accepted)

    # ---- pass 3: resort + class + length (+ name) -----------------------------------------------------------
    # Which ski areas speak for which registry resort, learnt from the joins made so far.
    area_resorts: dict[str, dict] = {}
    for xw in out:
        if xw["b"][0] != cairn.NS or xw["a"][0] == bdtopo.NS:
            continue
        resort = row_by_id[xw["b"][2]]["fields"].get("resort", "")
        for area in areas_of.get((xw["a"][0], xw["a"][2]), ()):
            counts = area_resorts.setdefault(area, {})
            counts[resort] = counts.get(resort, 0) + 1
    areas_of_resort: dict[str, set] = {}
    for area, counts in area_resorts.items():
        total = sum(counts.values())
        for resort, n in counts.items():
            if n >= min_resort_share * total:
                areas_of_resort.setdefault(resort, set()).add(area)
    stats["resorts"] = len({r["fields"].get("resort", "") for r in rows})
    stats["resorts_with_a_ski_area"] = len(areas_of_resort)

    candidates, by_name = {}, {}
    pool = free_lifts()
    for row in rows:
        rid = row["id"]
        if rid in row_rule or row["lift_class"]["value"] is None:
            continue
        resort_areas = areas_of_resort.get(row["fields"].get("resort", ""), set())
        if not resort_areas:
            continue
        cands = []
        for way in pool:
            shared = sorted(resort_areas.intersection(areas_of.get((way["ns"], way["id"]), ())))
            if not shared:
                continue
            ratio = test(way, row)
            if ratio is None:
                continue
            cands.append(((way["ns"], way["id"]), way,
                          {"resort": row["fields"]["resort"], "ski_area": shared[0],
                           "length_ratio": f"{ratio:.3f}"}))
        if not cands:
            continue
        candidates[rid] = cands
        want = normalise_name(row["fields"].get("name"))
        named = [c for c in cands if want and normalise_name(c[1]["tags"].get("name")) == want]
        if len(named) == 1:
            by_name[rid] = named
    # Name first: a lift whose name equals the row's, among lifts already passing resort, class and length.
    accepted_name = _mutual(by_name)
    for rid, way, ev in accepted_name:
        out.append(_xw(way, rid, "inferred", "resort+class+length+name", ev))
        row_rule[rid] = "resort+class+length+name"
        claimed.add((way["ns"], way["id"]))
    rest = {rid: [c for c in cands if c[0] not in claimed] for rid, cands in candidates.items()
            if rid not in row_rule}
    rest = {rid: c for rid, c in rest.items() if c}
    single = _mutual(rest)
    accepted_plain = single if accept_resort_without_name else []
    for rid, way, ev in accepted_plain:
        out.append(_xw(way, rid, "inferred", "resort+class+length", ev))
        row_rule[rid] = "resort+class+length"
        claimed.add((way["ns"], way["id"]))
    stats["rows_joined_by_resort_and_name"] = len(accepted_name)
    stats["rows_joined_by_resort"] = len(accepted_plain)
    stats["rows_single_candidate_by_resort_unconfirmed"] = len(single) - len(accepted_plain)
    stats["rows_ambiguous_by_resort"] = len(rest) - len(single)

    # ---- the join rate, by registry category ----------------------------------------------------------------
    by_category: dict[str, dict] = {}
    for row in rows:
        code = row["fields"].get("category", "")
        c = by_category.setdefault(code, {"rows": 0, "mapped": 0, "inferred": 0, "bdtopo": 0,
                                          "class": row["lift_class"]["value"] or "none"})
        c["rows"] += 1
        rule = row_rule.get(row["id"])
        if rule == "ref:FR:CAIRN":
            c["mapped"] += 1
        elif rule:
            c["inferred"] += 1
        if row["id"] in bd_of_row:
            c["bdtopo"] += 1
    stats["by_category"] = by_category
    stats["rows_joined_to_a_map_lift"] = len(row_rule)
    stats["rows_with_map_lift_or_bdtopo"] = len(set(row_rule) | set(bd_of_row))

    out.sort(key=sort_key)
    return out, stats


def sort_key(xw: dict):
    def side(t):
        return (t[0], t[1], 0 if isinstance(t[2], int) else 1, t[2] if isinstance(t[2], int) else 0, str(t[2]))
    return (side(xw["a"]), side(xw["b"]), xw["rule"])


def holdout(lifts: list[dict], rows: list[dict], bd_lines: list[dict], areas_of: dict | None = None,
            folds: int = 5, **parameters) -> dict:
    """How often are the inferred passes right? Measured where the truth is mapped.

    The rows joined by number are split into `folds` groups by their rank in registry-number order. For
    each group in turn the registry number is hidden on the map lifts of those rows, the passes run, and
    every inferred join made for a hidden row is compared with the hidden truth. Each row is hidden once.
    """
    truth: dict[str, set] = {}
    for way in lifts:
        for ref in split_refs(way["tags"].get("ref:FR:CAIRN")):
            truth.setdefault(ref, set()).add((way["ns"], way["id"]))
    known = sorted(r["id"] for r in rows if r["id"] in truth)
    score = {"rows_hidden": len(known), "folds": folds, "by_rule": {}}
    for fold in range(folds):
        hidden = {rid for i, rid in enumerate(known) if i % folds == fold}
        hidden_lifts = set().union(*(truth[r] for r in hidden)) if hidden else set()
        masked = []
        for way in lifts:
            if (way["ns"], way["id"]) in hidden_lifts:
                way = dict(way, tags={k: v for k, v in way["tags"].items() if k != "ref:FR:CAIRN"})
            masked.append(way)
        xws, _stats = build(masked, rows, bd_lines, areas_of, **parameters)
        for xw in xws:
            if xw["basis"] != "inferred" or xw["b"][0] != cairn.NS:
                continue
            rid, lift = xw["b"][2], (xw["a"][0], xw["a"][2])
            rule = score["by_rule"].setdefault(xw["rule"], {"right": 0, "wrong": 0, "unknowable": 0})
            if rid in hidden:
                rule["right" if lift in truth[rid] else "wrong"] += 1
            elif lift in hidden_lifts:
                rule["wrong"] += 1  # a hidden lift given to a row that is not its own
            else:
                rule["unknowable"] += 1  # neither side has a mapped truth: the real inferred joins
    total_right = sum(r["right"] for r in score["by_rule"].values())
    total_wrong = sum(r["wrong"] for r in score["by_rule"].values())
    score["joined"] = total_right + total_wrong
    score["right"] = total_right
    score["wrong"] = total_wrong
    return score
