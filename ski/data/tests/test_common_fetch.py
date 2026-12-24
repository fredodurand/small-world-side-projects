import io
import json
from pathlib import Path

import jsonschema
import pytest

import common
import fetch
import handmade

SCHEMAS = common.LANE_DIR / "schemas"


def schema(name):
    return json.loads((SCHEMAS / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("text,want", [
    ("6.272858", 62728580), ("-73.29", -732900000), ("45", 450000000), ("0.00000004", 0),
    ("0.00000005", 1), ("-0.00000005", -1), ("3.00000005", 30000001), ("1e-7", 1), ("1.5E1", 150000000),
    (".5", 5000000), ("5.", 50000000), ("+12.3456789", 123456789),
])
def test_e7_reads_decimal_text_exactly(text, want):
    assert common.e7(text) == want


def test_e7_refuses_floats_and_rubbish():
    with pytest.raises(TypeError):
        common.e7(6.27)
    for bad in ("", "abc", "1,5", "--1"):
        with pytest.raises(ValueError):
            common.e7(bad)


def test_e7_round_trip_text():
    assert common.e7_to_text(common.e7("-73.2900001")) == "-73.2900001"
    assert common.e7_to_text(-5) == "-0.0000005"


def test_decimals_stay_text_when_json_is_read():
    doc = common.loads_keep_decimals('{"c":[6.2728580,45],"n":3}')
    assert doc == {"c": ["6.2728580", 45], "n": 3}


def test_canonical_json_sorts_keys_and_refuses_floats():
    assert common.canonical({"b": 1, "a": ["é", {"z": 1, "y": 2}]}) == '{"a":["é",{"y":2,"z":1}],"b":1}'
    with pytest.raises(TypeError):
        common.canonical({"a": 1.5})


class FakeResponse(io.BytesIO):
    status = 200
    headers = {}


def test_fetch_records_and_allows_one_download_a_day(tmp_path):
    calls = []

    def opener(url, headers=None, timeout=0):
        calls.append(url)
        return FakeResponse(b"payload")

    inv = fetch.load_inventory()
    dest = tmp_path / "raw" / "file.bin"
    entry = fetch.fetch("test/file", "https://example.org/file", dest, inv=inv, today="2026-12-24", opener=opener)
    assert dest.read_bytes() == b"payload"
    assert entry["bytes"] == 7 and entry["sha256"] == common.sha256_file(dest) and entry["status"] == "ok"
    # the same day again: answered from the inventory, no second request
    again = fetch.fetch("test/file", "https://example.org/file", dest, inv=inv, today="2026-12-24", opener=opener)
    assert again == entry and len(calls) == 1
    # the file is gone and the day is the same: refused, not downloaded again
    dest.unlink()
    with pytest.raises(fetch.FetchRefused):
        fetch.fetch("test/file", "https://example.org/file", dest, inv=inv, today="2026-12-24", opener=opener)
    assert len(calls) == 1
    # the next day it may be fetched again, and both lines stay in the inventory
    fetch.fetch("test/file", "https://example.org/file", dest, inv=inv, today="2026-12-25", opener=opener)
    assert len(calls) == 2
    saved = json.loads(fetch.SOURCES_JSON.read_text(encoding="utf-8"))
    assert [e["date"] for e in saved["files"]] == ["2026-12-24", "2026-12-25"]
    jsonschema.validate(saved, schema("swside.sources-1.schema.json"))


def test_fetch_records_a_failure_and_does_not_retry_that_day(tmp_path):
    def opener(url, headers=None, timeout=0):
        raise ConnectionResetError("reset by peer")

    inv = fetch.load_inventory()
    dest = tmp_path / "raw" / "x.pbf"
    with pytest.raises(fetch.FetchFailed):
        fetch.fetch("geofabrik/fr/corse", "https://example.org/x.pbf", dest, inv=inv, today="2026-12-24", opener=opener)
    assert not dest.exists()
    saved = json.loads(fetch.SOURCES_JSON.read_text(encoding="utf-8"))
    assert saved["files"][0]["status"] == "failed" and "reset" in saved["files"][0]["error"]
    jsonschema.validate(saved, schema("swside.sources-1.schema.json"))
    with pytest.raises(fetch.FetchRefused):
        fetch.fetch("geofabrik/fr/corse", "https://example.org/x.pbf", dest, inv=inv, today="2026-12-24", opener=opener)


def test_every_request_carries_the_generic_client_name(monkeypatch):
    seen = {}

    def fake_urlopen(req, timeout=0):
        seen.update(req.header_items())
        return FakeResponse(b"")

    monkeypatch.setattr(fetch.urllib.request, "urlopen", fake_urlopen)
    fetch._open("https://example.org/")
    assert seen["User-agent"] == common.CLIENT_NAME
    assert "@" not in common.CLIENT_NAME  # no address, no person


def test_registry_link_is_found_on_the_page_not_hard_coded():
    html = ('<html><a href="/autre-page.html">x</a><a href="IMG/pdf/notice.pdf">notice</a>'
            '<a class="doc" href="IMG/xlsx/extract_appareils-2031-02-01.xlsx">Extraction</a></html>')
    assert fetch.find_cairn_link(html) == \
        "https://www.strmtg.developpement-durable.gouv.fr/IMG/xlsx/extract_appareils-2031-02-01.xlsx"
    with pytest.raises(fetch.FetchFailed):
        fetch.find_cairn_link("<a href='x.pdf'>x</a>")
    assert "2026" not in Path(fetch.__file__).read_text(encoding="utf-8").split("def find_cairn_link")[1][:900]


def test_us_states_come_from_openskidata(tmp_path):
    handmade.write_openskidata(tmp_path / "work" / "raw" / "openskidata")
    states = fetch.us_states_with_ski_areas(tmp_path / "work" / "raw" / "openskidata" / "ski_areas.geojson")
    assert states == [("US-NH", "New Hampshire"), ("US-VT", "Vermont")]
    urls = dict(fetch.osm_extract_urls("us", fetch.load_inventory()))
    assert urls == {
        "geofabrik/us/new-hampshire": "https://download.geofabrik.de/north-america/us/new-hampshire-latest.osm.pbf",
        "geofabrik/us/vermont": "https://download.geofabrik.de/north-america/us/vermont-latest.osm.pbf"}
    fr = fetch.osm_extract_urls("fr", fetch.load_inventory())
    assert len(fr) == 7 and all(u.startswith("https://download.geofabrik.de/europe/france/") for _k, u in fr)


def test_no_overpass_anywhere_in_the_code():
    for path in common.LANE_DIR.glob("*.py"):
        text = path.read_text(encoding="utf-8").lower()
        assert "overpass-api" not in text and "interpreter?data" not in text, path.name


def test_wfs_paging_is_sorted_and_counted():
    url = fetch.wfs_url(2000)
    assert "SORTBY=cleabs" in url and "STARTINDEX=2000" in url and "COUNT=1000" in url
    assert "BDTOPO_V3%3Atransport_par_cable" in url


def test_committed_inventory_is_valid_and_has_no_machine_paths():
    path = common.LANE_DIR / "sources.json"
    text = path.read_text(encoding="utf-8")
    inv = json.loads(text)
    jsonschema.validate(inv, schema("swside.sources-1.schema.json"))
    assert text == common.canonical(inv, indent=1) + "\n"
    assert "/home/" not in text and "/root/" not in text and "/tmp/" not in text
