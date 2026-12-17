"""Name/address normalisation + dedupe keys. No I/O, no network."""
import re

_STOP = {"hospital", "hospitals", "clinic", "centre", "center", "the", "and", "&"}


def normalise_name(name: str) -> str:
    name = re.sub(r"[^a-z0-9 ]", " ", name.lower())
    return " ".join(w for w in name.split() if w not in _STOP)


def facility_id(name: str, pin: str | None) -> str:
    slug = normalise_name(name).replace(" ", "-")
    return f"{slug}-{pin}" if pin else slug


def dedupe_key(facility: dict) -> tuple:
    """Same facility across schemes should collide on name+PIN,
    falling back to name+city when PIN is missing (common in CHSS seed)."""
    addr = facility.get("address", {})
    return (normalise_name(facility["name"]), addr.get("pin") or addr.get("city", "").lower())
