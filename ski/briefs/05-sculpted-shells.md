# S5: sculpted shells

Lane S5. You own `ski/kit/shells/` and `ski/status/s5.md`. Branch `ski/s5-sculpted-shells`. Start when lane S2's
gondola cabin frame and lane S3's fan-gun body are on `main`, and only if `api.meshy.ai` answers with the
environment's network secret (one authenticated request; a 401 or a block ends the lane with a note in
`tools/cloud/BLOCKED.md`).

Read `/CLAUDE.md`, `/contracts/CONVENTIONS.md`, `ski/CATALOGUE.md` and the status files of S2 and S3 first.
**Read the service's current API documentation and changelog before writing any call**; it changes often and
remembered parameter names are not to be trusted.

## Purpose

A few shapes gain from sculpted detail that code does not give cheaply: gondola cabin shells, detachable
terminal shells, fan-gun bodies, later a groomer body. Everything structural stays code-made. At most one
sculpted part per object.

## Method

1. For each target, write a text description of a generic design for a stated era: no brand, no logo, no
   lettering. Generate the image-to-3D model from a neutral reference image you make yourself (a render of the
   code-made stand-in from three-quarter view is a good start), not from a photograph.
2. Clean with general mesh tools kept in `ski/kit/shells/tools/` and usable on any mesh: scale and align to the
   code-made frame's mounting frame, remove floating pieces, close or declare openings, separate glazing into
   its own material, make the level ladder, bake textures down to what the levels need.
3. Mount the shell on the code-made frame; doors, grips, sockets and joints stay those of the frame.
4. Qualify the combined asset with the kit's gates and compare its board against the plain version. Keep the
   sculpted shell only where it is clearly better at walking distance and no worse from far away; otherwise
   keep the plain one and say why.

## Done

For each target: both boards side by side, a verdict, the entry with the generation's provenance (service,
model version, prompt, seed if the service gives one, date), hashes in the status file, and the number of
generations spent. A pull request is open.

## Not in this lane

Structural parts, sockets, anything that must be parametric.
