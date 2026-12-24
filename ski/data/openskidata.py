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
