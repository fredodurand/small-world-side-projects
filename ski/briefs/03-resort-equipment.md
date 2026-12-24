# S3: resort equipment

Lane S3. You own `ski/kit/resort/` and `ski/status/s3.md`. Branch `ski/s3-resort-equipment`. Start only when
lane S0's kit core is merged to `main`. Read `/CLAUDE.md`, `/contracts/CONVENTIONS.md`, `ski/CATALOGUE.md`
(section 4), `ski/kit/core/README.md` and `tools/cloud/ENVIRONMENT-REPORT.md` first.

`ski/kit/core/` belongs to S0: read-only. Requests go in your status file.

## What to build, in this order

| Family | Must work |
|---|---|
| `piste.marker/fr-…` and `/us-…` | Edge poles by region: France's poles in the piste colour with a numbered disc and the orange-topped right-edge pole; US bamboo and fibreglass poles with discs. Colour and number are parameters |
| `piste.sign/…` | Difficulty and name signs for both regional symbol systems, junction boards, slow-zone and closure signs, a map board frame. Sign faces are class E content from one atlas pipeline with text as a parameter; public symbol systems only, no resort names or logos |
| `piste.net/…` | Safety net runs on poles as a class C run along a polyline over uneven ground, two heights; rope line with flags; snow fence. Coarse levels as covered-fraction cards with the fraction measured from the fine mesh |
| `piste.pad/…` | Padding for towers and poles, sized from the wrapped object's diameter |
| `snow.gun_lance/…` | Lance on a 6–10 m pole with hydrant and power pedestal |
| `snow.gun_fan/…` | Fan gun on a wheeled carriage and on a tower, pan and tilt joints. A plain code-made body now; lane S5 may replace the body later |
| `snow.hydrant/…` | Pit cover (class D) and above-ground hydrant |
| `piste.light/…` | Night-skiing pole with lamp fixtures (lumens and colour temperature in the entry) |
| `resort.service/…` | Small buildings as parametric boxes with pitched roofs and doors: patrol hut, first-aid post, pump house, transformer kiosk, ticket office. Groomer garage and lift workshop as larger sheds. These are stand-ins for a buildings system; keep footprint and height as parameters |
| `piste.park/…` | Terrain-park rails and boxes |

Use sub-agents for independent families, one owner per source file.

## Checks

Every family: card, dimension sheet with honest bases, designs, variants, all levels, entries, qualification, a
render board that you look at. For nets and fences: the covered fraction of the card levels against the fine
mesh from square-on and from 60° off, with the numbers in the status file. A run test: a net and a line of
markers along a curved, sloped polyline, checked for ground contact at every post.

## Done

`pytest ski/kit` passes; boards are described as seen in `ski/status/s3.md`; binaries stored as
`tools/cloud/STORAGE.md` says; a pull request is open.

## Not in this lane

Groomers and snowmobiles (vehicles come later), avalanche works, lift equipment, map data, the generator.
