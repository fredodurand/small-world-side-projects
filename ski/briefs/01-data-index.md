# S1: ski data index for France and the United States

Lane S1. You own `ski/data/` and `ski/status/s1.md`. Branch `ski/s1-data-index`. Read `/CLAUDE.md`,
`/contracts/CONVENTIONS.md` (sections 1, 2, 5), `/ATTRIBUTION.md`, `ski/DATA-SOURCES.md` and `ski/DESIGN.md`
(sections 1 and 2) first.

Needs the data hosts of `tools/cloud/ENVIRONMENT.md` to be allowed. Check them first; if they are blocked, write
`tools/cloud/BLOCKED.md`, build everything against small hand-made fixtures, and say in your status that the
real run did not happen.

## What to build

1. **Fetch** (`ski/data/fetch.py`): downloads with a generic client name, at most once a day per file, each
   recorded with URL, date, bytes and sha256 in a `sources.json` inventory. Regional OpenStreetMap extracts for
   France's mountain regions and for US states with ski areas (derive the state list from OpenSkiData's US ski
   areas, do not hand-write it), OpenSkiData's files, the French registry spreadsheet (find its link on the
   page), BD TOPO cable-transport lines.
2. **Extract** (`extract.py`): the `osmium tags-filter` of `DATA-SOURCES.md`, then typed records for lifts,
   towers, stations, pistes, snow guns and resort areas, keeping every source identity and tag.
3. **Registry adapter** (`cairn.py`): the spreadsheet to records in namespace `cairn`, with the category codes
   mapped to the lift classes of `DESIGN.md`, section 3.
4. **Crosswalks** (`crosswalk.py`): map lift ↔ registry row by `ref:FR:CAIRN` (basis `mapped`); BD TOPO line ↔
   registry row by its source identifier (basis `mapped`); then a second pass for unmatched rows by resort,
   class and length, with a stated tolerance (basis `inferred`). Never match by position alone without the
   class and length test.
5. **Index** (`index.py`): one index per country that can cut the page for any window quickly: a spatial grid
   over record bounds is enough. Page cut writes `swside.ski-input/1` exactly as `DESIGN.md` section 2 defines
   it; the schema file lives here and S4 reads it.
6. **Completeness report** (`report.py`): by country and lift class: lifts, share with each attribute (class,
   occupancy, capacity, duration, grip, year, maker), share with all towers mapped, towers per km; pistes with
   difficulty, grooming, snowmaking, area geometry; registry join rate by class against the hand-measured 76 %;
   ski areas with and without geometry. Markdown plus the numbers as JSON.
7. **Fixtures** (`fixtures/`): six small pages, one per pilot place of `PLAN.md`, cut by the real pipeline, each
   under 200 kB (trim to the lifts and their towers if needed), with the attribution lines inside. These are the
   only data committed. They are ODbL-derived: say so in a `fixtures/LICENCE.md`.

## Checks

- Schema validation of every page; byte-identical output on a second run.
- The six pilot pages reproduce the lift counts of `DATA-SOURCES.md`, section 5, or explain each difference.
- OpenSkiData's lift count per country against your own extraction, with the differences classified.
- The suspicious "funicular" class in the US: look at ten of them and say what they are.

## Done

`pytest ski/data` passes; the report exists for both countries with real numbers (or the status says plainly
that only fixtures ran); the page schema and six fixtures are committed; `ski/status/s1.md` is current; a pull
request is open.

## Not in this lane

Completion rules, tower inference, assets, terrain downloads beyond what a check needs.
