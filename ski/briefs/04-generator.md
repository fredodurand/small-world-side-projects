# S4: the on-demand generator

Lane S4. You own `ski/generator/` and `ski/status/s4.md`. Branch `ski/s4-generator`. Start when lane S1's page
schema and fixtures and lane S0's line kit are on `main`. Read `/CLAUDE.md`, `/contracts/CONVENTIONS.md`,
`ski/PLAN.md`, `ski/DESIGN.md` (all of it: it is your specification), `ski/DATA-SOURCES.md` section 4 and the
status files of S0 and S1 first.

`ski/data/` and `ski/kit/` are read-only to you. If the page format or a socket contract is wrong for you, write
the request in your status file; do not patch another lane's code.

## What to build

A Python reference implementation of `DESIGN.md` sections 3 to 5, written so that it can be ported to C++
function by function: pure functions over plain records, no hidden state, integer coordinates in, a documented
local frame, every parameter in one table.

1. `terrain.py`: a height sampler over a window, with the source and its expected error named in every result.
   Use the finest source that `tools/cloud/ENVIRONMENT-REPORT.md` says is reachable; fall back to the 30 m
   global model and say so.
2. `complete.py`: the completion rules, each a function with named parameters, a default and the basis it
   produces. `parameters.md` is generated from the code.
3. `realize.py`: `swside.ski-scene/1` with its JSON Schema, including movers as pure functions of time.
4. `preview.py`: a GLB of a scene from the kit's entries, with rope spans as thin tubes for the picture only,
   carriers at a chosen time, and renders through the kit's `render.py`.
5. `score.py`: the measurements of `DESIGN.md` section 5: the grip rule on France's registry, the tower rule on
   lifts with mapped pylons, carrier counts where capacity is mapped.

## Milestones, in order

- **M3, one lift end to end:** the chairlift at Bousquet from S1's fixture: towers on the ground, rope spans,
  chairs moving (render two times a few seconds apart and check the chairs moved by speed × time), every
  assumption listed with its basis.
- **Tower rule, measured:** on every pilot lift with complete mapped pylons, run the rule blind; report count
  ratio and tower-to-tower distances. Then tune parameters on half the lifts and report on the other half.
- **Grip rule, measured:** fit on France's registry classes, report the confusion table on held-out lifts.
- **M4, six pilots:** the same code and parameters at all six places; a coverage report each; the pictures of
  `DESIGN.md` section 5, looked at; times for page cut, completion and realization.
- **Pistes and equipment:** corridors as ground requests, then markers, nets, signs and snow guns from lane S3's
  kit when it is merged; until then emit the placements with the prototype left as a typed placeholder.

## Checks

Those of `DESIGN.md` section 5, as tests. In addition: shuffle the page's arrays and get byte-identical output;
cut two overlapping windows and get identical records for the lifts they share.

## Done

`pytest ski/generator` passes; M3 and M4 pictures are described as seen; both measured rules have numbers on
held-out data; `ski/status/s4.md` lists every rule whose default is still an unconfirmed estimate; a pull
request is open.

## Not in this lane

New assets, changes to the index, a C++ port, any per-place tuning.
