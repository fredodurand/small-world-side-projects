"""Shared helpers for the ski data lane: the one coordinate parser, canonical JSON, paths.

Everything here is deterministic. Nothing reads the clock except `today_utc`, which only labels a download.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
from pathlib import Path

LANE_DIR = Path(__file__).resolve().parent
REPO_ROOT = LANE_DIR.parent.parent

# Generic client name sent with every request: says what the client is, carries no person and no address.
CLIENT_NAME = "swside-ski-data/1 (open-data ski index builder)"

ATTRIBUTION = {
    "osm": "© OpenStreetMap contributors",
    "openskidata": "© OpenStreetMap contributors; OpenSkiMap.org",
    "cairn": "Source: STRMTG, base CAIRN",
    "bdtopo": "Source: IGN",
}

BASES = ("observed", "mapped", "inferred", "prior")


def work_dir() -> Path:
    """Where downloads and built indexes live. Never inside git: /work/ is ignored at the repository root."""
    env = os.environ.get("SKI_WORK")
    return Path(env) if env else REPO_ROOT / "work" / "ski"


def today_utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")


# --- the one coordinate parser -------------------------------------------------------------------------------

_DECIMAL = re.compile(r"^([+-]?)(\d*)(?:\.(\d*))?(?:[eE]([+-]?\d+))?$")


def e7(text) -> int:
    """Decimal degrees, as the source wrote them, to an integer count of 1e-7 degree.

    This is the single parser of contracts/CONVENTIONS.md section 5. The input is the source's own text (a
    string): it never passes through binary floating point, so the same file gives the same integers on every
    machine. Digits beyond the seventh decimal are rounded half away from zero ("3.00000005" -> 30000001,
    "-3.00000005" -> -30000001). An exponent is accepted because JSON writers may print one.
    """
    if isinstance(text, int) and not isinstance(text, bool):
        return text * 10_000_000
    if not isinstance(text, str):
        raise TypeError(f"e7 wants the source's decimal text, got {type(text).__name__}")
    m = _DECIMAL.match(text.strip())
    if not m or not (m.group(2) or m.group(3)):
        raise ValueError(f"not a decimal number: {text!r}")
    sign, whole, frac, exp = m.group(1), m.group(2) or "0", m.group(3) or "", int(m.group(4) or 0)
    digits = whole + frac
    shift = 7 + exp - len(frac)  # value = int(digits) * 10**shift, in units of 1e-7
    n = int(digits)
    if shift >= 0:
        n *= 10**shift
    else:
        q, r = divmod(n, 10 ** (-shift))
        n = q + (1 if 2 * r >= 10 ** (-shift) else 0)
    return -n if sign == "-" else n


def e7_to_text(v: int) -> str:
    """Integer 1e-7 degree back to a decimal string with exactly seven decimals (for reports and file names)."""
    sign = "-" if v < 0 else ""
    v = abs(v)
    return f"{sign}{v // 10_000_000}.{v % 10_000_000:07d}"


def loads_keep_decimals(text: str):
    """json.loads that leaves every non-integer number as the source's string, for `e7` to parse later."""
    return json.loads(text, parse_float=str)


# --- canonical JSON ----------------------------------------------------------------------------------------

def canonical(obj, indent=None) -> str:
    """Keys sorted, UTF-8, no floats allowed: every decimal in our outputs is a string or a scaled integer."""
    _reject_floats(obj)
    if indent is None:
        return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=indent)


def _reject_floats(obj):
    if isinstance(obj, float):
        raise TypeError("float in canonical output; use a string or a scaled integer")
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                raise TypeError(f"non-string key {k!r}")
            _reject_floats(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _reject_floats(v)


def write_canonical(path: Path, obj, indent=None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(canonical(obj, indent) + "\n", encoding="utf-8")
    tmp.replace(path)


def fixed(value: float, decimals: int) -> str:
    """A computed number as a string with a fixed count of decimals (report numbers, derived lengths)."""
    return f"{value:.{decimals}f}"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- sort keys ---------------------------------------------------------------------------------------------

def id_key(ident):
    """Order identities so that integers sort numerically and before strings; total and deterministic."""
    return (0, ident, "") if isinstance(ident, int) else (1, 0, str(ident))


def ns_id_key(rec):
    return (rec["ns"], id_key(rec["id"]))
