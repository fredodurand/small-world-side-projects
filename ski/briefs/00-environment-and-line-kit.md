# S0: environment report and line kit

Lane S0. You own `tools/cloud/`, `ski/kit/core/`, `ski/kit/line/` and `ski/status/s0.md`. Branch
`ski/s0-line-kit`. Read `/CLAUDE.md`, `/contracts/CONVENTIONS.md`, `ski/PLAN.md` and `ski/CATALOGUE.md` first.

You are the first session in this repository. Two later lanes build on your kit core, and every lane relies on
your environment report, so correctness and plain reporting matter more than breadth.

## Part A: what this machine can do (do this first; aim for under an hour)

Write `tools/cloud/ENVIRONMENT-REPORT.md` from measurements, not from `ENVIRONMENT.md`.

1. **Machine.** OS, CPU count, memory, free disk, Python and compiler versions, whether any GPU is visible.
2. **Hosts.** For every host in `tools/cloud/ENVIRONMENT.md`, plus `copernicus-dem-30m.s3.amazonaws.com` and
   `prd-tnm.s3.amazonaws.com`, make one small request and record reachable or blocked with the status code. Do
   not download large files. Blocked is a finding, not a failure: list those hosts in `BLOCKED.md`.
3. **Setup script.** Run `tools/cloud/setup.sh`, fix what fails, keep it short and idempotent, record its time.
4. **Rendering without a GPU.** Find one path that turns a GLB into a lit picture on this machine and measure
   seconds per 1280×720 picture. Try in this order and stop at the first that works well: Blender as a Python
   package or a downloaded build with the CPU path tracer at a low sample count; an offscreen software
   rasterizer. Write the working recipe as `ski/kit/core/render.py` with one function other lanes call. If
   nothing works, say so plainly: the asset gates then run without pictures and that is reported as a gap.
5. **Storing binaries.** Git holds no binaries. Test, in this order, and adopt the first that works end to end
   (store a 1 MB test file, fetch it back in a fresh directory, compare sha256): assets attached to a GitHub
   release of this repository through the preinstalled GitHub command line; Git LFS. Write the result and the
   exact store and fetch commands to `tools/cloud/STORAGE.md`, and a small script
   `tools/cloud/store.py` (`put <file>` prints the sha256 and where it went; `get <sha256> <dest>`). If neither
   works, say so, keep binaries in the session, and record hashes and sizes so a rebuild can be compared.

Commit and push Part A before starting Part B.

## Part B: kit core and the line kit

### Kit core (`ski/kit/core/`)

A small Python library, numpy-based, that builds meshes in code and writes them out. Prefer plain mesh
construction (sweeps, lathes, boxes, tubes, plates with bolt circles, booleans avoided) over a modelling
application, so that it is fast, deterministic and testable on this machine. Blender, if available, is for
pictures only.

- `Asset`: named parts with triangles, a material name per part, a detail rank per part (so coarse levels drop
  small parts), sockets, joints, states, emitter mounts, ground declaration, dimension measurements.
- Level ladder `F0`…`F5` by the rules of the conventions: drop small parts by rank but keep any part that alone
  joins two kept parts; reduce segment counts; generator-drawn stand-ins at `F4` and `F5`; steps of at least 2×;
  the published subset chosen automatically; every level keeps the `F0` extent.
- GLB writer with sockets as named empty nodes, moving parts as separate nodes, and byte-identical output for
  identical input.
- Family card and entry writers and their JSON Schemas (`swside.asset-family/1`, `swside.asset-entry/1`).
- `qualify.py`: the gates of the conventions, section 6, each producing numbers, and a board picture per family
  through `render.py`.
- `materials.json`: the shared finishes.
- `ropes.json`: rope types (diameter, mass per metre) for the generator; estimates, marked as such.

Keep the public surface small and documented in `ski/kit/core/README.md`: lanes S2 and S3 will write families
against it without reading its internals.

### Line kit (`ski/kit/line/`)

The families needed for one fixed-grip chairlift (`ski/CATALOGUE.md`, sections 1–3, first rows):

| Family | Parameters that must work |
|---|---|
| `lift.sheave_train/rocker` | kind: support, hold-down, combination; 2 to 16 sheaves; rope diameter; publishes rope in and out sockets with tangents |
| `lift.line_tower/tubular-t-head` | shaft height 4–25 m, line gauge 3.6–6.4 m, sheave trains per side as parameters, lean 0–12°, ladder, head platforms, lifting frame, number plate slot, footing with bury depth for a stated cross slope |
| `lift.chair_fixed/bail-2` and `/bail-4` | 2 and 4 seats, safety bar as a pose channel, `grip` and `seat_<n>` sockets, hangs plumb |
| `lift.terminal_fixed/mast-bullwheel` | drive and return variants: bullwheel as wide as the line gauge on its mast or frame, motor housing on the drive, tension carriage on the return, rope sockets, `load` and `unload` ground sockets, operator hut |

For each: a family card with a dimension sheet (every number with its basis; estimates stay estimates), at least
three designs covering the parameter range, two variants, all levels, entries, qualification, a render board.
Then **look at the boards** and fix what looks wrong: floating parts, a ladder through a platform, a chair whose
bail misses the grip, a tower that reads as a bare pole from far away.

One assembly test proves the sockets: place two terminals and three towers on a straight sloped line in code,
join the rope sockets with straight segments, hang chairs at a spacing, write a preview GLB, render it from four
directions, and check numerically that consecutive rope sockets line up within tolerance.

## Done

- Part A files exist and are measured.
- `pytest ski/kit` passes; every entry is `qualified` or its failing gate is listed in `ski/status/s0.md`.
- The assembly test's pictures are described in the status file as you actually see them.
- `ski/kit/core/README.md` tells S2 and S3 how to add a family in under a page.
- A pull request from `ski/s0-line-kit` to `main` is open, with the status file as its description.

## Not in this lane

Map data, the generator, detachable equipment, cabins, resort equipment, the image-to-3D service.
