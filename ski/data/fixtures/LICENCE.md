# Licence of the fixtures in this folder

The pilot pages (`bousquet.json`, `col-de-porte.json`, `killington.json`, `la-clusaz.json`, `vail.json`,
`val-thorens.json`) are data, not code.

**They are derived from OpenStreetMap and are made available under the Open Database License (ODbL) 1.0**,
https://opendatacommons.org/licenses/odbl/1-0/. If you share them or a database derived from them, keep them
under ODbL and keep the attribution lines below. Each page also carries its attribution lines in
`source.attribution`.

| Records in namespace | Come from | Licence | Attribution |
|---|---|---|---|
| `openskidata`, `osm` | OpenStreetMap, through OpenSkiData's daily files | ODbL 1.0 | © OpenStreetMap contributors; OpenSkiMap.org |
| `cairn` | STRMTG, CAIRN lift registry extract | Licence Ouverte 2.0 (Etalab) | Source: STRMTG, base CAIRN |
| `bdtopo` | IGN BD TOPO, `transport_par_cable` | Licence Ouverte 2.0 (Etalab) | Source: IGN |

Every record carries its namespace, so the ODbL-derived records can always be told from the Licence Ouverte
ones. Crosswalk records that link an `openskidata` or `osm` record are part of the derived database and are
ODbL too.

The inputs the tests run on are not here and are not derived from any source: `../tests/handmade.py` writes
them, in the formats of the sources above, for a place that does not exist.

The registry's operator column is not carried into any record: it can name a private person.

These six pages are the only source-derived data in the repository. Downloads, indexes and every other page
stay out of git (`/CLAUDE.md`, rule 6; `/ATTRIBUTION.md`).
