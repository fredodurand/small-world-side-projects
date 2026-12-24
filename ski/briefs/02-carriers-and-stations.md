# S2: carriers and stations

Lane S2. You own `ski/kit/carriers/`, `ski/kit/stations/` and `ski/status/s2.md`. Branch
`ski/s2-carriers-stations`. Start only when lane S0's kit core is merged to `main`. Read `/CLAUDE.md`,
`/contracts/CONVENTIONS.md`, `ski/CATALOGUE.md` (sections 1–3), `ski/kit/core/README.md` and
`tools/cloud/ENVIRONMENT-REPORT.md` first.

`ski/kit/core/` and `ski/kit/line/` belong to S0: read-only. If the core lacks something, write the request in
your status file and work around it inside your own folders.

## What to build, in this order

Most lifts in both countries are covered by the first four rows.

| Family | Must work |
|---|---|
| `lift.chair_detachable/…` | 4, 6 and 8 seats; bubble as a pose channel (open to closed) and as an option; safety bar with footrests; detachable grip with running wheels; two eras |
| `lift.terminal_detachable/…` | Covered terminal about 20–30 m long, drive and return variants, two eras of shell; inside, the slow contour the carriers follow, published as a polyline in the entry (`extra.contour_m`) so the generator can move carriers through it; rope sockets; `load` and `unload` |
| `lift.line_tower/surface-portal` and `/surface-mast` | Surface-lift towers 5–8 m, narrow gauge |
| `lift.surface_carrier/…` | T-bar with spring box; platter on a telescopic pole (stowed and extended as a pose channel); platter on a cord; and the matching simple drive and return stations (`lift.terminal_surface/…`) |
| `lift.cabin_gondola/…` | 8 and 10 people on a code-made frame: floor, hanger, grip, door openings and door joints exact. A plain code-made shell now; lane S5 may replace the shell later, so keep the shell a separate part with a documented mounting frame |
| `lift.carpet/…` | Belt in segments as a class C run, with and without a clear gallery |
| `lift.hut/…` | Operator hut, ticket gates, queue rails |

Use sub-agents for independent families, one owner per source file.

## Checks

Every family: card, dimension sheet with honest bases, designs over the parameter range, variants, all levels,
entries, qualification, a render board that you look at. One assembly test per lift class (detachable chair,
platter lift, gondola): terminals and three towers on a sloped line with carriers, sockets checked numerically,
four pictures.

## Done

`pytest ski/kit` passes; boards and assembly pictures are described as seen in `ski/status/s2.md`; binaries
stored as `tools/cloud/STORAGE.md` says, with hashes in the status file; a pull request is open.

## Not in this lane

Lattice and tramway towers, tramway cabins, funiculars, resort equipment, map data, the generator.
