import json
import random
import shutil
import subprocess

import jsonschema
import pytest

import common
import crosswalk
import handmade
import index as ski_index
import report

needs_osmium = pytest.mark.skipif(shutil.which("osmium") is None, reason="osmium-tool is not installed")
SCHEMAS = common.LANE_DIR / "schemas"
PAGE_SCHEMA = json.loads((SCHEMAS / "swside.ski-input-1.schema.json").read_text(encoding="utf-8"))
INDEX_SCHEMA = json.loads((SCHEMAS / "swside.ski-index-1.schema.json").read_text(encoding="utf-8"))
REPORT_SCHEMA = json.loads((SCHEMAS / "swside.ski-report-1.schema.json").read_text(encoding="utf-8"))
INPUTS = [{"key": "handmade/all", "date": "2026-12-24", "sha256": "0" * 64}]
# around the whole made-up resort, and a small one that only the chairlift and a piste cross
WIDE = [59800000, 449800000, 60400000, 450400000]
SMALL = [59995000, 450030000, 60005000, 450040000]


def gather(tmp_path, backbone):
    args = dict(handmade.write_all(tmp_path)["base"])
    if backbone == "osm":
        src = tmp_path / "osm" / "essais.osm.opl"
        pbf, filtered = tmp_path / "essais.osm.pbf", tmp_path / "essais.ski.osm.pbf"
        subprocess.run(["osmium", "cat", str(src), "-o", str(pbf), "--overwrite"], check=True)
        ski_index.extract.tags_filter(pbf, filtered)
        args["osm_files"] = [filtered]
        args["scratch"] = tmp_path / "scratch"
    return ski_index.gather("fr", **args)


def build(tmp_path, backbone="openskidata", sub="index"):
    records, info = gather(tmp_path, backbone)
    out = tmp_path / "work" / sub / "fr"
    ski_index.write_index(out, "fr", records, info, INPUTS)
    return ski_index.Index(out)


def joins(records):
    return {(tuple(x["a"]), x["b"][2]): x for x in records if x["kind"] == "crosswalk" and x["b"][0] == "cairn"}


BACKBONES = ["openskidata", pytest.param("osm", marks=needs_osmium)]


@pytest.mark.parametrize("backbone", BACKBONES)
def test_crosswalk_passes(tmp_path, backbone):
    records, info = gather(tmp_path, backbone)
    j = joins(records)

    def lift(way):
        return ("osm", "way", way) if backbone == "osm" else ("openskidata", "way", handmade._fid(way))

    # pass 1: the registry number on the map; the spreadsheet's 40001 is the map's 040001
    assert j[(lift(100), "040001")]["basis"] == "mapped" and j[(lift(100), "040001")]["rule"] == "ref:FR:CAIRN"
    # BD TOPO line to its row by the source identifier
    bd = j[(("bdtopo", "way", "TRANCABL0000000000000001"), "040003")]
    assert bd["basis"] == "mapped" and bd["rule"] == "bdtopo.identifiants_sources=STRMTG"
    # pass 2: the map lift that ends where the row's BD TOPO line ends, with the right class and length
    geo = j[(lift(106), "040003")]
    assert geo["basis"] == "inferred" and geo["rule"] == "bdtopo-geometry+class+length"
    assert geo["evidence"]["bdtopo"] == "TRANCABL0000000000000001"
    assert float(geo["evidence"]["endpoint_distance_m"]) < 5 and abs(float(geo["evidence"]["length_ratio"]) - 1) < 0.02
    # pass 3: resort, class, length and name
    named = j[(lift(101), "040002")]
    assert named["basis"] == "inferred" and named["rule"] == "resort+class+length+name"
    # never by position alone: way 109 lies exactly on the BD TOPO line of row 040004 and has its length,
    # but it is a platter and the row is a chairlift
    assert not [k for k in j if k[1] == "040004" and k[0][0] != "bdtopo"]
    # two rows, two equally good lifts: nobody is joined
    assert not [k for k in j if k[1] in ("040005", "040006")]
    stats = info["crosswalk"]
    assert stats["rows"] == 6 and stats["rows_joined_by_number"] == 1
    assert stats["rows_joined_by_bdtopo_geometry"] == 1 and stats["rows_joined_by_resort_and_name"] == 1
    assert stats["rows_ambiguous_by_resort"] == 2 and stats["rows_joined_to_a_map_lift"] == 3
    assert stats["by_category"]["RDP"] == {"rows": 3, "mapped": 0, "inferred": 1, "bdtopo": 0,
                                           "class": "platter_detachable"}
    assert all(x["basis"] in ("mapped", "inferred") and x["rule"] for x in j.values())


def test_length_and_endpoint_tolerances_are_parameters(tmp_path):
    records, _ = gather(tmp_path, "openskidata")
    lifts = [r for r in records if r["kind"] == "way" and r.get("type") == "lift" and r["ns"] == "openskidata"]
    rows = [r for r in records if r["kind"] == "row"]
    bd = [r for r in records if r["kind"] == "way" and r["ns"] == "bdtopo"]
    tight, _ = crosswalk.build(lifts, rows, bd, {}, length_tolerance=0.001)
    assert not [x for x in tight if x["basis"] == "inferred"]
    near, _ = crosswalk.build(lifts, rows, bd, {}, endpoint_tolerance_m=0.5)
    assert not [x for x in near if x["rule"].startswith("bdtopo-geometry")]


def test_name_normalisation():
    n = crosswalk.normalise_name
    assert n("Téléski du Banc") == n("BANC") == frozenset({"banc"})
    assert n("TSD Combe de Balme") == n("combe-balme")
    assert n("JUMEAU 1") != n("JUMEAU 2") and n(None) == frozenset()
    assert crosswalk.split_refs("040001; 73772") == ["040001", "073772"]


def test_holdout_scores_the_inferred_rules(tmp_path):
    records, _ = gather(tmp_path, "openskidata")
    lifts = [r for r in records if r["kind"] == "way" and r.get("type") == "lift" and r["ns"] == "openskidata"]
    rows = [r for r in records if r["kind"] == "row"]
    score = crosswalk.holdout(lifts, rows, [], {}, folds=1)
    assert score["rows_hidden"] == 1 and score["wrong"] == 0


@pytest.mark.parametrize("backbone", BACKBONES)
def test_index_and_pages_are_valid_and_reproducible(tmp_path, backbone):
    idx = build(tmp_path, backbone)
    jsonschema.validate(idx.meta, INDEX_SCHEMA)
    first = {name: (idx.dir / name).read_bytes() for name in ("records.jsonl", "index.json")}
    # a second build, with the records in another order, gives the same bytes
    records, info = gather(tmp_path, backbone)
    random.Random(7).shuffle(records)
    other = tmp_path / "work" / "again" / "fr"
    ski_index.write_index(other, "fr", records, info, INPUTS)
    assert {name: (other / name).read_bytes() for name in first} == first

    for window in (WIDE, SMALL):
        page = ski_index.cut_page(idx, window)
        jsonschema.validate(page, PAGE_SCHEMA)
        assert ski_index.check_page(page) == []
        text = common.canonical(page)
        assert text == common.canonical(ski_index.cut_page(ski_index.Index(other), window))
        assert json.loads(text) == page
        assert page["source"]["attribution"] == sorted(page["source"]["attribution"])
        assert "© OpenStreetMap contributors" in " ".join(page["source"]["attribution"])
        assert "Source: STRMTG, base CAIRN" in page["source"]["attribution"]
        assert "Source: IGN" in page["source"]["attribution"]


def test_page_from_openskidata_backbone(tmp_path):
    idx = build(tmp_path, "openskidata")
    page = ski_index.cut_page(idx, WIDE)
    assert page["schema"] == "swside.ski-input/1" and page["source"]["backbone"] == "openskidata"
    assert page["window"] == {"westE7": WIDE[0], "southE7": WIDE[1], "eastE7": WIDE[2], "northE7": WIDE[3]}
    # the source has no pylons and no snow guns: the page says so instead of showing empty layers as complete
    assert page["complete"] == {"lifts": True, "stations": True, "pistes": True, "areas": True,
                                "towers": False, "snow_guns": False, "terrain": False}
    counts = ski_index.page_counts(page)
    assert counts["lift"] == 9 + 2 and counts["piste"] == 2 and counts["station"] == 2 and "tower" not in counts
    assert {r["id"] for r in page["registry"]} == {"040001", "040002", "040003", "040004"}
    chair = next(w for w in page["ways"] if w["tags"].get("ref:FR:CAIRN") == "040001")
    assert [page["nodes"][i]["latE7"] for i in chair["refs"]] == [450000000, 450020000, 450045000, 450070000, 450090000]
    assert all(isinstance(n["lonE7"], int) and isinstance(n["latE7"], int) for n in page["nodes"])
    area = next(r for r in page["relations"] if r["tags"].get("name") == "Station des Essais")
    assert sum(1 for m in area["members"] if m["role"] == "lift") == 9
    # the link to the OpenStreetMap identity is an explicit crosswalk
    assert {"a": ["openskidata", "way", chair["id"]], "b": ["osm", "way", 100], "basis": "mapped",
            "rule": "openskidata.sources"} in page["crosswalks"]


def test_a_way_that_crosses_the_window_brings_all_its_nodes(tmp_path):
    idx = build(tmp_path, "openskidata")
    page = ski_index.cut_page(idx, SMALL)
    lifts = [w for w in page["ways"] if w.get("type") == "lift" and w["ns"] == "openskidata"]
    assert len(lifts) == 1 and len(lifts[0]["refs"]) == 5
    # every node is outside the window: the way is there because a segment crosses it
    assert all(not (SMALL[1] <= page["nodes"][i]["latE7"] <= SMALL[3]) for i in lifts[0]["refs"])
    # its two stations ride along although they are outside the window
    assert ski_index.page_counts(page)["station"] == 2
    # the resort outline surrounds the window without an edge in it, and is still found
    assert any(r["tags"].get("name") == "Station des Essais" for r in page["relations"])
    assert [r["id"] for r in page["registry"]] == ["040001"]


def test_layers_and_trimming_are_declared(tmp_path):
    idx = build(tmp_path, "openskidata")
    lifts_only = ski_index.cut_page(idx, WIDE, ("lifts",))
    assert not [w for w in lifts_only["ways"] if w.get("type") == "piste"] and not lifts_only["relations"]
    assert lifts_only["complete"]["lifts"] is True and lifts_only["complete"]["pistes"] is False
    window, keys = idx.area_window("station des essais")
    trimmed = ski_index.cut_page(idx, window, ("lifts",), keys)
    assert {w["ns"] for w in trimmed["ways"]} == {"openskidata"} and len(trimmed["ways"]) == 9
    assert trimmed["complete"]["lifts"] is False  # not everything in the window is there
    assert ski_index.check_page(trimmed) == []
    with pytest.raises(LookupError):
        idx.area_window("Nowhere")
    with pytest.raises(ValueError):
        ski_index.cut_page(idx, [1, 1, 1, 2])


@needs_osmium
def test_page_from_osm_backbone_has_towers_and_snow_guns(tmp_path):
    idx = build(tmp_path, "osm")
    page = ski_index.cut_page(idx, WIDE)
    assert page["source"]["backbone"] == "osm"
    assert page["complete"]["towers"] is True and page["complete"]["snow_guns"] is True
    counts = ski_index.page_counts(page)
    assert counts["tower"] == 4 and counts["snow_gun"] == 1 and counts["station"] == 2
    chair = next(w for w in page["ways"] if w["ns"] == "osm" and w["id"] == 100)
    assert chair["version"] == 2 and chair["type"] == "lift"
    pylons = [page["nodes"][i] for i in chair["refs"] if page["nodes"][i].get("type") == "tower"]
    assert [p["id"] for p in pylons] == [2, 3, 4] and all(p["ns"] == "osm" and p["version"] == 1 for p in pylons)
    # OpenSkiData contributes the grouping only: its ski area lists OpenStreetMap identities
    area = next(r for r in page["relations"] if r["ns"] == "openskidata" and r["tags"].get("name") == "Station des Essais")
    assert {"ref": ["osm", "way", 100], "role": "lift"} in area["members"]
    assert not [w for w in page["ways"] if w["ns"] == "openskidata" and w.get("type") == "lift"]
    # the OpenStreetMap resort area and its ring are there too
    assert any(r["ns"] == "osm" and r["id"] == 200 for r in page["relations"])
    assert any(w["ns"] == "osm" and w["id"] == 120 for w in page["ways"])


def test_page_checks_catch_a_broken_page(tmp_path):
    idx = build(tmp_path, "openskidata")
    page = ski_index.cut_page(idx, WIDE)
    broken = json.loads(common.canonical(page))
    broken["ways"][0]["refs"][0] = 10 ** 6
    broken["nodes"].reverse()
    broken["complete"]["towers"] = True
    problems = " | ".join(ski_index.check_page(broken))
    assert "ref outside nodes" in problems and "not sorted" in problems and "towers" in problems
    broken = json.loads(common.canonical(page))
    broken["nodes"][0]["lonE7"] = 6.5
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(broken, PAGE_SCHEMA)


@pytest.mark.parametrize("backbone", BACKBONES)
def test_report_on_the_made_up_resort(tmp_path, backbone):
    build(tmp_path, backbone)
    rep = report.build(("fr",), manifest=[])
    jsonschema.validate(rep, REPORT_SCHEMA)
    common.canonical(rep)  # no floats
    fr = rep["countries"]["fr"]
    lifts = fr["lifts"]
    assert fr["registry"]["rows_joined_by_number"] == 1 and fr["registry"]["join_rate_by_number"] == "0.167"
    assert fr["registry"]["at_least_hand_measured"] is False
    assert fr["pistes"]["downhill"]["count"] == 2 and fr["pistes"]["downhill"]["share_area_geometry"] == "0.500"
    assert lifts["by_class"]["chair_fixed"]["lifts"] == 1
    assert lifts["by_class"]["platter_detachable"]["class"] == {"mapped": 0, "inferred": 1, "share": "1.000"}
    assert lifts["by_class"]["surface (class not mapped)"]["lifts"] == 3
    if backbone == "osm":
        assert lifts["operating"] == 7  # ways 100, 101, 102, 106, 107, 108, 109
        towers = lifts["by_class"]["chair_fixed"]["towers"]
        assert towers["lifts_with_pylons"] == 1 and towers["pylons"] == 3 and towers["lifts_all_towers_mapped"] == 1
        assert lifts["by_class"]["carpet"]["towers"]["lifts_with_pylons"] == 0
        x = fr["openskidata_crosscheck"]
        assert x["status"] == "run" and x["in_both"] == 7 and x["only_in_extraction"] == 0
        assert sorted(x["only_in_openskidata"].values()) == [1, 1]
        assert any("funicular" in k for k in x["only_in_openskidata"]) and fr["snow_guns"] == 1
    else:
        # the same seven and the funicular, which OpenSkiData carries and the tags-filter does not
        assert lifts["operating"] == 8 and lifts["by_class"]["chair_fixed"]["towers"] is None
        assert lifts["towers_note"] and fr["openskidata_crosscheck"]["status"] == "not run" and fr["snow_guns"] is None
    text = report.markdown(rep)
    assert "## France" in text and "Registry join (CAIRN)" in text
