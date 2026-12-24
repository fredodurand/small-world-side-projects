"""Polite downloads for the ski index, each recorded in sources.json.

Rules kept here (CLAUDE.md, ski/DATA-SOURCES.md):
- a generic client name on every request;
- at most one download of a file per UTC day: a second request for a URL already recorded today is refused,
  whether the first one succeeded or failed (a failing host is not hammered either);
- every download is recorded with URL, date, bytes and sha256; a failure is recorded with its reason;
- never the public Overpass API; only the hosts of tools/cloud/ENVIRONMENT.md.

Usage:
    python3 ski/data/fetch.py probe                      one small request per host
    python3 ski/data/fetch.py openskidata                ski_areas, lifts, runs, spots (GeoJSON)
    python3 ski/data/fetch.py cairn                      the registry spreadsheet, link found on the page
    python3 ski/data/fetch.py bdtopo                     BD TOPO transport_par_cable through WFS, paged
    python3 ski/data/fetch.py osm --country fr|us        regional extracts; each is filtered at once and the
                                                         unfiltered file deleted (the disk is small)
"""
from __future__ import annotations

import argparse
import hashlib
import html.parser
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import common

SOURCES_JSON = common.LANE_DIR / "sources.json"
SOURCES_SCHEMA = "swside.sources/1"

OPENSKIDATA_BASE = "https://tiles.openskimap.org/geojson/"
OPENSKIDATA_FILES = ("ski_areas.geojson", "lifts.geojson", "runs.geojson", "spots.geojson")

CAIRN_PAGE = "https://www.strmtg.developpement-durable.gouv.fr/base-de-donnees-cairn-a398.html"
CAIRN_EXTENSIONS = (".xlsx", ".xls", ".ods", ".csv")

WFS_BASE = "https://data.geopf.fr/wfs/ows"
BDTOPO_LAYER = "BDTOPO_V3:transport_par_cable"
# Features per WFS request. Not a cap on the data: paging continues until a short page comes back.
WFS_PAGE_SIZE = 1000

GEOFABRIK_BASE = "https://download.geofabrik.de/"
GEOFABRIK_INDEX = GEOFABRIK_BASE + "index-v1-nogeom.json"
# France's regions with mountains, as named in ski/DATA-SOURCES.md section 1. A list of regions is a policy
# choice: pass --regions to change it. Ski lifts outside these regions (urban funiculars, indoor slopes) are
# then absent from the French index and the completeness report says which regions were read.
FR_MOUNTAIN_REGIONS = (
    "auvergne-rhone-alpes",
    "provence-alpes-cote-d-azur",
    "occitanie",
    "nouvelle-aquitaine",
    "bourgogne-franche-comte",
    "grand-est",
    "corse",
)

PROBES = (
    ("download.geofabrik.de", GEOFABRIK_INDEX),
    ("tiles.openskimap.org", "https://tiles.openskimap.org/csv/ski_areas.csv"),
    ("www.strmtg.developpement-durable.gouv.fr", CAIRN_PAGE),
    ("data.geopf.fr", WFS_BASE + "?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=" + BDTOPO_LAYER
     + "&COUNT=1&OUTPUTFORMAT=application/json"),
    ("www.data.gouv.fr", "https://www.data.gouv.fr/api/1/site/"),
    ("static.data.gouv.fr", "https://static.data.gouv.fr/"),
    ("wiki.openstreetmap.org", "https://wiki.openstreetmap.org/wiki/Key:aerialway"),
    ("taginfo.openstreetmap.org", "https://taginfo.openstreetmap.org/api/4/key/values?key=aerialway&rp=1"),
)


class FetchRefused(Exception):
    """The once-a-day rule refused the request."""


class FetchFailed(Exception):
    """The request was made and did not produce the file."""


# --- inventory ---------------------------------------------------------------------------------------------

def load_inventory(path: Path | None = None) -> dict:
    path = path or SOURCES_JSON
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"schema": SOURCES_SCHEMA, "files": []}


def save_inventory(inv: dict, path: Path | None = None) -> None:
    path = path or SOURCES_JSON
    inv["files"].sort(key=lambda e: (e["key"], e["date"], e["url"]))
    common.write_canonical(path, inv, indent=1)


def latest(inv: dict, key: str, status: str = "ok"):
    """The most recent entry for a key, or None. Dates are ISO strings, so they sort as text."""
    hits = [e for e in inv["files"] if e["key"] == key and e["status"] == status]
    return max(hits, key=lambda e: e["date"]) if hits else None


def entries_with_prefix(inv: dict, prefix: str, date: str | None = None):
    hits = [e for e in inv["files"] if e["key"].startswith(prefix) and e["status"] == "ok"]
    if date:
        hits = [e for e in hits if e["date"] == date]
    return sorted(hits, key=lambda e: e["key"])


# --- one download ------------------------------------------------------------------------------------------

def _open(url: str, headers: dict | None = None, timeout: float = 120.0):
    req = urllib.request.Request(url, headers={"User-Agent": common.CLIENT_NAME, **(headers or {})})
    return urllib.request.urlopen(req, timeout=timeout)


def _describe(exc: Exception) -> str:
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}"
    reason = getattr(exc, "reason", exc)
    return f"{type(reason).__name__}: {reason}"[:200]


def fetch(key: str, url: str, dest: Path, *, inv: dict, today: str | None = None, note: str = "",
          opener=_open, keep_file: bool = True) -> dict:
    """Download `url` to `dest` and record it. Returns the inventory entry.

    If the same key and URL were already recorded today: return the entry when it succeeded and the file is
    still there (or was deliberately deleted after filtering); otherwise refuse. A partial file from an
    interrupted transfer is resumed with a Range request, which is one download, not two.
    """
    today = today or common.today_utc()
    for e in inv["files"]:
        if e["key"] == key and e["date"] == today:
            if e["status"] == "ok" and (dest.exists() or e.get("deleted_after_filter")):
                return e
            raise FetchRefused(f"{key}: already requested on {today} ({e['status']}); one download per day")

    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    entry = {"key": key, "url": url, "date": today, "status": "failed"}
    if note:
        entry["note"] = note
    try:
        offset = part.stat().st_size if part.exists() else 0
        resp = opener(url, {"Range": f"bytes={offset}-"} if offset else None)
        status = getattr(resp, "status", 200)
        mode = "ab" if (offset and status == 206) else "wb"
        with resp, open(part, mode) as out:
            for block in iter(lambda: resp.read(1 << 20), b""):
                out.write(block)
        length = resp.headers.get("Content-Length") if hasattr(resp, "headers") else None
        if length is not None and mode == "wb" and part.stat().st_size != int(length):
            raise FetchFailed(f"short read: {part.stat().st_size} of {length} bytes")
    except FetchFailed as exc:
        entry["error"] = str(exc)
    except Exception as exc:  # network errors of every kind end up as a recorded failure
        entry["error"] = _describe(exc)
    else:
        part.replace(dest)
        entry.update(status="ok", bytes=dest.stat().st_size, sha256=common.sha256_file(dest))
    # Re-read before writing so that two fetch processes running side by side do not lose each other's lines.
    on_disk = load_inventory()["files"] if SOURCES_JSON.exists() else []
    seen = {(e["key"], e["date"], e["url"]) for e in inv["files"]}
    inv["files"].extend(e for e in on_disk if (e["key"], e["date"], e["url"]) not in seen)
    inv["files"].append(entry)
    save_inventory(inv)
    if entry["status"] != "ok":
        raise FetchFailed(f"{key}: {entry['error']}")
    if not keep_file:
        dest.unlink()
    return entry


# --- sources -----------------------------------------------------------------------------------------------

def raw_dir() -> Path:
    return common.work_dir() / "raw"


def fetch_openskidata(inv: dict, files=OPENSKIDATA_FILES) -> list[dict]:
    return [fetch(f"openskidata/{name}", OPENSKIDATA_BASE + name, raw_dir() / "openskidata" / name, inv=inv)
            for name in files]


class _Links(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            for k, v in attrs:
                if k == "href" and v:
                    self.hrefs.append(v)


def find_cairn_link(page_html: str, page_url: str = CAIRN_PAGE) -> str:
    """The registry file's URL, read from the page. The file name carries its date, so it is never written
    in code. If the page offers several data files, the spreadsheet formats are preferred in the order of
    CAIRN_EXTENSIONS and, within a format, the first link in page order wins (deterministic)."""
    parser = _Links()
    parser.feed(page_html)
    for ext in CAIRN_EXTENSIONS:
        for href in parser.hrefs:
            path = urllib.parse.urlsplit(href).path.lower()
            if path.endswith(ext):
                return urllib.parse.urljoin(page_url, href)
    raise FetchFailed("no spreadsheet link found on the registry page")


def fetch_cairn(inv: dict) -> dict:
    d = raw_dir() / "cairn"
    page = d / "page.html"
    fetch("cairn/page.html", CAIRN_PAGE, page, inv=inv, note="page that links the registry spreadsheet")
    url = find_cairn_link(page.read_text(encoding="utf-8", errors="replace"))
    name = Path(urllib.parse.unquote(urllib.parse.urlsplit(url).path)).name
    return fetch("cairn/registry", url, d / name, inv=inv, note=f"file name on the page: {name}")


def wfs_url(start: int, count: int = WFS_PAGE_SIZE) -> str:
    # SORTBY on the feature key makes paging stable; without it a WFS may repeat or skip features.
    q = {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": BDTOPO_LAYER,
         "OUTPUTFORMAT": "application/json", "SRSNAME": "EPSG:4326", "SORTBY": "cleabs",
         "COUNT": str(count), "STARTINDEX": str(start)}
    return WFS_BASE + "?" + urllib.parse.urlencode(q)


def fetch_bdtopo(inv: dict) -> list[dict]:
    d = raw_dir() / "bdtopo"
    out, start = [], 0
    while True:
        dest = d / f"transport_par_cable.{start:06d}.json"
        out.append(fetch(f"bdtopo/transport_par_cable/{start:06d}", wfs_url(start), dest, inv=inv))
        n = len(json.loads(dest.read_text(encoding="utf-8")).get("features", []))
        if n < WFS_PAGE_SIZE:
            return out
        start += WFS_PAGE_SIZE
        time.sleep(1.0)  # paged requests to a public service: leave a gap


def us_states_with_ski_areas(ski_areas_path: Path) -> list[tuple[str, str]]:
    """(ISO 3166-2 code, English region name) of every US state that has a ski area in OpenSkiData.

    Derived, not hand-written (brief, item 1). Sorted by code."""
    import openskidata
    states = {}
    for feat in openskidata.iter_features(ski_areas_path):
        for place in openskidata.places(feat["properties"]):
            if place.get("iso3166_1Alpha2") == "US" and place.get("iso3166_2"):
                name = ((place.get("localized") or {}).get("en") or {}).get("region")
                states[place["iso3166_2"]] = name or states.get(place["iso3166_2"])
    return sorted(states.items())


def geofabrik_slug(region_name: str) -> str:
    """Geofabrik names a US state extract after the state: lower case, spaces as hyphens."""
    return region_name.strip().lower().replace(" ", "-")


def osm_extract_urls(country: str, inv: dict, regions=None) -> list[tuple[str, str]]:
    """(key, url) for each regional extract of a country."""
    if country == "fr":
        return [(f"geofabrik/fr/{r}", f"{GEOFABRIK_BASE}europe/france/{r}-latest.osm.pbf")
                for r in (regions or FR_MOUNTAIN_REGIONS)]
    if country == "us":
        ski_areas = raw_dir() / "openskidata" / "ski_areas.geojson"
        if not ski_areas.exists():
            raise FetchFailed("the US state list is derived from OpenSkiData: fetch openskidata first")
        out = []
        for code, name in us_states_with_ski_areas(ski_areas):
            if regions and code not in regions:
                continue
            if not name:
                raise FetchFailed(f"no English region name for {code} in OpenSkiData")
            slug = geofabrik_slug(name)
            out.append((f"geofabrik/us/{slug}", f"{GEOFABRIK_BASE}north-america/us/{slug}-latest.osm.pbf"))
        return out
    raise ValueError(f"unknown country {country!r}")


def fetch_osm(country: str, inv: dict, regions=None) -> list[Path]:
    """Download each regional extract, filter it to the ski layer at once, delete the unfiltered file.

    The inventory keeps the sha256 and size of the unfiltered file. Returns the filtered files that exist."""
    import extract
    filtered_dir = common.work_dir() / "filtered" / country
    done, failures = [], []
    for key, url in osm_extract_urls(country, inv, regions):
        slug = key.rsplit("/", 1)[1]
        filtered = filtered_dir / f"{slug}.ski.osm.pbf"
        unfiltered = raw_dir() / "geofabrik" / country / f"{slug}-latest.osm.pbf"
        try:
            entry = fetch(key, url, unfiltered, inv=inv)
        except (FetchRefused, FetchFailed) as exc:
            failures.append(str(exc))
            if filtered.exists():
                done.append(filtered)
            continue
        if unfiltered.exists():
            extract.tags_filter(unfiltered, filtered)
            unfiltered.unlink()
            entry["deleted_after_filter"] = True
            entry["filtered_bytes"] = filtered.stat().st_size
            entry["filtered_sha256"] = common.sha256_file(filtered)
            save_inventory(inv)
        if filtered.exists():
            done.append(filtered)
    for f in failures:
        print("osm:", f, file=sys.stderr)
    if failures and not done:
        raise FetchFailed(f"none of the {len(failures)} extracts could be fetched")
    return done


def probe() -> list[tuple[str, str]]:
    """One small request per data host. Not recorded as a download: nothing is kept."""
    out = []
    for host, url in PROBES:
        try:
            with _open(url, {"Range": "bytes=0-1023"}, timeout=60) as resp:
                resp.read(1024)
                out.append((host, f"reachable (HTTP {resp.status})"))
        except urllib.error.HTTPError as exc:
            # An HTTP answer, even 404 for a bare host root, shows the host is reachable; 403/407 from the
            # proxy means the host is not on the allow list.
            out.append((host, f"blocked (HTTP {exc.code})" if exc.code in (403, 407)
                        else f"reachable (HTTP {exc.code})"))
        except Exception as exc:
            out.append((host, f"blocked ({_describe(exc)})"))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("probe", "openskidata", "cairn", "bdtopo", "osm"))
    ap.add_argument("--country", choices=("fr", "us"))
    ap.add_argument("--regions", nargs="*", help="fr: Geofabrik region slugs; us: ISO 3166-2 codes")
    ap.add_argument("--files", nargs="*", help="openskidata: a subset of its files")
    args = ap.parse_args(argv)
    if args.what == "probe":
        for host, result in probe():
            print(f"{host}\t{result}")
        return 0
    inv = load_inventory()
    try:
        if args.what == "openskidata":
            got = fetch_openskidata(inv, tuple(args.files) if args.files else OPENSKIDATA_FILES)
        elif args.what == "cairn":
            got = [fetch_cairn(inv)]
        elif args.what == "bdtopo":
            got = fetch_bdtopo(inv)
        else:
            if not args.country:
                ap.error("osm needs --country")
            for p in fetch_osm(args.country, inv, args.regions):
                print("filtered", p.name, p.stat().st_size)
            return 0
    except (FetchRefused, FetchFailed) as exc:
        print("fetch:", exc, file=sys.stderr)
        return 1
    for e in got:
        print(e["key"], e["bytes"], e["sha256"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
