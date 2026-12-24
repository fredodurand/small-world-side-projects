"""The committed pilot pages and the committed report: valid, small, attributed, and in step with each other."""
import json

import jsonschema
import pytest

import common
import index as ski_index
import pilots
import report

FIXTURES = common.LANE_DIR / "fixtures"
PAGE_SCHEMA = json.loads((common.LANE_DIR / "schemas" / "swside.ski-input-1.schema.json").read_text(encoding="utf-8"))
REPORT_SCHEMA = json.loads((common.LANE_DIR / "schemas" / "swside.ski-report-1.schema.json").read_text(encoding="utf-8"))
SIX = [p for p in pilots.load_manifest() if p.get("fixture") is not False]
REPORT = json.loads((common.LANE_DIR / "report" / "completeness.json").read_text(encoding="utf-8"))


def test_there_are_six_pilots_three_per_country():
    assert len(SIX) == 6
    assert sorted(p["country"] for p in SIX) == ["fr"] * 3 + ["us"] * 3
    committed = sorted(p.name for p in FIXTURES.glob("*.json") if p.name != "pilots.json")
    assert committed == sorted(f"{p['slug']}.json" for p in SIX)
    assert "ODbL" in (FIXTURES / "LICENCE.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("pilot", SIX, ids=lambda p: p["slug"])
def test_pilot_page(pilot):
    path = FIXTURES / f"{pilot['slug']}.json"
    raw = path.read_bytes()
    assert len(raw) < pilots.FIXTURE_BUDGET_BYTES == 200_000
    page = json.loads(raw)
    jsonschema.validate(page, PAGE_SCHEMA)
    assert ski_index.check_page(page) == []
    assert raw.decode("utf-8") == common.canonical(page) + "\n"  # canonical bytes, no float anywhere
    assert page["source"]["country"] == pilot["country"]
    attribution = " ".join(page["source"]["attribution"])
    assert "© OpenStreetMap contributors" in attribution
    if pilot["country"] == "fr":
        assert "Source: STRMTG, base CAIRN" in attribution
        assert page["registry"] and all(r["ns"] == "cairn" for r in page["registry"])
    else:
        assert page["registry"] == []
    assert all("operator" not in r["fields"] for r in page["registry"])  # can name a private person
    assert page["source"]["cut"]["ski_area"] == pilot["ski_area"]
    # what the page lacks is declared, never silent
    assert page["complete"]["towers"] is False and page["complete"]["terrain"] is False
    if "pistes" not in page["source"]["cut"]["layers"]:
        assert page["complete"]["pistes"] is False and "pistes" in page["source"]["cut"]["left_out"]
    # the documented lift count: the ski area's operating lifts are all in the page
    area_keys = page["source"]["cut"]["ski_area_keys"]
    lifts = [w for w in page["ways"] if w.get("type") == "lift" and w["ns"] == page["source"]["backbone"]]
    if page["source"]["cut"]["members_only"]:
        operating = [w for w in lifts if w["tags"].get("openskidata:status") == "operating"]
    else:
        members = {tuple(m["ref"]) for r in page["relations"] for m in r["members"]
                   if m["role"] == "lift" and f"{r['ns']}:relation/{r['id']}" in area_keys}
        operating = [w for w in lifts if (w["ns"], "way", w["id"]) in members
                     and w["tags"].get("openskidata:status") == "operating"]
    assert len(operating) == pilot["documented"]["mapped_lifts_operating"]


def test_committed_report_is_valid_and_matches_its_markdown():
    jsonschema.validate(REPORT, REPORT_SCHEMA)
    assert set(REPORT["countries"]) == {"fr", "us"}
    md = (common.LANE_DIR / "report" / "completeness.md").read_text(encoding="utf-8")
    assert report.markdown(REPORT) == md
    text = (common.LANE_DIR / "report" / "completeness.json").read_text(encoding="utf-8")
    assert text == common.canonical(REPORT, indent=1) + "\n"


def test_report_describes_the_committed_fixtures():
    by_slug = {p["slug"]: p for p in REPORT["pilots"]}
    for pilot in SIX:
        text = (FIXTURES / f"{pilot['slug']}.json").read_text(encoding="utf-8")
        assert by_slug[pilot["slug"]]["fixture"]["sha256"] == common.sha256_text(text)


def test_pilot_lift_counts_reproduce_the_documented_ones():
    for p in REPORT["pilots"]:
        assert p["checks"]["mapped_lifts_operating"]["equal"], p["slug"]
        for name in ("registry_lifts", "by_type", "downhill_runs_with_difficulty"):
            if name in p["checks"]:
                assert p["checks"][name]["equal"], (p["slug"], name)
        # towers are documented for the US pilots; this index has none, and the difference has its note
        if "towers" in p["checks"] and not p["checks"]["towers"]["equal"]:
            assert any("towers" in n for n in p["notes"]), p["slug"]


def test_registry_join_rate_at_least_the_hand_measured_one():
    reg = REPORT["countries"]["fr"]["registry"]
    assert reg["at_least_hand_measured"] is True
    assert float(reg["join_rate_by_number"]) >= 0.76 - 0.0005
    holdout = reg["holdout"]
    assert holdout["right"] / holdout["joined"] > 0.9
