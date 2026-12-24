"""The six pilot places of ski/PLAN.md: their fixture pages and their counts.

A pilot is a ski-area name and nothing else: no window, no setting per place. The page is cut by the same
code as any other page; the only extra step is trimming to the repository's size limit for fixtures.

Usage:
    python3 ski/data/pilots.py write        cut the six pages into ski/data/fixtures/
    python3 ski/data/pilots.py table        print the counts compared with ski/DATA-SOURCES.md section 5
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import common
import index as ski_index

FIXTURES = common.LANE_DIR / "fixtures"
MANIFEST = FIXTURES / "pilots.json"

# CLAUDE.md rule 6: a fixture stays below 200 kB. This is the measured budget the trimming works to.
FIXTURE_BUDGET_BYTES = 200_000

# Tried in this order; the first cut that fits the budget is kept and the page records which one it was.
CUTS = (
    {"layers": ("lifts", "pistes", "snow_guns", "areas", "other"), "members_only": False},
    {"layers": ("lifts", "snow_guns", "areas"), "members_only": False},
    {"layers": ("lifts",), "members_only": False},
    {"layers": ("lifts",), "members_only": True},
)


def load_manifest() -> list[dict]:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))["pilots"]


def cut_pilot(index: ski_index.Index, ski_area: str, budget: int = FIXTURE_BUDGET_BYTES) -> tuple[dict, str]:
    """The fullest page of a ski area that fits the budget, and its canonical text."""
    window, keys = index.area_window(ski_area)
    for cut in CUTS:
        page = ski_index.cut_page(index, window, cut["layers"], keys if cut["members_only"] else None)
        page["source"]["cut"] = {
            "ski_area": ski_area, "ski_area_keys": keys, "layers": list(cut["layers"]),
            "members_only": cut["members_only"],
            "left_out": [x for x in ski_index.LAYERS if x not in cut["layers"]]
                        + (["lifts of other ski areas in the window", "BD TOPO lines"] if cut["members_only"] else []),
            "reason": f"fullest cut within the fixture budget of {budget} bytes",
        }
        text = common.canonical(page) + "\n"
        if len(text.encode("utf-8")) <= budget:
            return page, text
    raise ValueError(f"{ski_area}: even the lifts of the ski area alone exceed {budget} bytes")


def area_counts(index: ski_index.Index, ski_area: str) -> dict:
    """Counts of the lifts and runs a ski area groups, for the check against ski/DATA-SOURCES.md."""
    _window, keys = index.area_window(ski_area)
    lifts, runs = {}, {}
    for key in keys:
        for m in index.record(index.meta["lookup"][key])["members"]:
            rec = index.find(m["ref"])
            if rec is not None and m["role"] in ("lift", "run"):
                (lifts if m["role"] == "lift" else runs)[ski_index.key_text(*m["ref"])] = rec
    operating = {k: r for k, r in lifts.items() if r["tags"].get("openskidata:status", "operating") == "operating"}
    by_type: dict[str, int] = {}
    with_towers = towers = 0
    resorts: dict[str, int] = {}
    joined = {"mapped": 0, "inferred": 0}
    for k, r in sorted(operating.items()):
        t = r["tags"].get("aerialway") or r["tags"].get("railway") or "other"
        by_type[t] = by_type.get(t, 0) + 1
        n = sum(1 for node in r["nodes"] if len(node) > 3 and node[3].get("aerialway") == "pylon")
        towers += n
        with_towers += 1 if n else 0
        bases = set()
        for i in index.meta["links"].get(k, ()):
            xw = index.record(i)
            if xw["b"][0] == "cairn":
                bases.add(xw["basis"])
                resort = index.find(xw["b"])["fields"].get("resort", "")
                resorts[resort] = resorts.get(resort, 0) + 1
        if bases:
            joined["mapped" if "mapped" in bases else "inferred"] += 1
    downhill = [r for r in runs.values() if "downhill" in r["tags"].get("piste:type", "").split(";")]
    return {
        "ski_area_keys": keys, "lifts": len(lifts), "lifts_operating": len(operating), "by_type": by_type,
        "lifts_with_towers": with_towers if index.meta["layers"]["towers"] else None,
        "towers": towers if index.meta["layers"]["towers"] else None,
        "lifts_joined_to_registry": joined, "registry_resorts_of_joined_lifts": resorts,
        "downhill_runs": len(downhill),
        "downhill_runs_with_difficulty": sum(1 for r in downhill if r["tags"].get("piste:difficulty")),
    }


def write_fixtures() -> list[dict]:
    out = []
    indexes: dict[str, ski_index.Index] = {}
    for pilot in load_manifest():
        if pilot.get("fixture") is False:
            continue
        cc = pilot["country"]
        if cc not in indexes:
            indexes[cc] = ski_index.Index(common.work_dir() / "index" / cc)
        page, text = cut_pilot(indexes[cc], pilot["ski_area"])
        path = FIXTURES / f"{pilot['slug']}.json"
        path.write_text(text, encoding="utf-8")
        out.append({"slug": pilot["slug"], "bytes": len(text.encode("utf-8")),
                    "sha256": common.sha256_text(text), "cut": page["source"]["cut"],
                    "counts": ski_index.page_counts(page)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("write", "table"))
    args = ap.parse_args(argv)
    if args.what == "write":
        for f in write_fixtures():
            print(f["slug"], f["bytes"], "bytes", "members only" if f["cut"]["members_only"] else "window",
                  "+".join(f["cut"]["layers"]), f["counts"])
        return 0
    for pilot in load_manifest():
        idx = ski_index.Index(common.work_dir() / "index" / pilot["country"])
        print(pilot["slug"], common.canonical(area_counts(idx, pilot["ski_area"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
