# Data sources and licences

Sources a pipeline in this repository may read. Anything not listed here needs a new row, with its licence checked
on the source's own site, before it is used. Files downloaded from these sources are not committed.

| Source | Used for | Licence | Attribution line |
|---|---|---|---|
| OpenStreetMap (Geofabrik extracts) | Lift lines, towers, stations, pistes, snow guns, buildings | ODbL 1.0 | © OpenStreetMap contributors |
| OpenSkiData (`tiles.openskimap.org`) | Ski-area grouping, statistics, elevation profiles | ODbL 1.0 | © OpenStreetMap contributors; OpenSkiMap.org |
| STRMTG, CAIRN lift registry extract | French lift type, maker, year, speed, capacity, length, drop | Licence Ouverte 2.0 (Etalab) | Source: STRMTG, base CAIRN |
| IGN BD TOPO, RGE ALTI, LiDAR HD, BD ORTHO | French lift lines, stations, terrain, point clouds | Licence Ouverte 2.0 (Etalab) | Source: IGN |
| DDT Haute-Savoie, ski domains | Pistes with colour and snowmaking in Haute-Savoie | Licence Ouverte 2.0 (Etalab) | Source: DDT de la Haute-Savoie |
| USGS 3DEP elevation and lidar | US terrain and tower detection | US public domain | Source: U.S. Geological Survey |
| Copernicus DEM GLO-30 | Terrain where nothing finer is reachable | Copernicus licence, free with attribution | © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA |

## Consequences

- **ODbL share-alike.** A database derived from OpenStreetMap or OpenSkiData (the ski index, any extract or join
  that still carries their geometry or attributes) may be published only under ODbL. Keep such data out of git;
  if a derived database is ever published, it is published under ODbL with the attribution above. 3D models and
  renders are produced works: they need the attribution line, not the licence.
- **Licence Ouverte** data may be mixed and redistributed with attribution.
- **Keep sources separable.** Each record carries its namespace and its basis (`contracts/CONVENTIONS.md`), so an
  ODbL-derived attribute can always be told from a Licence Ouverte one.

## Never ingested

The following are copyrighted or forbid reuse. They may be looked at by a person or an agent as a modelling
reference, one page at a time, and nothing from them is stored, scraped, tabulated or committed:
remontees-mecaniques.net, Lift-World.info, Liftblog.com (unless its author gives written permission),
Skiresort.info, skipass.com, OnTheSnow, Skimap.org trail maps, manufacturers' brochures and reference books,
New England Ski History, and any scanned resort trail map.
