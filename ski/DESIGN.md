# Ski resorts: generator design

24 December 2026. A lift is a cable on supports, so this follows the design the main project uses for power
lines: every source is turned into one page format, a completion step fills what is missing with a basis on
every value, and a realization step emits placements, spans and movers. The realizer never branches on where a
record came from.

## 1. Layers

| Layer | Content | Runs |
|---|---|---|
| Country index | Ski layer of a country extract: lifts, towers, stations, pistes, snow guns, resort areas, plus registry rows and crosswalks | Once per source snapshot, whole country (lane S1) |
| Page cut | The records intersecting a requested window, as one `swside.ski-input/1` page | On demand |
| Completion | Typed lifts with every attribute filled and graded; towers where none are mapped; stations; carriers; piste corridors; equipment along pistes | On demand (lane S4) |
| Realization | `swside.ski-scene/1`: instances, spans, movers, ground requests, coverage | On demand (lane S4) |
| Preview | A GLB of the scene and renders, for checking only | Tests and reports |

Nothing is stored per resort. A "resort" is a query window, or the set of lifts and runs a ski-area record
groups.

## 2. Input page `swside.ski-input/1`

Shaped like the map source so adapters stay thin. Canonical JSON, keys sorted, **every coordinate an integer**
in 1e-7 degree; decimal quantities stay tag strings and are parsed by one documented parser.

```json
{
  "schema": "swside.ski-input/1",
  "source": {"snapshot": "2026-12-24", "attribution": ["© OpenStreetMap contributors", "Source: STRMTG, base CAIRN"]},
  "window": {"westE7": -733200000, "southE7": 424100000, "eastE7": -732600000, "northE7": 424400000},
  "complete": {"lifts": true, "pistes": true, "terrain": false},
  "nodes": [{"ns": "osm", "id": 1, "lonE7": -732900000, "latE7": 424250000, "basis": "mapped",
             "tags": {"aerialway": "pylon"}}],
  "ways": [{"ns": "osm", "id": 2, "version": 5, "refs": [0, 1, 2], "basis": "mapped",
            "tags": {"aerialway": "chair_lift", "aerialway:occupancy": "2"}}],
  "relations": [],
  "registry": [{"ns": "cairn", "id": "12345", "basis": "mapped", "fields": {"category": "TSF", "year": "1987"}}],
  "crosswalks": [{"a": ["osm", "way", 2], "b": ["cairn", "row", "12345"], "basis": "mapped", "rule": "ref:FR:CAIRN"}]
}
```

- `(ns, kind, id)` is the owner identity. Namespaces: `osm`, `cairn`, `bdtopo`, later `lidar` for detected towers.
- `refs` are indices into this page's `nodes`. A way that crosses the window carries all of its nodes, because
  inferred towers are keyed by distance along the way from its first node.
- `complete.<layer>` false or absent means unknown coverage: produce what is possible and report the page as
  partial.
- Arrays are sorted by `(ns, id)`; tags by key.

## 3. Completion rules

Each rule is a small function with named parameters, a default, and the basis it produces. Every rule has a
test, and every parameter is listed in one table generated from the code.

**Lift class.** Map tags and registry codes reduce to one enumeration: `chair_fixed`, `chair_detachable`,
`gondola`, `chair_gondola_mix`, `tram_reversible`, `multi_rope_gondola`, `funicular`, `t_bar`, `platter`,
`platter_detachable`, `j_bar`, `rope_tow`, `carpet`.

**Grip (fixed or detachable).** Mapped when the registry or a tag says so. Otherwise inferred, in order: bubble
or heating present → detachable; occupancy 6 or more → detachable; speed from length and duration above a
threshold → detachable; otherwise a decision from occupancy, length and region. **Fit and score this rule on
France**, where the registry gives the truth for about 800 chairlifts, then apply it to the US and report the
expected error rate with it. The map's convention that every chairlift is detachable unless tagged otherwise is
not used.

**Speed, capacity, carrier count.** Mapped where present. Otherwise speed is a prior by class (fixed chair about
2.0–2.6 m/s, detachable chair and gondola about 5–6 m/s, surface lifts about 2–4 m/s, tramways about 7–12 m/s:
estimates, to confirm). Capacity is mapped or a prior by class and occupancy. Then
interval = 3600 × occupancy / capacity, spacing = speed × interval, and the carrier count follows from the rope
length. Check the result against the class's plausible range and count the cases that fall outside.

**Direction and stations.** The lower end is the loading station unless the tags or the registry say otherwise.
Drive position comes from the registry in France and from a prior by class elsewhere. Station footprints come
from mapped station records or buildings when present.

**Era and family.** Year built (registry, or `start_date`) selects the design era; with no year, a prior by
country, class and occupancy. The family chosen and its basis are recorded per lift.

**Towers.**
- Where pylons are mapped, their positions are used (`mapped`); their heights are inferred from the rope
  profile below.
- Where none are mapped, towers are placed from the terrain profile along the line: keep the carrier's clearance
  above the ground between a minimum and a maximum; put support towers where the ground is convex and hold-down
  towers where it is concave enough that a taut rope would lift off or rise too high; respect a maximum span by
  class; put a tower near each station. The number of sheaves on a tower follows from the angle the rope turns
  there. All thresholds are parameters with estimates as defaults.
- **Measure the rule where the truth is mapped.** At lifts with complete mapped pylons, run the rule blind and
  report count ratio and distance from each mapped tower to the nearest placed one, by class and by terrain
  source. This is the acceptance number for inferred towers; without it the rule is unverified.
- Each tower gets a height (rope height minus the sheave train's offset), a lean if the line turns in the
  vertical plane beyond a threshold, and a sheave-train kind and count per side.
- Identity: `<lift identity>#tower/<ordinal from the lower station>`; a mapped pylon keeps its own identity.

**Rope profile.** Between adjacent rope sockets the rope is a catenary set by a horizontal tension component and
a mass per metre from the rope table; the loaded side may carry an added distributed load. Publish the
parameters, not sampled points. Check ground clearance of the lowest carrier along every span and report
violations instead of hiding them.

**Pistes.** A piste mapped as an area keeps its polygon. A piste mapped as a line becomes a corridor whose width
is mapped if tagged, else a prior by difficulty and grooming; later, a width observed from the gap in tree cover
replaces the prior. Corridors become ground requests (`grade`, `clear`). Lift lines get a `clear` corridor too:
lifts cut swathes through forest and that reads from far away.

**Equipment along pistes.** Mapped snow guns are placed where mapped. Where a piste is tagged as having
snowmaking but has no mapped guns, guns and hydrants are placed along one edge at a prior spacing, alternating
fan guns and lances by region and era. Markers go along piste edges at a regional spacing, numbered downhill in
France. Nets go on the downhill side of traverses above steep ground, at lift-line crossings and around tower
bases in pistes. Signs go at piste starts and junctions. Each placement has an identity derived from its owner
and an ordinal, and a basis.

**Supporting facilities.** Sized from the resort's lift count and snowmaking length, placed at mapped buildings
of the right kind where they exist, otherwise near the main base station and at drive stations
(`PLAN.md`, "Supporting facilities").

## 4. Realization

Output is one `swside.ski-scene/1` document per request (`contracts/CONVENTIONS.md`, section 5).

- Towers and terminals are class B assemblies: the recipe names the parts and the stretch (shaft height, head
  width for the line gauge, sheave count), and the assembly's rope sockets are computed, not looked up.
- Rope spans join consecutive rope sockets on each side, around the terminals' bullwheels.
- Carriers are one mover per lift: position along the closed rope path = phase + speed × time, modulo the path
  length, for carrier k at k × spacing. On detachable lifts the carrier leaves the rope in the terminals and
  follows the terminal's contour at a lower speed; the path description carries both. A carrier hangs plumb from
  its grip and may swing by a declared bounded amount. Reversible tramways run a timetable function instead.
  Operating intervals are inputs; outside them carriers are parked (on the line for fixed grips, in the garage
  for gondolas with storage).
- The scene's cost is reported: instance counts by prototype, span count, mover count, bytes.

## 5. Checks

1. Schema validity of pages and scenes; byte-identical output on a second run and with input arrays shuffled
   before canonical sorting.
2. Every tower base on the terrain within the contact tolerance; no rope below ground; carrier clearance.
3. Rope tangents continuous across each sheave train within tolerance.
4. Counts against the source: lifts in, lifts out, omitted with reasons.
5. Inferred against mapped: grip rule scored on France's registry; tower rule scored on mapped pylons;
   carrier counts against capacity where both are mapped.
6. Pictures: a top view over the terrain, a view along each lift, a view from across the valley. Looked at.

## 6. Efficiency

The index is small (about 33,500 lifts and 234,000 runs worldwide). A large resort is a few hundred tower
instances, a few thousand carriers and a few thousand small objects, all instances of a few dozen prototypes;
the cost is dominated by instancing and by thin geometry seen from far away, which is why coverage stand-ins
matter more than triangle counts. Measure page cut, completion and realization times on the six pilots and
report them; do not optimise before measuring.
