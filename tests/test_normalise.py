import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from empanelled.normalise import dedupe_key, facility_id, normalise_name


def test_normalise_strips_generic_words():
    assert normalise_name("The Apollo Hospital & Clinic") == "apollo"


def test_id_with_and_without_pin():
    assert facility_id("Apollo Hospital", "382428") == "apollo-382428"
    assert facility_id("Apollo Hospital", None) == "apollo"


def test_dedupe_collides_across_schemes():
    a = {"name": "Apollo Hospital", "address": {"pin": "382428", "city": "Ahmedabad"}}
    b = {"name": "APOLLO HOSPITALS", "address": {"pin": "382428", "city": "Ahmedabad"}}
    assert dedupe_key(a) == dedupe_key(b)


def test_scheme_name_variants_collide():
    pairs = [
        ("Amdavad Eye Laser Hospitals Pvt Ltd", "AMDAVAD EYE LASER HOSPITALS PRIVATE LIMITED"),
        ("Dr Agarwals Eye Hospital", "DR AGARWAL EYE HOSPITAL"),
        ("Health1 Super Specilaity Hospital", "HEALTH 1 SUPER SPECIALITY HOSPITAL"),
        ("Shalby Hospital Naroda", "SHALBY HOSPITAL NARODA (UNIT OF SHALBY LTD)"),
        ("Aashu Dental and Multispeciality clinic", "AASHU DENTAL & MULTISPECILITY CLINIC"),
    ]
    for a, b in pairs:
        assert normalise_name(a) == normalise_name(b), (a, b)
