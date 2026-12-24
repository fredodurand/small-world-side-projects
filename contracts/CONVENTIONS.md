# Conventions outputs must meet

Written 24 December 2026 as a summary of the main project's conventions for content providers and for its library
of outdoor objects. It is the authority inside this repository. It is a summary: where it is silent, choose the
simplest thing that keeps the rules of `CLAUDE.md`, write the choice down in your lane's README under "Open
conventions", and carry on. Schema names here use the prefix `swside.` so that nothing claims a main-project schema
before integration.

## 1. How the main project consumes content

The viewer asks a provider what occupies a region at a time, takes a cheap complete answer first, and requests
refinements as the camera needs them. Consequences for everything built here:

- **Coarse first.** Every object and every group has a cheap complete stand-in and measurable refinements, with a
  geometric error in metres for each level. No hard distance switches in the data.
- **Stable identity.** Every object has a public identity that survives a change of level, tile or generator
  version: `<namespace>:<kind>/<id>`, for example `osm:way/123456`. A generated object with no source identity
  derives one from its owner and a deterministic ordinal, for example `osm:way/123456#tower/7`. Never use a hash
  of floating-point positions as an identity.
- **Three different keys.** Identity (what it is), revision (which inputs and which generator version made these
  bytes) and storage address (sha256) are separate fields.
- **Order independence.** The same inputs give the same scene whatever the order of requests or completions, and a
  page is computed from sources only, never from a neighbouring generated page.
- **Motion is declared.** Anything that moves publishes how: a pose as a pure function of simulation time
  (seconds), valid over a stated interval, so the viewer can evaluate the previous and the current pose. Static
  things say they are static.
- **Thin things.** Cables, lattice members, nets and fences are narrower than a pixel long before they stop
  mattering visually. A thin object's coarse levels carry a covered fraction (how much of its silhouette quad the
  material hides), and for a wire an effective radius, not merely fewer triangles. Coverage depends on the view
  direction; record the law used.
- **Lights.** A lamp is a fixture with a stable id, a mount node, lumens, colour temperature and a state channel,
  listed beside the asset. A hidden lamp may still light a wall, so lights are listed independently of geometry
  levels.

## 2. Graded evidence

Every attribute of every record carries a basis.

| Basis | Meaning |
|---|---|
| `observed` | Measured from imagery, a point cloud or a survey |
| `mapped` | A tag or geometry of a map source, or a field of an official registry |
| `inferred` | Derived by a documented rule from other records |
| `prior` | A regional default with no local evidence |

A higher basis wins for the same attribute of the same object. Bases stay in the output so that reports can count
them. Two sources never share a namespace, and a link between two namespaces (a registry row and a map way) is an
explicit crosswalk record with its own basis, never a silent position match.

## 3. Asset library

### Identifiers

| Thing | Form | Example |
|---|---|---|
| Category | one word | `lift` |
| Type | `<category>.<name>`, lower snake case | `lift.line_tower` |
| Family | `<type>/<slug>` | `lift.line_tower/tubular-t-head` |
| Design | slug, unique in its family; a preset of correlated parameters | `quad-12m-8sheave` |
| Variant | `v0`, `v1`, …: seeded differences that real units of one design show (colour scheme, wear, small options) | |
| Entry | `se1-<16 hex>`, a content hash over the entry's defining fields | |
| Region | `pooled`, an ISO country code, or `<country>-<area>` | `fr`, `us`, `us-new-england` |

### Realization classes

| Class | Emitted | Ski examples |
|---|---|---|
| A | one prototype with its level ladder, instanced as is | chair, snow gun, marker pole |
| B | assembly recipe: prototypes on named sockets, with stretch | line tower (shaft + head + sheave trains), terminal |
| C | linear run: posts and panels tiled along a polyline | safety net, snow fence, rope line |
| D | flush surface item | hydrant pit cover |
| E | 2D face content in an atlas | trail signs, tower numbers |
| F | span between two sockets, drawn by the runtime | haul rope, communication cable |

Cables are never baked into an asset. The runtime draws each span between sockets from a small record (section 5).

### Frame

Metres, **+z up, origin at the centre of ground contact, z = 0 at finished grade.** For anything on a lift line,
**+x points along the line in the uphill direction and +y to the left** when looking uphill. For a free-standing
object with a front, the front faces −y. GLB files are written in glTF's own convention (+Y up) and the entry's
`frame` block states the mapping in words.

### Mount and ground contact

Mount class: `footing` (the base continues below grade by a stated bury depth, so sloped ground leaves no gap),
`rests` (sits on the surface), `wall`, `hung` (hangs from a socket: a chair from its grip), `flush`.
Each entry states `ground.mount`, `ground.bury_m` and `ground.slope` (`vertical`: stays plumb on a slope;
`follow`: tilts with the ground). A support that stands on four legs or a wide base must stay in contact across
its base on a stated maximum cross slope, through unequal extensions or deep enough foundations. A check at every
published level verifies that nothing floats and nothing needed is buried.

### Sockets

A socket is a named frame in the prototype frame: `id`, `kind`, `position_m`, a `z` direction (the way a mounted
part extends) and an `x` direction. An assembly publishes sockets under the names of section 4 for the whole
support, whatever its parts call their own. Sockets are data in the entry and also empty nodes in the GLB with
the same names.

### Levels of detail

`F0` (full, no triangle cap) to `F5` (cheapest complete stand-in). Neighbouring published levels differ by at
least 2× in triangles, 2–4× as the target, and the published subset is chosen automatically. Every level keeps
the F0 extent. A coarse level never has loose floating parts: when small parts are dropped, any part that alone
holds two kept parts together stays. Thin or tapering objects draw their own stand-ins at F4 and F5 (a hull or a
box is a poor stand-in for a tower); lattice and mesh objects use covered-fraction cards. Costs are reported in
triangles, bytes and material count for every level.

### Moving parts and states

Every moving part is its own rigid node with a declared joint: parent, pivot, axis, limits (`joints`). A runtime
drives named channels in 0..1 (`states`): `pose` (a bubble or safety bar from open to closed), `emissive`,
`visibility` (carriers stored in a garage at night).

### Dimension sheet

Every dimension that matters to the silhouette has a row: `key`, `value`, `tol`, `basis` (`standard`, `drawing`,
`manufacturer`, `photo`, `estimate`), `source`, `note`. The built F0 mesh is measured against the sheet and the
entry records the result. A dimension taken from general knowledge is `estimate` and says so; do not present an
estimate as a standard. Standards may be cited by number; their text is not copied.

### Family card and entry

A family card (`swside.asset-family/1`) describes a family: id, type, name, class, mount, generator
(`path:function`), generator version, regions, era (`from`, `to` years), dimension sheet, palette (linear RGB,
roughness, metallic per named finish), designs with their parameters, and status.

An entry (`swside.asset-entry/1`) describes one built prototype: id, type, family, design, part (its role in an
assembly, or null), variant, class, mount, regions, `dims_m` (width x, depth y, height z above grade), `extent_m`
(min and max of the F0 box, buried part included), `frame`, `ground`, `sockets`, `states`, `joints`,
`emitter_mounts` (id, position, direction, lumens, colour temperature, kind), `collision` (box, hull or boxes),
`materials`, `lods` (per published level: file name, sha256, bytes, triangles, materials, geometric error in
metres), `ladder` (published levels and step ratios), `sheet_check`, `qualification` (each gate with pass or
fail and its numbers) and `provenance` (generator, version, seed, parameters, tool versions).

Write both schemas as JSON Schema in the kit lane and validate every card and entry in tests.

### Materials

A small shared table of named finishes (galvanized steel new and weathered, painted steel, aluminium, clear and
tinted polycarbonate, rubber, concrete, seat padding, safety-net polymer, high-visibility orange). Base colours and
roughness values are uncalibrated estimates unless a row says otherwise; say so in the table.

## 4. Socket names on a lift line

Sides are named for the direction of travel on that side: `up` carries loaded carriers uphill, `down` returns
them. On a lift that loads at both ends both sides are still named by travel direction.

| Socket | On | Meaning |
|---|---|---|
| `rope_up_in`, `rope_up_out` | tower, terminal | Points where the haul rope meets and leaves the sheave train on the uphill-travel side, tangent along socket x |
| `rope_down_in`, `rope_down_out` | tower, terminal | The same on the return side |
| `track_<side>_<n>` | tower, terminal | Fixed track ropes of a tramway or a two- or three-rope gondola |
| `comm_<n>` | tower, terminal | Communication and safety cable attachment |
| `grip` | carrier | Where the carrier attaches to the rope; the carrier hangs from here and swings about socket x |
| `seat_<n>`, `stand_<n>` | carrier | Passenger positions |
| `load`, `unload` | terminal | Centre of the loading and unloading zones on the ground |
| `bullwheel` | terminal | Axis of the end wheel (socket z along the axis) |
| `light_<n>` | any | Lamp mounts |
| `sign_<n>` | any | Face slots for tower numbers and signs (class E content) |

## 5. Generated scene records

A generator emits, for the region asked for, a `swside.ski-scene/1` document with:

- `instances`: prototype entry id, public identity, transform (translation in metres in a stated local frame,
  rotation as a unit quaternion, optional stretch parameters for class B parts), basis.
- `spans`: for every rope segment, the two sockets it joins (instance identity + socket name), rope diameter,
  and the sag model's parameters (horizontal tension component, mass per metre), so the runtime can draw the
  catenary itself. Publish the effective radius used for coverage at a distance.
- `movers`: for each lift, a pure function of time: rope speed, carrier spacing, phase, the path (the ordered
  spans and terminal contours), operating intervals, and the carrier prototype. The pose of carrier k at time t
  follows from these alone.
- `ground`: corridor polygons with a requested treatment (`grade`: smooth across the corridor with a stated
  blend width; `clear`: remove trees and rocks; `pad`: flatten to a target height with a blend width), each with
  identity, revision and basis. These are requests to the terrain and vegetation systems, not edits.
- `coverage`: what was asked, what was produced, what was omitted and why, counted.

The local frame is stated in the document: an origin as integer latitude and longitude in units of 1e-7 degree
plus an ellipsoidal height in millimetres, with axes east, north, up. All input coordinates are integers in
1e-7 degree; decimals from sources stay strings until parsed by one documented parser.

## 6. Qualification gates for an asset

An entry is `qualified` when all of these pass and their numbers are recorded: schema valid; rebuild is
byte-identical; dimension sheet within tolerance; ground contact at every level; no loose parts at any level;
ladder steps at least 2×; sockets present as data and as nodes, with rope tangents within 1° of the stated
direction; watertight or declared-open shells; no degenerate triangles; material names all in the shared table;
renders made from at least four directions plus one at grazing distance for the coarsest level, and looked at.
