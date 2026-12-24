Run the tests with `python3 -m pytest ski/data` from the repository root.

# Ski data index (lane S1)

Turns open data into one ski index per country (France, United States) and cuts `swside.ski-input/1` pages from
it on demand. Nothing is prepared per resort: the index covers a country, and a page is cut when it is asked for.

State of the real run, numbers and what is not verified: `ski/status/s1.md`. Numbers by country and lift class:
`report/completeness.md`.

## What a downstream lane needs

- **Page schema**: `schemas/swside.ski-input-1.schema.json`. Lane S4 reads pages against this file.
- **Six pilot pages**: `fixtures/*.json`, cut by the real pipeline, each below 200 kB; licence in
  `fixtures/LICENCE.md` (ODbL-derived).
- **Cut a page yourself** (needs a built index, see below):

```bash
python3 ski/data/index.py cut --country fr --ski-area "La Clusaz" --out page.json
```

```bash
python3 ski/data/index.py cut --country us --window -106.40,39.58,-106.30,39.66 --layers lifts,areas --out page.json
```

  A page takes about 0.3 s to cut; it reads only the index lines its window touches.

## Setup

```bash
pip install -r ski/data/requirements.txt
```

`extract.py` also needs the `osmium` command (`apt-get install osmium-tool`). The tests that use it are skipped
when it is missing.

## The real run

Downloads and indexes go to the work directory (`work/ski/` at the repository root, or `$SKI_WORK`); it is
ignored by git. Each step is one command.

```bash
python3 ski/data/fetch.py probe
```

```bash
python3 ski/data/fetch.py openskidata
```

```bash
python3 ski/data/fetch.py cairn
```

```bash
python3 ski/data/fetch.py bdtopo
```

```bash
python3 ski/data/fetch.py osm --country fr
```

```bash
python3 ski/data/fetch.py osm --country us
```

```bash
python3 ski/data/index.py build --country fr
```

```bash
python3 ski/data/index.py build --country us
```

```bash
python3 ski/data/pilots.py write
```

```bash
python3 ski/data/report.py
```

`fetch.py` keeps the download rules: a generic client name, at most one request per file per UTC day (a second
request is refused, also after a failure), and one line per download in `sources.json` with URL, date, bytes and
sha256. `fetch.py osm` filters each regional extract as soon as it is downloaded and deletes the unfiltered file.
The list of US states is derived from the ski areas in OpenSkiData, never written by hand.

`index.py build` uses the OpenStreetMap extracts when they are there (`backbone: osm`) and OpenSkiData otherwise
(`backbone: openskidata`). The backbone is written in every page (`source.backbone`), and the `complete` block
says which layers the page can be trusted for: with the OpenSkiData backbone, `complete.towers` and
`complete.snow_guns` are `false`, because OpenSkiData carries neither pylons nor snow guns.

## Files

| File | What it does |
|---|---|
| `common.py` | Client name, attribution lines, the one coordinate parser (`e7`: decimal text to integer 1e-7 degree), canonical JSON |
| `fetch.py` | Polite downloads and the `sources.json` inventory |
| `extract.py` | The `osmium tags-filter` of `ski/DATA-SOURCES.md`, then typed records in namespace `osm` |
| `openskidata.py` | OpenSkiData files to records in namespace `openskidata`, with crosswalks to their `osm` sources |
| `cairn.py` | Registry spreadsheet to records in namespace `cairn`; category codes to lift classes |
| `bdtopo.py` | BD TOPO cable-transport lines to records in namespace `bdtopo` |
| `model.py` | Record types, lift classes of `ski/DESIGN.md` section 3, lengths, window tests |
| `crosswalk.py` | Crosswalk records with a basis, and the hold-out check of the inferred passes |
| `index.py` | Country index, page cut, page check against the schema |
| `pilots.py` | The six pilot pages and their counts against `ski/DATA-SOURCES.md` section 5 |
| `report.py` | Completeness report |
| `schemas/` | JSON Schemas of the page, the inventory, the index header and the report |
| `fixtures/` | Six pilot pages, their manifest `pilots.json`, `LICENCE.md` |
| `observations/` | Judgements made by a session and recorded as data with basis `observed` |
| `report/` | `completeness.json` and `completeness.md`, written by `report.py` |
| `tests/` | Tests; `tests/handmade.py` builds a made-up resort in every source format |

## Crosswalks

A crosswalk is a record `{a, b, basis, rule, evidence}` between two identities. The passes, in order:

1. `ref:FR:CAIRN` on a map lift equals a registry number: basis `mapped`. BD TOPO's `STRMTG:<number>` identifier
   equals a registry number: basis `mapped`.
2. `bdtopo-geometry+class+length`: a registry row that has a BD TOPO line and no map lift is joined to the map
   lift whose two ends lie on the line's two ends, of a compatible class and length: basis `inferred`.
3. `resort+class+length+name`: within the ski areas that hold most of a registry resort's joined lifts, a row
   is joined to the only map lift of a compatible class and length whose name agrees: basis `inferred`.

No pass joins by position alone, and every inferred join must be unique in both directions. A row with several
candidates is counted as ambiguous and left alone.

## Parameters

Policy choices are named values with a recommended default. Change them in the file named; the report prints
those of the crosswalk.

| Parameter | Default | Where | Why this value |
|---|---|---|---|
| `LENGTH_TOLERANCE` | 0.10 | `crosswalk.py` | Map slope length over registry length has median 0.994, and 88 % of number-joined pairs are within 10 % |
| `ENDPOINT_TOLERANCE_M` | 60.0 | `crosswalk.py` | End-to-end distance between a map lift and its BD TOPO line has median 8 m, 95 % within 60 m |
| `MIN_RESORT_SHARE` | 0.5 | `crosswalk.py` | A ski area stands for a registry resort when it holds at least half of that resort's number-joined lifts |
| `ACCEPT_RESORT_WITHOUT_NAME` | off | `crosswalk.py` | Without the name the rule was right for 48 hidden rows and wrong for 23; with it, 173 and 9 |
| `EXCLUDED_STATUS` | abandoned, proposed, planned, construction | `crosswalk.py` | The registry lists lifts that exist; disused lifts stay candidates because the registry keeps them |
| `CATEGORY["RAE"]` | `platter`, basis `inferred` | `cairn.py` | The code covers three map types; among number-joined rows 129 are platters, 67 drag lifts, 14 T-bars |
| `CELL_E7` | 500000 (0.05°) | `index.py` | Grid cell of the index; a resort touches a handful of cells, so a cut reads a few hundred lines |
| `AREA_MARGIN_E7` | 20000 (about 200 m) | `index.py` | Margin around a ski area's records when a page is asked for by name |
| `FIXTURE_BUDGET_BYTES` | 200000 | `pilots.py` | Size limit for fixtures in `CLAUDE.md`, rule 6 |
| `MAX_PLAUSIBLE_SPAN_M` | 400 | `report.py` | Longest span between mapped pylons before a lift is counted as "some towers missing" |
| `WFS_PAGE_SIZE` | 1000 | `fetch.py` | Features per request to the BD TOPO service |

Lengths are computed with binary floating point: they feed a tolerance test and a report, never a coordinate.
Coordinates never pass through a float.

## Notes

- `spots.geojson` of OpenSkiData is downloaded and recorded but not read yet.
- A fixture that had to be trimmed says so in `source.cut` (what was kept, what was left out) and sets the
  `complete` flag of every trimmed layer to `false`.
- The public Overpass API is never used, and no site of the "Never ingested" list of `ATTRIBUTION.md` is read.
