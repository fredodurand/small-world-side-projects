"""The STRMTG CAIRN lift registry spreadsheet as records in namespace `cairn`.

One row per lift. The spreadsheet has no geometry: a row meets the map only through a crosswalk record.
Every field is kept as a string (ski/DESIGN.md section 2). A numeric cell is printed as the shortest decimal
that reads back to the stored number, so "2.5" stays "2.5".

Usage:
    python3 ski/data/cairn.py path/to/registry.xlsx --out cairn.jsonl
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import common
import model

NS = "cairn"

# Spreadsheet header -> field name. A header that is missing or new makes the read fail: the file's layout
# is not promised by its publisher, and a silent column shift would corrupt every attribute.
COLUMNS = {
    "BC": "office",
    "Numéro appareil": "number",
    "Nom de l'appareil": "name",
    "Code catégorie appareil": "category",
    "Catégorie appareil": "category_label",
    "Famille de l'appareil": "family",
    "Nom du massif": "massif",
    "Nom de la station": "resort",
    "Statut": "status",
    "Année de pose": "year",
    "Exploitant": "operator",
    "Constructeur principal": "manufacturer",
    "Saison exploitation": "season",
    "Exploitation nuit": "night",
    "Vitesse exp auto montée": "speed_up_m_s",
    "Vitesse exp auto descente": "speed_down_m_s",
    "Debit autorise montee": "capacity_up_pph",
    "Debit autorise descente": "capacity_down_pph",
    "Denivelee": "drop_m",
    "Altitude inferieure": "alt_low_m",
    "Altitude superieure": "alt_high_m",
    "Longueur appareil": "length_m",
    "Moment puissance": "power_moment",
    "Position motrice": "drive",
    "Teleski difficile": "difficult_surface_lift",
}
# Units are not written in the file. Speeds read as m/s, capacities as people per hour and lengths as metres
# from their ranges; `power_moment` is kept as found, its unit unknown.

# Fields read from the file and not written to any record, with the reason. The header must still be there.
NOT_KEPT = {
    # The operator of a small lift is sometimes a private person, written by name (three such values seen in
    # the 2026-08 file among 484). The repository and the pages are public and no lane uses the operator, so
    # the field is left out as a whole rather than sorted into people and companies by a guess.
    "operator": "can name a private person; not needed by any lane",
}

# Category code -> (lift class of ski/DESIGN.md section 3 or None, basis of that class, note).
# `mapped`: the code states the class. `inferred`: the code is wider than one class and a default is taken;
# a map tag on the joined lift then outranks it. None: not one of the lift classes.
CATEGORY = {
    "TSF": ("chair_fixed", "mapped", "fixed-grip chairlift"),
    "TSD": ("chair_detachable", "mapped", "detachable chairlift"),
    "TSCD": ("chair_gondola_mix", "mapped", "monocable with chairs and cabins"),
    "TCD": ("gondola", "mapped", "detachable monocable gondola"),
    "TCP": ("gondola", "inferred", "pulsed gondola: cabins in groups on a fixed grip; nearest class"),
    "DMD": ("multi_rope_gondola", "mapped", "double monocable, detachable"),
    "TBD": ("multi_rope_gondola", "mapped", "bicable with detachable grips"),
    "TBP": ("multi_rope_gondola", "inferred", "pulsed bicable; nearest class"),
    "TBV": ("tram_reversible", "mapped", "reversible bicable tramway"),
    "TMV": ("tram_reversible", "mapped", "reversible monocable tramway"),
    "DMV": ("tram_reversible", "mapped", "reversible double monocable"),
    "FUN": ("funicular", "mapped", "funicular"),
    "ASC": ("funicular", "inferred", "inclined elevator; nearest class"),
    "RDP": ("platter_detachable", "mapped", "surface lift with detachable poles"),
    "RFP": ("platter", "mapped", "surface lift with fixed poles"),
    "RAE": ("platter", "inferred", "fixed-grip surface lift with spring boxes; the code does not say whether "
                                   "it carries platters or T-bars. Platter taken as default: of the lifts "
                                   "joined by number on 24 December 2026 the map tags 129 as platter, 67 as "
                                   "drag_lift and 14 as t-bar"),
    "RCOB": ("rope_tow", "mapped", "low rope tow"),
    "RCAB": ("rope_tow", "mapped", "low cable tow"),
    "RAC": ("rope_tow", "mapped", "rope tow with handles"),
    "TRSM": ("carpet", "mapped", "conveyor carpet"),
    "CFC": (None, "mapped", "rack railway: not a cable lift"),
    "TBA": (None, "mapped", "other bicable ropeways: class not stated"),
    "TPM": (None, "mapped", "other monocable ropeways: class not stated"),
    "EDS": (None, "mapped", "miscellaneous devices"),
}


class RegistryFormatError(Exception):
    pass


def normalise_number(value) -> str:
    """Registry number as a join key: text, upper case, padded with zeros to six characters.

    The registry number is the département (two characters, `2B` for one of Corsica's) followed by four
    digits. The spreadsheet stores most of them as numbers and so drops a leading zero (`40025` is `040025`);
    the map and BD TOPO write it both ways."""
    text = cell_text(value).strip().upper().replace(" ", "")
    return text.zfill(6) if text else text


def cell_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else repr(value)
    return str(value).strip()


def lift_class(code: str) -> dict:
    if code not in CATEGORY:
        return {"value": None, "group": "other", "basis": "mapped", "rule": f"cairn.category={code}",
                "note": "category code not in the table"}
    value, basis, note = CATEGORY[code]
    return {"value": value, "group": model.CLASS_GROUP.get(value, "other"), "basis": basis,
            "rule": f"cairn.category={code}", "note": note}


def records_from_rows(rows) -> list[dict]:
    """`rows` is an iterable of tuples, the header first."""
    rows = iter(rows)
    header = [cell_text(h) for h in next(rows)]
    missing = [h for h in COLUMNS if h not in header]
    extra = [h for h in header if h and h not in COLUMNS]
    if missing or extra:
        raise RegistryFormatError(f"registry columns changed: missing {missing}, new {extra}")
    col = {COLUMNS[h]: i for i, h in enumerate(header) if h}
    out, seen = [], set()
    for row in rows:
        if row is None or all(c is None or cell_text(c) == "" for c in row):
            continue
        fields = {name: cell_text(row[i]) for name, i in col.items()
                  if name not in NOT_KEPT and cell_text(row[i]) != ""}
        number = normalise_number(row[col["number"]])
        if not number:
            raise RegistryFormatError("row without a registry number")
        if number in seen:
            raise RegistryFormatError(f"registry number {number} appears twice")
        seen.add(number)
        out.append({"kind": "row", "ns": NS, "id": number, "basis": "mapped", "fields": fields,
                    "lift_class": lift_class(fields.get("category", ""))})
    out.sort(key=lambda r: r["id"])
    return out


def read_spreadsheet(path: Path) -> list[dict]:
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        return records_from_rows(wb.worksheets[0].iter_rows(values_only=True))
    finally:
        wb.close()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spreadsheet", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    recs = read_spreadsheet(args.spreadsheet)
    with open(args.out, "w", encoding="utf-8") as out:
        for rec in recs:
            out.write(common.canonical(rec) + "\n")
    print(f"{len(recs)} registry rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
