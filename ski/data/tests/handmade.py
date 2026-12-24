"""Hand-made inputs for the tests: one made-up resort, written in the formats of the real sources.

Nothing here describes a real place. The same node table feeds the OpenStreetMap text file (OPL) and the
OpenSkiData files, as the real OpenSkiData is derived from OpenStreetMap.

Layout (longitude, latitude in degrees; one unit in the 4th decimal of latitude is about 11 m):
- way 100  chairlift, 5 nodes with 3 pylons, registry number 040001 on the map        -> joined by number
- way 101  platter "Téléski du Banc", no number; row 040002 "BANC" has its length     -> joined by resort+name
- way 102  magic carpet, no row
- way 103  zip line: kept, not typed as a lift
- way 104  funicular (`railway=funicular`): outside the tags-filter
- way 105  disused chairlift (`disused:aerialway`): outside the tags-filter
- way 106  drag lift "Stade"; row 040003 has a BD TOPO line ending where it ends      -> joined by geometry
- ways 107, 108  two unnamed platters of the same length; rows 040005 and 040006      -> ambiguous, not joined
- way 109  platter beside the BD TOPO line of chairlift row 040004, wrong class       -> never joined
- way 110  downhill piste (line); way 111 downhill piste (area)
- way 120  outline of the resort (outer ring of relation 200, landuse=winter_sports)
- way 130  a street: dropped by the tags-filter
- node 20  snow cannon
"""
import json

NODES = {
    1: ("6.0000000", "45.0000000", {"aerialway": "station"}),
    2: ("6.0000000", "45.0020000", {"aerialway": "pylon"}),
    3: ("6.0000000", "45.0045000", {"aerialway": "pylon"}),
    4: ("6.0000000", "45.0070000", {"aerialway": "pylon"}),
    5: ("6.0000000", "45.0090000", {"aerialway": "station", "name": "Sommet, d'en haut"}),
    6: ("6.0050000", "45.0000000", {}),
    7: ("6.0050000", "45.0020000", {"aerialway": "pylon"}),
    8: ("6.0050000", "45.0040000", {}),
    9: ("6.0020000", "45.0000000", {}),
    10: ("6.0020000", "45.0005000", {}),
    11: ("6.0010000", "45.0080000", {}),
    12: ("6.0015000", "45.0050000", {}),
    13: ("6.0012000", "45.0020000", {}),
    14: ("6.0010000", "45.0002000", {}),
    15: ("6.0030000", "45.0060000", {}),
    16: ("6.0040000", "45.0050000", {}),
    17: ("6.0100000", "45.0000000", {}),
    18: ("6.0100000", "45.0030000", {}),
    20: ("6.0011000", "45.0030000", {"man_made": "snow_cannon"}),
    21: ("6.0060000", "45.0060000", {}),
    22: ("6.0070000", "45.0060000", {}),
    23: ("6.0070000", "45.0070000", {}),
    24: ("6.0060000", "45.0070000", {}),
    30: ("6.0200000", "45.0200000", {}),
    31: ("6.0210000", "45.0200000", {}),
    32: ("6.0080000", "45.0000000", {}),
    33: ("6.0080000", "45.0010000", {}),
    34: ("6.0090000", "45.0000000", {}),
    35: ("6.0090000", "45.0010000", {}),
    40: ("5.9900000", "44.9900000", {}),
    41: ("6.0300000", "44.9900000", {}),
    42: ("6.0300000", "45.0300000", {}),
    43: ("5.9900000", "45.0300000", {}),
    50: ("6.0120000", "45.0000000", {}),
    51: ("6.0120000", "45.0027000", {}),
    52: ("6.0130000", "45.0000000", {}),
    53: ("6.0130000", "45.0027000", {}),
    54: ("6.0150000", "45.0000000", {}),
    55: ("6.0150000", "45.0050000", {}),
}

WAYS = {
    100: ([1, 2, 3, 4, 5], {"aerialway": "chair_lift", "aerialway:occupancy": "4", "name": "Télésiège des Essais",
                            "ref:FR:CAIRN": "040001"}),
    101: ([6, 7, 8], {"aerialway": "platter", "name": "Téléski du Banc"}),
    102: ([9, 10], {"aerialway": "magic_carpet"}),
    103: ([15, 16], {"aerialway": "zip_line"}),
    104: ([32, 33], {"railway": "funicular"}),
    105: ([34, 35], {"disused:aerialway": "chair_lift"}),
    106: ([17, 18], {"aerialway": "drag_lift", "name": "Stade"}),
    107: ([50, 51], {"aerialway": "platter"}),
    108: ([52, 53], {"aerialway": "platter"}),
    109: ([54, 55], {"aerialway": "platter"}),
    110: ([11, 12, 13, 14], {"piste:type": "downhill", "piste:difficulty": "easy", "name": "La Verte"}),
    111: ([21, 22, 23, 24, 21], {"piste:type": "downhill", "piste:difficulty": "novice", "area": "yes"}),
    120: ([40, 41, 42, 43, 40], {}),
    130: ([30, 31], {"highway": "residential"}),
}

RELATIONS = {
    200: ([("w", 120, "outer")], {"type": "multipolygon", "landuse": "winter_sports", "name": "Station des Essais"}),
    201: ([("w", 100, ""), ("w", 110, "")], {"type": "site", "site": "piste", "name": "Station des Essais"}),
}


def _opl_escape(s: str) -> str:
    return "".join(c if c.isalnum() or c in "_:-.'" or ord(c) > 127 else f"%{ord(c):x}%" for c in s)


def _opl_tags(tags: dict) -> str:
    return ",".join(f"{_opl_escape(k)}={_opl_escape(v)}" for k, v in sorted(tags.items()))


def opl_text() -> str:
    """The made-up resort as an OpenStreetMap OPL file (nodes, ways, relations, each sorted by id)."""
    lines = [f"n{i} v1 dV c1 t2020-01-01T00:00:00Z i1 utest T{_opl_tags(t)} x{x} y{y}"
             for i, (x, y, t) in sorted(NODES.items())]
    lines += [f"w{i} v{2 if i == 100 else 1} dV c1 t2020-01-01T00:00:00Z i1 utest T{_opl_tags(t)} "
              f"N{','.join(f'n{r}' for r in refs)}" for i, (refs, t) in sorted(WAYS.items())]
    lines += [f"r{i} v1 dV c1 t2020-01-01T00:00:00Z i1 utest T{_opl_tags(t)} "
              f"M{','.join(f'{k}{ref}@{role}' for k, ref, role in members)}"
              for i, (members, t) in sorted(RELATIONS.items())]
    return "\n".join(lines) + "\n"


def write_opl(path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(opl_text(), encoding="utf-8")


# --- OpenSkiData files --------------------------------------------------------------------------------------

AREA = f"{0xA1:040x}"
AREA_POINT = f"{0xA2:040x}"


def _fid(n: int) -> str:
    return f"{n:040x}"


def _coords(refs, z="1000.0"):
    # numbers, as in the real files; the reader must keep their text
    return "[" + ",".join(f"[{NODES[r][0]},{NODES[r][1]},{z}]" for r in refs) + "]"


def _place(code="FR-38", country="FR", region="Isère"):
    return {"iso3166_1Alpha2": country, "iso3166_2": code,
            "localized": {"en": {"country": "x", "locality": None, "region": region}}}


def _area_stub(area_id=AREA):
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [6.0, 45.0]},
            "properties": {"id": area_id, "name": "Station des Essais", "type": "skiArea", "status": "operating",
                           "activities": ["downhill"]}}


def _feature_line(props: dict, geometry_text: str) -> str:
    return '{"geometry":' + geometry_text + ',"properties":' + json.dumps(props, ensure_ascii=False) + ',"type":"Feature"}'


def _lift(way_id, lift_type, status="operating", **extra):
    refs = WAYS[way_id][0]
    props = {"type": "lift", "id": _fid(way_id), "liftType": lift_type, "status": status, "name": None,
             "ref": None, "refFRCAIRN": None, "occupancy": None, "capacity": None, "duration": None,
             "detachable": None, "bubble": None, "heating": None, "oneway": None, "access": None,
             "places": [_place()], "skiAreas": [_area_stub()], "stations": [], "websites": [],
             "sources": [{"type": "openstreetmap", "id": f"way/{way_id}"}]}
    props.update(extra)
    return _feature_line(props, '{"type":"LineString","coordinates":' + _coords(refs) + "}")


def _station(station_n, node_id, lift_way, position):
    x, y, tags = NODES[node_id]
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [float(x), float(y), 1000.0]},
            "properties": {"type": "spot", "spotType": "lift_station", "id": _fid(station_n),
                           "liftId": _fid(lift_way), "name": tags.get("name"), "position": position,
                           "entry": position == "bottom", "exit": position == "top", "building": None,
                           "sources": [{"type": "openstreetmap", "id": f"node/{node_id}"}]}}


def openskidata_files() -> dict:
    """File name -> text, in the publisher's layout: a FeatureCollection with one feature per line."""
    lifts = [
        _lift(100, "chair_lift", name="Télésiège des Essais", refFRCAIRN="040001", occupancy=4, capacity=2400,
              duration=300, detachable=False,
              stations=[_station(0x51, 1, 100, "bottom"), _station(0x55, 5, 100, "top")]),
        _lift(101, "platter", name="Téléski du Banc"),
        _lift(102, "magic_carpet"),
        _lift(104, "funicular"),
        _lift(105, "chair_lift", status="disused"),
        _lift(106, "drag_lift", name="Stade"),
        _lift(107, "platter"),
        _lift(108, "platter"),
        _lift(109, "platter"),
    ]
    run_common = {"type": "run", "status": "operating", "uses": ["downhill"], "ref": None, "grooming": None,
                  "lit": None, "gladed": None, "oneway": True, "patrolled": None, "snowmaking": True,
                  "snowfarming": None, "difficultyConvention": "europe", "places": [_place()],
                  "skiAreas": [_area_stub()], "websites": []}
    runs = [
        _feature_line({**run_common, "id": _fid(110), "name": "La Verte", "difficulty": "easy",
                       "sources": [{"type": "openstreetmap", "id": "way/110"}]},
                      '{"type":"LineString","coordinates":' + _coords(WAYS[110][0]) + "}"),
        _feature_line({**run_common, "id": _fid(111), "name": None, "difficulty": "novice",
                       "sources": [{"type": "openstreetmap", "id": "way/111"}]},
                      '{"type":"Polygon","coordinates":[' + _coords(WAYS[111][0]) + "]}"),
    ]
    area_common = {"type": "skiArea", "status": "operating", "activities": ["downhill"],
                   "runConvention": "europe", "websites": [], "wikidataID": None}
    areas = [
        _feature_line({**area_common, "id": AREA, "name": "Station des Essais", "places": [_place()],
                       "sources": [{"type": "openstreetmap", "id": "relation/200"}]},
                      '{"type":"Polygon","coordinates":[' + _coords(WAYS[120][0]) + "]}"),
        _feature_line({**area_common, "id": AREA_POINT, "name": "Ancien Stade", "places": [_place()],
                       "sources": [{"type": "skimap.org", "id": "999"}]},
                      '{"type":"Point","coordinates":[6.5,45.5]}'),
        _feature_line({**area_common, "id": _fid(0xB1), "name": "Test Hill",
                       "places": [_place("US-VT", "US", "Vermont")], "sources": []},
                      '{"type":"Point","coordinates":[-72.5,44.0]}'),
        _feature_line({**area_common, "id": _fid(0xB2), "name": "Other Hill",
                       "places": [_place("US-NH", "US", "New Hampshire")], "sources": []},
                      '{"type":"Point","coordinates":[-71.5,44.0]}'),
    ]

    def collection(lines):
        return '{"type": "FeatureCollection", "features":[\n' + "\n,\n".join(lines) + "\n]}\n"

    return {"lifts.geojson": collection(lifts), "runs.geojson": collection(runs),
            "ski_areas.geojson": collection(areas)}


def write_openskidata(directory) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name, text in openskidata_files().items():
        (directory / name).write_text(text, encoding="utf-8")


# --- registry and BD TOPO -------------------------------------------------------------------------------------

REGISTRY_HEADER = ("BC", "Numéro appareil", "Nom de l'appareil", "Code catégorie appareil", "Catégorie appareil",
                   "Famille de l'appareil", "Nom du massif", "Nom de la station", "Statut", "Année de pose",
                   "Exploitant", "Constructeur principal", "Saison exploitation", "Exploitation nuit",
                   "Vitesse exp auto montée", "Vitesse exp auto descente", "Debit autorise montee",
                   "Debit autorise descente", "Denivelee", "Altitude inferieure", "Altitude superieure",
                   "Longueur appareil", "Moment puissance", "Position motrice", "Teleski difficile")


def _row(number, name, code, year, speed, capacity, drop, length):
    return ("Bureau d'essai", number, name, code, "libellé", "famille", "Massif d'essai", "STATION DES ESSAIS",
            "Montagne", year, "EXPLOITANT D'ESSAI", "CONSTRUCTEUR D'ESSAI", "Hiver", None, speed, None, capacity,
            None, drop, 1000, 1000 + drop, length, 10, "AVAL", None)


REGISTRY_ROWS = [
    REGISTRY_HEADER,
    # numbers are stored as numbers in the real file, which drops the leading zero of département 04
    _row(40001, "ESSAIS", "TSF", 1987, 2.3, 2400, 280, 1040),
    _row(40002, "BANC", "RDP", 1975, 3.5, 900, 120, 460),
    _row(40003, "COMBE", "RFP", 1969, 2.5, 600, 100, 350),
    _row(40004, "CRETE", "TSD", 2004, 5, 3000, 150, 575),
    _row(40005, "JUMEAU 1", "RDP", 1980, 3.5, 900, 0, 300),
    _row(40006, "JUMEAU 2", "RDP", 1980, 3.5, 900, 0, 300),
]


def write_registry(path) -> None:
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    for row in REGISTRY_ROWS:
        ws.append(list(row))
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def bdtopo_page() -> str:
    def feat(n, cleabs, nature, ids, coords):
        return ('{"type":"Feature","id":"transport_par_cable.%d","geometry":{"type":"LineString","coordinates":%s},'
                '"geometry_name":"geometrie","properties":%s}' % (n, coords, json.dumps(
                    {"cleabs": cleabs, "nature": nature, "toponyme": None, "etat_de_l_objet": "En service",
                     "identifiants_sources": ids, "precision_planimetrique": 2.5}, ensure_ascii=False)))
    feats = [
        # the line of row 040003, ending within a few metres of way 106's ends
        feat(1, "TRANCABL0000000000000001", "Téléski", "STRMTG:040003",
             "[[6.0100100,45.0000100,1000.0],[6.0100000,45.0015000,1050],[6.0100000,45.0029900,1100.5]]"),
        # the line of chairlift row 040004, lying exactly on platter way 109
        feat(2, "TRANCABL0000000000000002", "Télésiège", "STRMTG:040004",
             "[[6.0150000,45.0000000,1000.0],[6.0150000,45.0050000,1150.0]]"),
        feat(3, "TRANCABL0000000000000003", "Tyrolienne géante", None,
             "[[6.0030000,45.0060000,1200.0],[6.0040000,45.0050000,1150.0]]"),
    ]
    return ('{"type":"FeatureCollection","features":[' + ",".join(feats)
            + '],"totalFeatures":3,"numberMatched":3,"numberReturned":3}')


def write_bdtopo(directory) -> list:
    directory.mkdir(parents=True, exist_ok=True)
    p = directory / "transport_par_cable.000000.json"
    p.write_text(bdtopo_page(), encoding="utf-8")
    return [p]


def write_all(tmp) -> dict:
    """Every hand-made input under `tmp`; returns the arguments of index.gather for the two backbones."""
    write_opl(tmp / "osm" / "essais.osm.opl")
    write_openskidata(tmp / "openskidata")
    write_registry(tmp / "cairn" / "registre.xlsx")
    pages = write_bdtopo(tmp / "bdtopo")
    base = {"openskidata_dir": tmp / "openskidata", "cairn_file": tmp / "cairn" / "registre.xlsx",
            "bdtopo_files": pages}
    return {"openskidata": base, "osm_source": tmp / "osm" / "essais.osm.opl", "base": base}
