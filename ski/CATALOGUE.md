# Ski resorts: equipment catalogue

The want-list of asset types, in the order the generator needs them. Identifiers, classes, frames, sockets and
levels follow `contracts/CONVENTIONS.md`. Counts are operating lifts on 24 December 2026 (`DATA-SOURCES.md`) and
say what is worth building first.

**What is installed.** France: about 1,700 surface lifts, 860 chairlifts (the registry splits them almost evenly
between fixed and detachable grips), 390 carpets, 200 gondolas, 60 tramways. United States: about 2,000
chairlifts, 650 carpets, 400 rope tows, 110 T-bars, 110 gondolas.

All dimensions below are **starting estimates from general knowledge**, to be confirmed or corrected in each
family's dimension sheet. Record the basis honestly; an unconfirmed number stays `estimate`.

## Requirements for every family

- Sockets by role, named as in the conventions, section 4. A tower or terminal assembly publishes the rope
  sockets for the whole support.
- Height, sheave count and line gauge are parameters, not separate models.
- Stand plumb on sloped ground with a footing deep enough for the stated cross slope.
- A readable far silhouette: towers and terminals are seen from kilometres away; lattice members and nets need
  covered-fraction stand-ins.
- Moving parts are separate nodes with joints: sheaves and bullwheels (rotation), bubbles and safety bars (pose),
  cabin doors, fan-gun heads (pan and tilt).
- Lamp mounts where real equipment has them (terminals, night-skiing poles, groomers).
- Generic designs by era and region. No brand, logo, operator or resort name anywhere.

## 1. Line supports — lane S0 (first four rows), then S2

| Type | Families and designs | Class | Notes |
|---|---|---|---|
| `lift.line_tower` | Tubular shaft with T head; heights 4–25 m; optional lean | B | The common modern tower everywhere. Shaft about 0.5–0.9 m across, tapering or constant; ladder, work platforms on the head, lifting frame above the head, number plate, concrete footing |
| `lift.sheave_train` | Support (rope on top), hold-down (rope beneath), combination; 2 to 16 sheaves per side on rocker beams | A, parametric | Sheave about 0.4–0.55 m across. Rope catcher, derail sensor bar. Publishes the rope in and out sockets with tangents |
| `lift.line_tower` | Lattice tower with T or portal head | B | Older lifts in both countries, and tall towers. Needs covered-fraction levels |
| `lift.line_tower` | Portal and single-mast towers for surface lifts; 5–8 m | B | Narrow line gauge (about 2–3 m); low rope |
| `lift.tram_tower` | Tall lattice or tubular tramway and two- or three-rope gondola tower with saddles for track ropes; 20–80 m | B | Few per line, very visible |
| `lift.tower_fittings` | Tower padding, number plates, wind gauge, lightning rod, warning marker | A, E | Padding in the piste where a tower stands in one |

## 2. Carriers — lanes S0 (fixed chairs), S2, S5 (sculpted cabin shells)

| Type | Families and designs | Class | Notes |
|---|---|---|---|
| `lift.chair_fixed` | 2, 3 and 4 seats; centre-pole and side-bail hangers; with and without safety bar and footrests | A, hung | Slatted or padded seats by era. Fixed clamp grip |
| `lift.chair_detachable` | 4, 6 and 8 seats; with and without bubble; padded, some heated | A, hung | Bubble and bar are pose channels. Detachable grip with its running wheels |
| `lift.cabin_gondola` | 4, 6, 8 and 10 people; older egg-shaped and modern glazed forms; ski racks outside | A, hung | Doors as joints. Shell is a candidate for sculpting (S5) on a code-made frame with exact grip and door positions |
| `lift.cabin_tram` | Reversible tramway cabins for 30 to 200 people, with carriage and hanger; three-rope gondola cabins with carriage | A, hung | Carriage runs on track rope sockets |
| `lift.surface_carrier` | T-bar with spring box; platter on telescopic pole (France's detachable button lift) and on a retracting cord; J-bar | A, hung | Shown both stowed and extended (pose channel) |
| `lift.rope_tow` | Handle tows and bare-rope tows with low return pulleys | F with A handles | Often at beginner areas |
| `lift.carpet` | Conveyor belt in segments, with and without a clear tunnel gallery | C | 387 in France, 649 in the US: common and simple |

## 3. Stations — lane S2

| Type | Families and designs | Class | Notes |
|---|---|---|---|
| `lift.terminal_fixed` | Drive and return terminals for fixed-grip chairs: bullwheel on a mast or frame, motor housing, tension carriage or counterweight | B | Bullwheel as wide as the line gauge |
| `lift.terminal_detachable` | Long covered terminals for detachable chairs and gondolas; three eras of shell shape | B | About 20–30 m long. Inside: deceleration and acceleration rails. Shell is a sculpting candidate (S5) |
| `lift.station_building` | Gondola and tramway stations with platforms, cabin storage garage beside or under the station | B, with the buildings recipe | Footprints come from the map where mapped |
| `lift.terminal_surface` | Drive and return stations for surface lifts; France's detachable-pole storage rack station | B | |
| `lift.hut` | Operator hut, top-station hut, ticket check gates, queue rails | A, C | |

## 4. Resort equipment — lane S3

| Type | Families and designs | Class | Notes |
|---|---|---|---|
| `snow.gun_fan` | Fan gun on a wheeled carriage, on a tower, on a swing arm | A | Pan and tilt joints. Body is a sculpting candidate |
| `snow.gun_lance` | Lance gun on a tall pole, 6–10 m | A | Thin: needs coverage levels |
| `snow.hydrant` | Hydrant pit with cover, above-ground hydrant with power pedestal | A, D | Along snowmaking pistes |
| `snow.plant` | Pump house, compressor building, cooling towers, reservoir outlet works | B, buildings recipe | Supporting facilities; reservoirs themselves are a ground request |
| `piste.marker` | France: poles in the piste colour, numbered downhill, with a disc; right-edge poles with an orange top. US: bamboo and fibreglass poles, discs | A, E | Regional sign systems differ: build both |
| `piste.sign` | Trail name and difficulty signs (France: green, blue, red, black; US: green circle, blue square, black diamond, double diamond), junction boards, slow zones, closures, map boards | A, E | Public symbol systems only |
| `piste.net` | Safety net runs on poles (two heights), catch fences for racing, rope lines with flags, snow fences | C | Thin: covered-fraction levels |
| `piste.pad` | Padding around towers, poles and hydrants | A | |
| `piste.light` | Night-skiing light poles | A | Lamp fixtures with lumens |
| `piste.park` | Terrain-park rails and boxes; jumps and pipes are ground requests | A | |
| `resort.groomer` | Snow groomer with blade and tiller; winch version | Vehicle | Articulated; body is a sculpting candidate |
| `resort.snowmobile` | Patrol snowmobile with sled | Vehicle | |
| `resort.avalanche` | Fixed gas exploders, snow nets and rakes on slopes, deflection walls | A, C | Mostly France's high resorts |
| `resort.service` | Patrol hut, first-aid post, groomer garage, lift maintenance workshop, fuel point, transformer kiosk, ticket office, ski racks | B, buildings recipe | Supporting facilities, scaled to the resort |

## 5. Shared

- **Cables** are class F spans, not assets: haul rope 32–54 mm, track ropes 45–75 mm, communication cable.
  The kit publishes a small table of rope types (diameter, mass per metre, a default tension rule).
- **Materials**: one shared table (conventions, section 3).
- **Sign faces**: one atlas pipeline (class E) for tower numbers, piste discs and trail signs, with text as a
  parameter.

## Build order

1. S0: tubular tower, sheave trains, fixed chairs for 2 and 4, fixed-grip terminal pair. Enough for the first
   chairlift.
2. S2: detachable chairs and terminals, gondola cabins on code-made frames, surface-lift towers and carriers.
   These cover most lifts in both countries.
3. S3: markers, signs, nets, snow guns, huts and service buildings, in that order.
4. Later: lattice towers, tramways, funiculars, three-rope gondolas, rope tows, avalanche works.
