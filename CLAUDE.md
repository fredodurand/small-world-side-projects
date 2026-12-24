# Side projects for SmallWorld: rules for every session

This repository is **public** and self-contained. The main project (SmallWorld, a 3D explorer that streams worlds on
demand in a C++20 / D3D12 viewer on Windows) is private and cannot be reached from here. What its integrators need
from us is written in `contracts/CONVENTIONS.md`. When a brief and that file disagree, stop and say so in your
report; do not guess.

You are one of several sessions working in parallel. Read, in this order: this file, `contracts/CONVENTIONS.md`,
the project's `PLAN.md`, then your brief.

## Standing rules

1. **Determinism.** Every generator is reproducible from its inputs and seed. Randomness comes from seeded code,
   never from wall-clock time, dictionary order, thread order or an LLM. A rebuild gives the same bytes; test it.
2. **Units.** Lengths are metres, angles degrees in data files and radians in code, time seconds. Light is in
   physical units (lumens, kelvin). Colours are linear RGB. No display gains in data.
3. **No hidden assumptions about the world.** A lift model must not assume snow, daylight or a season. Snow cover,
   operating hours and lighting are inputs.
4. **No arbitrary caps.** No magic maxima in code. A limit comes from a measured budget, and anything left out is
   counted and reported with its reason.
5. **Ground contact.** Every placed model declares how it meets the ground and passes a contact check at every
   published level of detail.
6. **No binaries in git.** Meshes, images, downloads and extracts stay out of the repository (`.gitignore`). Git
   holds code, schemas, small fixtures (under a `fixtures/` folder, below 200 kB each) and inventories that list
   every binary with its sha256 and byte count. Where binaries are stored is written in
   `tools/cloud/STORAGE.md`; until that file exists, keep them in the session and record their hashes.
7. **Evidence, not opinion.** A piece of work is done when its tests pass, its check report is written and its
   pictures have been looked at. Open every render you make before you describe it. Numbers alone have missed
   visible defects on this project before.
8. **Graded evidence.** Every attribute in generated data carries a basis: `observed`, `mapped`, `inferred` or
   `prior` (`contracts/CONVENTIONS.md`, section 2). A higher basis wins over a lower one.
9. **Streams on demand.** Nothing is prepared per resort. A preparation step is allowed only when it covers a
   whole country or the planet (an index). A resort is generated when it is asked for, from that index.
10. **Tools, not policies.** A policy choice (a spacing, a default model, a threshold) is a named parameter with a
    recommended default and a line saying why. Do not hard-wire it and do not stop to ask which value to use.

## Sources and licences

- Use only the sources in `ATTRIBUTION.md`. Its "Never ingested" list is binding: no scraping, no tabulating, no
  copying of text, numbers or pictures from those sites into this repository.
- No real brands, logos, operator marks or resort names on any asset. Equipment families are named by what they
  are and when (`detachable-chair/eu-1990s`), never by manufacturer or product name. Manufacturer names may appear
  only as attribute values that come from an open registry.
- Reference photographs are looked at, never used as textures and never committed.
- Do not use the public Overpass API. Use the regional extracts and file downloads named in
  `ski/DATA-SOURCES.md`, at most one download of each file per day, with a generic client name.
- The repository is public: no personal data, no credentials, no machine paths from anyone's computer.
- Pipelines never call a language-model API. If a step needs judgement, an agent session does it and records the
  result as data with basis `observed` and a note.

## Working in a cloud session

- **Branch and push often.** Work on the branch you were given or `ski/<lane>-<yyyymmdd>`. Commit and push at every
  working checkpoint: an idle machine can be reclaimed and everything not pushed is lost. Do not push to `main`
  and do not rewrite history. Open a pull request when your brief's "done" list is met, or earlier as a draft.
- **Stay in your lane's folders.** Each brief names the folders it owns. Another lane's files are read-only to you;
  if you need a change there, write the request in your report. This keeps parallel branches mergeable.
- **Status.** Keep `ski/status/<lane>.md` current: what works, what failed, what is unverified, the exact commands
  to reproduce, and the hashes of binaries you produced. Write it for someone who has not seen your session.
- **Blocked hosts.** If a download fails with 403 or a name-resolution error, the host is not on the environment's
  allow list. Add a line to `tools/cloud/BLOCKED.md` (host, what you needed it for) and continue with work that
  does not need it. Do not route around the block through another host.
- **Secrets.** API keys are attached by the environment's network proxy. They are never in files, logs, commits or
  reports. If a call returns 401, record that and move on.
- **Parallel work.** Use sub-agents for independent pieces, one owner per source file. Give each a written brief
  and check its result yourself before you rely on it.
- **Long commands** run in the background with their output in a log file; never wait on a process by matching its
  name. Stop only processes you started, by id.
- **Report honestly.** If tests fail, say so with the output. If a step was skipped, say that. A checked claim is
  stated plainly; an unchecked one is labelled as unchecked.

## Code

- Python 3, dependencies pinned in the lane's `requirements.txt`, tests with `pytest`, one command to run them
  written at the top of the lane's `README.md`.
- Schemas are JSON Schema files beside the code that writes them, and every written file is validated in tests.
- JSON written by tools is canonical: keys sorted, UTF-8, a trailing newline, numbers printed with a fixed number
  of decimals chosen per field.
- Prefer plain, readable code over frameworks. Comments say why, not what.
