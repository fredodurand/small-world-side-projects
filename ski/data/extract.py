"""OpenStreetMap extract -> ski layer -> typed records in namespace `osm`.

Step 1 is the `osmium tags-filter` of ski/DATA-SOURCES.md, unchanged. Step 2 reads the filtered file through
osmium's OPL text format, which prints coordinates as decimal text: they go through `common.e7` and never
through binary floating point.

Usage:
    python3 ski/data/extract.py filter in.osm.pbf ski.osm.pbf
    python3 ski/data/extract.py records ski.osm.pbf [more.osm.pbf ...] --out records.jsonl
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

import common
import model

# The filter of ski/DATA-SOURCES.md section 1, verbatim. Pylon nodes come along as members of the lift ways
# because osmium adds referenced objects unless told otherwise. Note that it does not match
# `railway=funicular` (see the lane README, "Open conventions").
TAGS_FILTER = ("nwr/aerialway", "nwr/piste:type", "nwr/landuse=winter_sports", "r/site=piste",
               "n/man_made=snow_cannon")

NS = "osm"


def tags_filter(src: Path, dst: Path, expressions=TAGS_FILTER) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["osmium", "tags-filter", str(src), *expressions, "-o", str(dst), "--overwrite"],
                   check=True, stdout=subprocess.DEVNULL)


def to_opl(src: Path, dst: Path) -> None:
    """Any OSM file osmium reads (pbf, xml, opl) to OPL text."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["osmium", "cat", str(src), "-f", "opl", "-o", str(dst), "--overwrite"],
                   check=True, stdout=subprocess.DEVNULL)


# --- OPL ---------------------------------------------------------------------------------------------------

_ESCAPE = re.compile(r"%([0-9a-fA-F]*)%")


def _unescape(s: str) -> str:
    return _ESCAPE.sub(lambda m: chr(int(m.group(1), 16)), s) if "%" in s else s


def _tags(field: str) -> dict:
    out = {}
    if field:
        for pair in field.split(","):
            k, _, v = pair.partition("=")
            out[_unescape(k)] = _unescape(v)
    return out


def parse_opl_line(line: str):
    """One OPL line to a raw object dict, or None for a deleted or empty one."""
    line = line.rstrip("\n")
    if not line or line[0] not in "nwr":
        return None
    parts = line.split(" ")
    obj = {"kind": {"n": "node", "w": "way", "r": "relation"}[line[0]], "id": int(parts[0][1:]), "tags": {}}
    for p in parts[1:]:
        if not p:
            continue
        c, rest = p[0], p[1:]
        if c == "v" and rest:
            obj["version"] = int(rest)
        elif c == "d" and rest == "D":
            return None
        elif c == "T":
            obj["tags"] = _tags(rest)
        elif c == "x" and rest:
            obj["lonE7"] = common.e7(rest)
        elif c == "y" and rest:
            obj["latE7"] = common.e7(rest)
        elif c == "N":
            # refs look like n123, or n123x1.5y2.5 when locations were added to ways
            obj["refs"] = [int(re.match(r"n(\d+)", r).group(1)) for r in rest.split(",") if r]
        elif c == "M":
            members = []
            for m in rest.split(","):
                if not m:
                    continue
                ref, _, role = m.partition("@")
                members.append({"ref": [NS, {"n": "node", "w": "way", "r": "relation"}[ref[0]], int(ref[1:])],
                                "role": _unescape(role)})
            obj["members"] = members
    return obj


def read_opl(paths) -> dict:
    """All objects of several OPL files, deduplicated by identity (regional extracts overlap at their
    borders): the highest version wins, and for equal versions the first file in the given order."""
    objs = {"node": {}, "way": {}, "relation": {}}
    for path in paths:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                o = parse_opl_line(line)
                if o is None:
                    continue
                table = objs[o["kind"]]
                old = table.get(o["id"])
                if old is None or o.get("version", 0) > old.get("version", 0):
                    table[o["id"]] = o
    return objs


def records(objs: dict) -> tuple[list[dict], dict]:
    """Raw objects to index records, plus counts of what could not be kept and why."""
    out, omitted = [], {"node_without_position": 0, "way_with_missing_nodes": 0, "way_without_nodes": 0}
    nodes = objs["node"]
    for nid in sorted(nodes):
        n = nodes[nid]
        if "lonE7" not in n:
            omitted["node_without_position"] += 1
            continue
        if n["tags"]:  # untagged vertices live inline in their ways only
            rec = {"kind": "node", "ns": NS, "id": nid, "lonE7": n["lonE7"], "latE7": n["latE7"],
                   "basis": "mapped", "tags": n["tags"]}
            _finish(rec, n)
            out.append(rec)
    for wid in sorted(objs["way"]):
        w = objs["way"][wid]
        refs = w.get("refs", [])
        if not refs:
            omitted["way_without_nodes"] += 1
            continue
        if any(r not in nodes or "lonE7" not in nodes[r] for r in refs):
            # A way cut by the extract boundary. Its geometry would be wrong if the gap were skipped.
            omitted["way_with_missing_nodes"] += 1
            continue
        inline = []
        for r in refs:
            n = nodes[r]
            inline.append([r, n["lonE7"], n["latE7"], n["tags"]] if n["tags"] else [r, n["lonE7"], n["latE7"]])
        rec = {"kind": "way", "ns": NS, "id": wid, "basis": "mapped", "tags": w["tags"], "nodes": inline}
        _finish(rec, w)
        out.append(rec)
    for rid in sorted(objs["relation"]):
        r = objs["relation"][rid]
        rec = {"kind": "relation", "ns": NS, "id": rid, "basis": "mapped", "tags": r["tags"],
               "members": r.get("members", [])}
        _finish(rec, r)
        out.append(rec)
    return out, omitted


def _finish(rec: dict, raw: dict) -> None:
    if "version" in raw:
        rec["version"] = raw["version"]
    t = model.record_type(rec["kind"], rec["tags"])
    if t:
        rec["type"] = t


def records_from_files(paths, scratch: Path) -> tuple[list[dict], dict]:
    """Filtered OSM files (any format osmium reads) to records."""
    opls = []
    for i, p in enumerate(paths):
        p = Path(p)
        if p.name.endswith(".opl"):
            opls.append(p)
        else:
            opl = scratch / f"{i:03d}-{p.name}.opl"
            to_opl(p, opl)
            opls.append(opl)
    return records(read_opl(opls))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("filter")
    f.add_argument("src", type=Path)
    f.add_argument("dst", type=Path)
    r = sub.add_parser("records")
    r.add_argument("src", type=Path, nargs="+")
    r.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    if args.cmd == "filter":
        tags_filter(args.src, args.dst)
        return 0
    recs, omitted = records_from_files(args.src, args.out.parent / "opl")
    with open(args.out, "w", encoding="utf-8") as out:
        for rec in recs:
            out.write(common.canonical(rec) + "\n")
    print(f"{len(recs)} records; omitted: {omitted}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
