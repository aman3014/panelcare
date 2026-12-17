"""Name/address normalisation + dedupe keys. No I/O, no network."""
import re

_STOP = {"hospital", "hospitals", "clinic", "centre", "center", "the", "and", "&",
         "pvt", "private", "ltd", "limited", "unit", "of"}
_ALIAS = {"specilaity": "speciality", "specialitylab": "speciality lab",
          "agarwals": "agarwal", "multispecility": "multispeciality"}


def normalise_name(name: str) -> str:
    name = re.sub(r"\([^)]*\)", " ", name.lower())          # drop "(UNIT OF ...)" etc.
    name = re.sub(r"([a-z])(\d)", r"\1 \2", name)           # health1 -> health 1
    name = re.sub(r"[^a-z0-9 ]", " ", name)
    words = []
    for w in name.split():
        words.extend(_ALIAS.get(w, w).split())
    return " ".join(w for w in words if w not in _STOP)


def facility_id(name: str, pin: str | None) -> str:
    slug = normalise_name(name).replace(" ", "-")
    return f"{slug}-{pin}" if pin else slug


def dedupe_key(facility: dict) -> tuple:
    """Same facility across schemes should collide on name+city.
    PIN is not in the key: sources disagree on/omit PINs for the same
    facility (e.g. CGHS gives one, ECHS doesn't), which blocked merges.
    Same-name branches in one city are a known false-merge risk — check
    collisions in the overlap report."""
    addr = facility.get("address", {})
    return (normalise_name(facility["name"]), addr.get("city", "").lower())
