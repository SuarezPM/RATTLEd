"""Schema loading and validation (Draft 2020-12)."""
import json
from functools import cache

from jsonschema import Draft202012Validator, FormatChecker

from .paths import SCHEMAS


@cache
def validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS / f"{name}.schema.json").read_text())
    return Draft202012Validator(schema, format_checker=FormatChecker())


def errors(name: str, obj) -> list[str]:
    return [f"{'/'.join(map(str, e.absolute_path)) or '<root>'}: {e.message}" for e in validator(name).iter_errors(obj)]


def validate(name: str, obj) -> None:
    errs = errors(name, obj)
    if errs:
        raise ValueError(f"{name} invalid: " + "; ".join(errs[:5]))
