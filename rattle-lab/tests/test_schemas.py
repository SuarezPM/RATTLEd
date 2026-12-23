import json

from jsonschema import Draft202012Validator

from rattle_lab.paths import SCHEMAS, SDD_CONTRACTS


def test_schemas_equal_sdd_and_valid():
    names = sorted(p.name for p in SDD_CONTRACTS.glob("*.json"))
    assert names == sorted(p.name for p in SCHEMAS.glob("*.json"))
    for n in names:
        assert (SCHEMAS / n).read_bytes() == (SDD_CONTRACTS / n).read_bytes(), n
        Draft202012Validator.check_schema(json.loads((SCHEMAS / n).read_text()))
