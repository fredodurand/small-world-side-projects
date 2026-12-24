# Cloud environment

How the cloud environment for this repository is set up, and what a session can expect. The first session
(lane S0) tests every claim here and writes what it found to `ENVIRONMENT-REPORT.md`; until that file exists,
treat this page as intentions, not facts.

## One-time setup by the repository's owner

1. At claude.ai/code, sign in with GitHub and install the Claude GitHub app on this repository (needed for a
   session to push its branch).
2. Open the environment's settings and keep network access on **Limited**, with "Allow package managers" checked.
   Add the hosts below to "Allowed domains".
3. Add the image-to-3D service's key as a **network secret** (host `api.meshy.ai`, header
   `Authorization: Bearer <key>`), not as an environment variable: the proxy then attaches it outside the
   machine and no session can read it.
4. Optional: paste `tools/cloud/setup.sh` as the environment's setup script so its result is cached.

## Hosts to allow

| Host | Needed by | For |
|---|---|---|
| `download.geofabrik.de` | S1 | OpenStreetMap regional extracts |
| `tiles.openskimap.org` | S1 | OpenSkiData files |
| `www.strmtg.developpement-durable.gouv.fr` | S1 | French lift registry spreadsheet |
| `data.geopf.fr` | S1, S4 | IGN BD TOPO, terrain, lidar tiles |
| `www.data.gouv.fr`, `static.data.gouv.fr` | S1 | French open-data downloads |
| `tnmaccess.nationalmap.gov`, `rockyweb.usgs.gov` | S4 | USGS elevation product search and lidar |
| `wiki.openstreetmap.org`, `taginfo.openstreetmap.org` | S1 | Tag documentation and counts |
| `download.blender.org` | S0 | Blender, if the Python package route fails |
| `api.meshy.ai`, `assets.meshy.ai`, `docs.meshy.ai` | S5 | Image-to-3D service, its results and its current API documentation |

Already reachable in the default list, to be confirmed by S0: GitHub, the Python and Node package indexes,
Ubuntu's archives, and `*.amazonaws.com` (which should cover the Copernicus terrain bucket and the USGS bucket
`prd-tnm.s3.amazonaws.com`).

The alternative is network access **Full**. It needs no list, but any session could then send or fetch anything
anywhere, so the list is the recommended setting.

## What the machine is expected to be

A fresh Ubuntu 24.04 x86-64 machine per session, about 4 CPUs, 16 GB of memory and 30 GB of disk, no GPU
documented, Python, Node, a C++ toolchain, Docker and the GitHub command line preinstalled, Blender not
preinstalled. An idle machine pauses and may be reclaimed: anything not pushed is lost.

## Files a session writes here

- `ENVIRONMENT-REPORT.md` (S0): the machine as measured, each host above with reachable or blocked, the render
  path that works without a GPU and its time per picture, and the storage test.
- `STORAGE.md` (S0): where binaries go and the exact commands to store and fetch one by sha256.
- `BLOCKED.md` (anyone): one line per blocked host that a lane needed.
