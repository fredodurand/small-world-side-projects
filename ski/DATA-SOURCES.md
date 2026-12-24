# Ski resorts: data sources

Checked online on 24 December 2026 by downloading the files or querying the services, unless a line says
otherwise. Counts are from that day. Licences and attribution lines are in `/ATTRIBUTION.md`.

## 1. Both countries

### OpenStreetMap, from regional extracts

Backbone for geometry: lift lines, towers, stations, pistes, snow guns, buildings.

- Extracts: `https://download.geofabrik.de/` (`.osm.pbf`). Sizes: whole US 11.5 GB; Colorado 373 MB, Utah 165 MB,
  California 1.2 GB, Vermont 44 MB, New Hampshire 70 MB. France is split by region; take the regions that have
  mountains (Auvergne-Rhône-Alpes, Provence-Alpes-Côte d'Azur, Occitanie, Nouvelle-Aquitaine,
  Bourgogne-Franche-Comté, Grand Est, Corse) or the whole country.
- Filter (pylon nodes come along as members of the lift ways):
  `osmium tags-filter in.pbf nwr/aerialway nwr/piste:type nwr/landuse=winter_sports r/site=piste n/man_made=snow_cannon -o ski.pbf`
- Never the public Overpass API.

Tags that matter, with worldwide counts:

| Tag | Count | Note |
|---|---|---|
| `aerialway=pylon` (nodes) | 147,718 | Tower positions; 19,802 in France |
| `aerialway=station` | 36,261 | |
| `aerialway=chair_lift` | 9,069 | |
| `aerialway=platter` / `drag_lift` / `t-bar` / `j-bar` | 4,538 / 4,138 / 2,895 / 218 | Surface lifts |
| `aerialway=magic_carpet` / `rope_tow` | 3,437 / 1,888 | |
| `aerialway=gondola` / `cable_car` / `mixed_lift` | 2,153 / 1,094 / 110 | |
| `aerialway:occupancy` | 10,949 | Seats per carrier |
| `aerialway:capacity` | 7,474 | People per hour |
| `aerialway:duration` | 5,969 | Minutes; with length gives speed |
| `aerialway:bubble` / `aerialway:heating` | 4,210 / 4,489 | |
| `aerialway:detachable` | 738 | Rare. The tagging convention is that gondolas, chairlifts and mixed lifts are detachable unless tagged otherwise, which is false for most older chairlifts: do not use it as the rule (see `DESIGN.md`) |
| `piste:type` | 346,754 | 123,005 downhill, 184,060 nordic |
| `piste:difficulty` / `piste:grooming` | 227,559 / 205,947 | |
| `landuse=winter_sports` / `site=piste` relations | 4,363 / 1,493 | Resort areas |
| `man_made=snow_cannon` | 12,184 | Sparse: 4,493 in France |

Also not to forget: `ref:FR:CAIRN` on French lifts (the registry number), `start_date`, `manufacturer`
(about 600 worldwide), `piste:name`, `piste:ref`, `piste:lit`, `area=yes` piste polygons.

### OpenSkiData

`https://tiles.openskimap.org/geojson/{ski_areas,runs,lifts,spots}.geojson`, the same under `/csv/`, and
`https://tiles.openskimap.org/openskidata.gpkg` (418 MB). Sizes: runs 873 MB, lifts 128 MB, ski areas 21 MB,
spots 118 MB; lifts as CSV 11.5 MB. Rebuilt daily; **download each file at most once a day**; the format is
declared unstable, so pin the download date and keep a schema check.

- Worldwide: 12,398 ski areas, 233,989 runs, 33,499 lifts.
- Lifts carry type, status, name, occupancy, capacity, duration, detachable, bubble, heating, 3D coordinates
  and an elevation profile. Runs carry difficulty, grooming, snowmaking and an elevation profile. Ski areas
  carry statistics (runs by difficulty, lifts by type, vertical).
- It does **not** carry towers or snow guns: take those from OpenStreetMap.
- It groups runs and lifts into ski areas, which raw OpenStreetMap does not do reliably. Use it for grouping and
  statistics, and as a cross-check of our own extraction.
- Some of its ski-area points come from a third-party list whose terms are restrictive: use ski areas that have
  OpenStreetMap geometry, and treat point-only areas as names without geometry.
- Its "funicular" count for the US (178) looks too high: check before using that class.

## 2. France

| Source | What | Access |
|---|---|---|
| **STRMTG CAIRN extract** | One row per lift, 3,344 rows (stock at 1 August 2026), 301 resorts. Registry number, name, category code (`TSF` fixed chair, `TSD` detachable chair, `TSCD` chair and cabin mix, `TCD` detachable gondola, `RDP`/`RFP` surface lifts, `TBV` reversible tramway, `FUN` funicular and others), massif, resort, year built, operator, main manufacturer, speed, permitted capacity up and down, vertical drop, lower and upper altitude, length, drive position. Year and length filled on about 100 % of rows, capacity on 93 %. **No geometry, no tower count, no carrier model.** | Spreadsheet linked from `https://www.strmtg.developpement-durable.gouv.fr/base-de-donnees-cairn-a398.html`. The file name carries its date; find the link on the page, do not hard-code it. |
| **IGN BD TOPO**, layer `BDTOPO_V3:transport_par_cable` | 3,069 lift lines with 3D geometry and a nature (chairlift 889, surface lift 1,559, gondola or tramway 258, other). 2,548 carry `identifiants_sources = STRMTG:<number>`. Stations are in `equipement_de_transport`; buildings with heights in `batiment`. **No pistes and no lift towers** (its pylon layer is power lines only). | WFS `https://data.geopf.fr/wfs/ows`, or by département from `https://data.geopf.fr/telechargement/resource/BDTOPO` |
| **IGN LiDAR HD** | Classified point cloud, at least 10 pulses per m², 1 km tiles; complete over the Alps and Pyrenees | `https://www.data.gouv.fr/datasets/nuages-de-points-lidar-hd` |
| IGN RGE ALTI 1 m, BD ORTHO | Terrain and orthophotos | `data.gouv.fr`, by département |
| **DDT Haute-Savoie ski domains** | 705 lift lines with registry number, 1,215 pistes with colour, 31 domain polygons, pistes with snowmaking, water intakes | `https://www.data.gouv.fr/datasets/ensemble-des-donnees-sur-les-domaines-skiables-alpins-de-haute-savoie` |
| DDT Savoie, DDT Vosges | Pistes and lifts; Savoie's lift layer is from 2017 | `data.gouv.fr` |

**The join.** OpenStreetMap lift → registry row by `ref:FR:CAIRN`; BD TOPO line → registry row by `STRMTG:<n>`.
Measured: 2,542 of 3,344 registry rows match an OpenStreetMap lift by number (76 %); detachable chairs 93 %,
fixed chairs 91 %, gondolas 86 %, surface lifts 79 %, carpets and other small lifts 38 %. An unmatched row is
often mapped but lacks the reference: a second pass by resort, type and length is worth doing, recorded as a
crosswalk with basis `inferred`.

France in OpenStreetMap: 3,546 lifts, 3,340 operating (platter 978, chair 857, drag 742, carpet 387, gondola
204, funicular 136 including urban ones, rope tow 101, cable car 63, mixed 27). Outside carpets and rope tows:
occupancy on 48 %, capacity on 70 %, registry number on 89 %, detachable on 7 %. About 97 % of downhill pistes
carry a difficulty.

Registry manufacturer counts, useful for deciding which generic families to build first: one maker has 1,284
lifts, the next 491, then 243 (carpets), 204, 164 (rope tows), 121, 108, 41.

## 3. United States

There is no open national or state lift registry. What exists:

| Source | What | Status |
|---|---|---|
| OpenStreetMap and OpenSkiData | 3,679 operating lifts (chair 2,042, carpet 649, rope tow 405, T-bar 107, gondola 107). Occupancy on 86 % of aerial lifts, **detachable on 3 %**, capacity on 402, bubble on 708. 25,043 downhill runs, 97 % with difficulty, 35 % with grooming. 584 operating downhill ski areas, 465 with geometry. | Backbone |
| USGS 3DEP | 1 m elevation models and lidar point clouds | Terrain; later, tower detection |
| Vermont state lift layer | 172 lift lines with type and name | Licence "custom", not marked open: cross-check by eye only, not ingested |
| State tramway boards | Lift registration is mandatory but no registry is published | Would need a public-records request |

Maker, year, grip type and speed are therefore mostly unknown in the US and are filled by the rules of
`DESIGN.md`, each with basis `inferred` or `prior`.

## 4. Terrain for the reference generator

- France: RGE ALTI 1 m; LiDAR HD where towers are to be found.
- US: 3DEP 1 m.
- Anywhere, when the above are not reachable: Copernicus GLO-30 on public cloud storage
  (`copernicus-dem-30m.s3.amazonaws.com`). It is a surface model: under forest it sits several metres above
  the ground, and its effective resolution is coarser than its 30 m posting. State which terrain was used and
  its expected error in every report.

## 5. Checks made on six resorts

Towers counted through the map's own records on 24 December 2026. "Official" for France means the registry, not
the resort's website.

| Resort | Registry lifts | Mapped lifts | Lifts with towers mapped | Downhill runs with difficulty |
|---|---|---|---|---|
| Val Thorens | 29 | 33 | 18 of 22 sampled | |
| La Clusaz | 34 | 51 (the mapped area is wider) | 16 of 16 | |
| Font-Romeu | 31 | 25 | 10 of 20 | |
| Col de Porte | 4 | 6 | 1 of 5 | |
| Vail | | 32 operating (20 chair, 2 gondola, 6 carpet, 3 platter, 1 T-bar) | 26 of 26, 422 towers | 337 of 337 |
| Killington | | 22 operating | 17 of 19, 267 towers | 196 of 196 |
| Bousquet | | 4 (2 chair, 2 carpet) | 2 of 2, 19 towers | 19 of 19 |

Reading: geometry, type and towers are strong at large resorts and at many small US hills; towers are patchy at
small French resorts; the attributes needed to choose a model (grip, speed, maker, year) come from the registry
in France and from rules in the US.

## 6. Not verified

- The exact list of `aerialway:*` keys that survive in other map distributions; not needed.
- US-only and France-only counts from the tag statistics service (it refused repeated requests); country totals
  above come from OpenSkiData instead.
- Whether public-records requests to state tramway boards would produce a usable list.
