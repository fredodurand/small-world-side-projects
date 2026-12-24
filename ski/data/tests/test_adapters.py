import shutil

import pytest

import bdtopo
import cairn
import common
import extract
import handmade
import model
import openskidata

needs_osmium = pytest.mark.skipif(shutil.which("osmium") is None, reason="osmium-tool is not installed")


# --- OpenStreetMap -------------------------------------------------------------------------------------------

def test_opl_line_parsing_and_escapes():
    node = extract.parse_opl_line("n5 v3 dV c1 t i1 u Taerialway=station,name=Sommet%2c%%20%d'en%20%haut x6.0000000 y45.0090000")
    assert node == {"kind": "node", "id": 5, "version": 3, "tags": {"aerialway": "station", "name": "Sommet, d'en haut"},
                    "lonE7": 60000000, "latE7": 450090000}
    way = extract.parse_opl_line("w100 v2 dV T Nn1,n2x6.0y45.0,n3")
    assert way["refs"] == [1, 2, 3] and way["tags"] == {}
    rel = extract.parse_opl_line("r200 v1 Ttype=multipolygon Mw120@outer,n5@,r7@sub%20%area")
    assert rel["members"] == [{"ref": ["osm", "way", 120], "role": "outer"}, {"ref": ["osm", "node", 5], "role": ""},
                              {"ref": ["osm", "relation", 7], "role": "sub area"}]
    assert extract.parse_opl_line("n9 v2 dD") is None


@needs_osmium
def test_tags_filter_then_typed_records(tmp_path):
    src = tmp_path / "osm" / "essais.osm.opl"
    handmade.write_opl(src)
    pbf = tmp_path / "essais.osm.pbf"
    extract.to_opl  # the same osmium does both directions
    import subprocess
    subprocess.run(["osmium", "cat", str(src), "-o", str(pbf), "--overwrite"], check=True)
    filtered = tmp_path / "filtered" / "essais.ski.osm.pbf"
    extract.tags_filter(pbf, filtered)
    records, omitted = extract.records_from_files([filtered], tmp_path / "scratch")
    assert omitted == {"node_without_position": 0, "way_with_missing_nodes": 0, "way_without_nodes": 0}
    by = {(r["kind"], r["id"]): r for r in records}
    # the street, the funicular and the disused lift are outside the filter of ski/DATA-SOURCES.md
    assert ("way", 130) not in by and ("way", 104) not in by and ("way", 105) not in by
    types = {k: r.get("type") for k, r in by.items()}
    assert types[("way", 100)] == "lift" and types[("way", 102)] == "lift" and types[("way", 103)] is None
    assert types[("node", 2)] == "tower" and types[("node", 1)] == "station" and types[("node", 20)] == "snow_gun"
    assert types[("way", 110)] == "piste" and types[("way", 111)] == "piste"
    assert types[("relation", 200)] == "resort_area" and types[("relation", 201)] == "resort_area"
    assert types[("way", 120)] is None  # the ring comes along as a member and keeps no type
    chair = by[("way", 100)]
    assert chair["ns"] == "osm" and chair["version"] == 2 and chair["basis"] == "mapped"
    assert chair["tags"]["ref:FR:CAIRN"] == "040001" and chair["tags"]["name"] == "Télésiège des Essais"
    # pylons ride inline in the lift way, with their own identity and tags
    assert [n[0] for n in chair["nodes"]] == [1, 2, 3, 4, 5]
    assert [n[3].get("aerialway") for n in chair["nodes"]] == ["station", "pylon", "pylon", "pylon", "station"]
    assert chair["nodes"][0][1:3] == [60000000, 450000000]
    assert by[("node", 5)]["tags"]["name"] == "Sommet, d'en haut"
    assert by[("relation", 200)]["members"] == [{"ref": ["osm", "way", 120], "role": "outer"}]


def test_overlapping_extracts_keep_one_copy(tmp_path):
    a, b = tmp_path / "a.opl", tmp_path / "b.opl"
    a.write_text("n1 v1 Taerialway=pylon x1.0 y2.0\nw7 v1 Taerialway=platter Nn1,n2\n", encoding="utf-8")
    b.write_text("n1 v2 Taerialway=pylon,ref=3 x1.0 y2.0\nn2 v1 T x1.1 y2.0\n", encoding="utf-8")
    recs, omitted = extract.records(extract.read_opl([a, b]))
    assert [(r["kind"], r["id"], r.get("version")) for r in recs] == [("node", 1, 2), ("way", 7, 1)]
    assert omitted["way_with_missing_nodes"] == 0
    # a way cut by the extract boundary is counted, not half-kept
    recs, omitted = extract.records(extract.read_opl([a]))
    assert omitted["way_with_missing_nodes"] == 1 and [r["kind"] for r in recs] == ["node"]


def test_the_filter_is_the_documented_one():
    assert " ".join(extract.TAGS_FILTER) == ("nwr/aerialway nwr/piste:type nwr/landuse=winter_sports "
                                              "r/site=piste n/man_made=snow_cannon")


# --- classes -------------------------------------------------------------------------------------------------

def test_lift_class_from_tags_never_assumes_the_grip():
    c = model.lift_class_from_tags
    assert c({"aerialway": "chair_lift"})["value"] is None and c({"aerialway": "chair_lift"})["group"] == "chair"
    assert c({"aerialway": "chair_lift", "aerialway:detachable": "yes"})["value"] == "chair_detachable"
    assert c({"aerialway": "chair_lift", "aerialway:detachable": "no"})["value"] == "chair_fixed"
    assert c({"aerialway": "platter"})["value"] is None and c({"aerialway": "drag_lift"})["group"] == "surface"
    assert c({"aerialway": "magic_carpet"})["value"] == "carpet" and c({"railway": "funicular"})["value"] == "funicular"
    assert c({"aerialway": "zip_line"}) == {"value": None, "group": "other", "basis": "mapped",
                                            "rule": "aerialway=zip_line"}
    for tags in ({"aerialway": v} for v in model.LIFT_AERIALWAY):
        got = c(tags)
        assert got["value"] is None or got["value"] in model.LIFT_CLASSES


# --- registry ------------------------------------------------------------------------------------------------

def test_registry_rows_become_cairn_records():
    rows = cairn.records_from_rows(handmade.REGISTRY_ROWS)
    assert [r["id"] for r in rows] == ["040001", "040002", "040003", "040004", "040005", "040006"]
    first = rows[0]
    assert first["ns"] == "cairn" and first["basis"] == "mapped" and first["kind"] == "row"
    assert first["fields"]["number"] == "40001" and first["fields"]["category"] == "TSF"
    assert first["fields"]["speed_up_m_s"] == "2.3" and first["fields"]["year"] == "1987"
    assert first["fields"]["length_m"] == "1040" and "night" not in first["fields"]
    assert all(isinstance(v, str) for r in rows for v in r["fields"].values())
    assert first["lift_class"] == {"value": "chair_fixed", "group": "chair", "basis": "mapped",
                                   "rule": "cairn.category=TSF", "note": "fixed-grip chairlift"}
    assert rows[3]["fields"]["speed_up_m_s"] == "5"  # an integer cell stays an integer


def test_registry_operator_is_not_written():
    # the operator of a small lift can be a private person; the field is read and left out
    assert "operator" in cairn.NOT_KEPT
    for rec in cairn.records_from_rows(handmade.REGISTRY_ROWS):
        assert "operator" not in rec["fields"]
        assert "EXPLOITANT D'ESSAI" not in rec["fields"].values()


def test_registry_number_normalisation():
    assert cairn.normalise_number(40025) == "040025"
    assert cairn.normalise_number("2b0005") == "2B0005"
    assert cairn.normalise_number(" 737772 ") == "737772"
    assert cairn.normalise_number(40025.0) == "040025"


def test_every_category_maps_to_a_design_class_or_says_why_not():
    for code, (value, basis, note) in cairn.CATEGORY.items():
        assert value is None or value in model.LIFT_CLASSES, code
        assert basis in common.BASES and note
    assert cairn.lift_class("ZZZ")["value"] is None and "not in the table" in cairn.lift_class("ZZZ")["note"]


def test_a_changed_spreadsheet_layout_fails_loudly():
    rows = [handmade.REGISTRY_HEADER[:-1] + ("Nouvelle colonne",)] + handmade.REGISTRY_ROWS[1:]
    with pytest.raises(cairn.RegistryFormatError):
        cairn.records_from_rows(rows)
    with pytest.raises(cairn.RegistryFormatError):
        cairn.records_from_rows(handmade.REGISTRY_ROWS + [handmade.REGISTRY_ROWS[1]])


def test_spreadsheet_round_trip(tmp_path):
    path = tmp_path / "registre.xlsx"
    handmade.write_registry(path)
    assert cairn.read_spreadsheet(path) == cairn.records_from_rows(handmade.REGISTRY_ROWS)


# --- BD TOPO -------------------------------------------------------------------------------------------------

def test_bdtopo_lines_become_ways_with_owned_vertices(tmp_path):
    recs = bdtopo.read_pages(handmade.write_bdtopo(tmp_path))
    assert [r["id"] for r in recs] == [f"TRANCABL000000000000000{i}" for i in (1, 2, 3)]
    line = recs[0]
    assert line["ns"] == "bdtopo" and line["type"] == "lift" and line["tags"]["aerialway"] == "drag_lift"
    assert line["tags"]["bdtopo:identifiants_sources"] == "STRMTG:040003"
    assert line["tags"]["bdtopo:precision_planimetrique"] == "2.5"
    assert line["nodes"][0] == ["TRANCABL0000000000000001#0", 60100100, 450000100, {"bdtopo:z": "1000.0"}]
    assert line["nodes"][2][3] == {"bdtopo:z": "1100.5"} and line["nodes"][1][3] == {"bdtopo:z": "1050"}
    assert "type" not in recs[2]  # a zip line is kept but is not a lift
    assert bdtopo.source_identifiers("STRMTG:740037/STRMTG:740038") == [("STRMTG", "740037"), ("STRMTG", "740038")]
    assert bdtopo.source_identifiers("STRMTG:737975 / SIA:73017") == [("STRMTG", "737975"), ("SIA", "73017")]
    assert bdtopo.source_identifiers(None) == []


# --- OpenSkiData -----------------------------------------------------------------------------------------------

def _features(tmp_path, name):
    handmade.write_openskidata(tmp_path)
    return list(openskidata.iter_features(tmp_path / name))


def test_openskidata_lift_becomes_a_way_in_map_vocabulary(tmp_path):
    feats = _features(tmp_path, "lifts.geojson")
    assert len(feats) == 9
    recs = openskidata.lift_records(feats[0])
    way = recs[0]
    assert way["ns"] == "openskidata" and way["type"] == "lift" and way["id"] == handmade._fid(100)
    assert way["tags"] == {"aerialway": "chair_lift", "aerialway:capacity": "2400", "aerialway:detachable": "no",
                           "aerialway:duration": "05:00", "aerialway:occupancy": "4", "name": "Télésiège des Essais",
                           "openskidata:iso3166_2": "FR-38", "openskidata:status": "operating",
                           "ref:FR:CAIRN": "040001"}
    # coordinates were read as text: exact integers, and no elevation is carried
    assert way["nodes"][1] == [handmade._fid(100) + "#1", 60000000, 450020000]
    stations = [r for r in recs if r["kind"] == "node"]
    assert [s["tags"]["openskidata:position"] for s in stations] == ["bottom", "top"]
    assert stations[0]["tags"]["aerialway:access"] == "entry" and stations[0]["type"] == "station"
    xws = [r for r in recs if r["kind"] == "crosswalk"]
    assert {"kind": "crosswalk", "a": ["openskidata", "way", way["id"]], "b": ["osm", "way", 100],
            "basis": "mapped", "rule": "openskidata.sources"} in xws
    assert ["osm", "node", 5] in [x["b"] for x in xws]
    funicular = openskidata.lift_records(feats[3])[0]
    assert funicular["tags"]["railway"] == "funicular" and "aerialway" not in funicular["tags"]


def test_openskidata_runs_and_areas(tmp_path):
    runs = _features(tmp_path, "runs.geojson")
    line = openskidata.run_records(runs[0])[0]
    assert line["type"] == "piste" and line["tags"]["piste:type"] == "downhill"
    assert line["tags"]["piste:difficulty"] == "easy" and line["tags"]["snowmaking"] == "yes"
    area_run = openskidata.run_records(runs[1])[0]
    assert area_run["tags"]["area"] == "yes" and area_run["nodes"][0] == area_run["nodes"][-1]
    areas = _features(tmp_path, "ski_areas.geojson")
    with_outline = openskidata.ski_area_record(areas[0])
    assert with_outline[0]["type"] == "resort_area" and with_outline[0]["tags"]["openskidata:geometry"] == "area"
    assert with_outline[0]["members"] == [{"ref": ["openskidata", "way", handmade.AREA + "#ring/0"], "role": "outer"}]
    third_party = openskidata.ski_area_record(areas[1])
    # a point-only area from the third-party list: a name, no geometry, and none of that list's identifiers
    assert len(third_party) == 1 and third_party[0]["tags"]["openskidata:geometry"] == "none"
    assert third_party[0]["tags"]["openskidata:source"] == "third-party-list"
    assert "999" not in common.canonical(third_party) and "skimap" not in common.canonical(third_party)


def test_openskidata_format_change_is_noticed(tmp_path):
    feat = _features(tmp_path, "lifts.geojson")[0]
    del feat["properties"]["liftType"]
    with pytest.raises(openskidata.FormatError):
        openskidata.lift_records(feat)
    bad = tmp_path / "bad.geojson"
    bad.write_text('{"type": "FeatureCollection", "features":[\nnot json\n]}\n', encoding="utf-8")
    with pytest.raises(openskidata.FormatError):
        list(openskidata.iter_features(bad))
