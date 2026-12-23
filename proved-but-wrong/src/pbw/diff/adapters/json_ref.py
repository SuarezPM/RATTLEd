"""RFC 8259 reference for coilson / rason / rattle-json (PB-T033): strict Python json + JSONTestSuite."""
import json
import math

JSONTESTSUITE_COMMIT = "1ef36fa01286573e846ac449e8683f8833c5b26a"


def _reject_constant(name):
    raise ValueError(f"non-RFC constant {name}")


def _last_wins(pairs):
    if any(_has_lone_surrogate(v) for _, v in pairs):  # before a later key of the same name hides it
        raise ValueError("lone surrogate or infinity")
    return dict(pairs)


def parse(data: bytes):
    """Return ("accept", value) or ("reject", reason). Strict: UTF-8 only, no NaN/Infinity, no lone surrogates."""
    try:
        text = data.decode("utf-8", "strict")
    except UnicodeDecodeError as e:
        return "reject", f"utf8:{e.start}"
    if text.startswith("﻿"):
        return "reject", "bom"
    try:
        v = json.loads(text, parse_constant=_reject_constant, object_pairs_hook=_last_wins)
    except (ValueError, RecursionError) as e:
        return "reject", type(e).__name__
    if _has_lone_surrogate(v):
        return "reject", "lone-surrogate"
    return "accept", v


def _has_lone_surrogate(v) -> bool:
    if isinstance(v, str):
        return any(0xD800 <= ord(c) <= 0xDFFF for c in v)
    if isinstance(v, list):
        return any(_has_lone_surrogate(x) for x in v)
    if isinstance(v, dict):
        return any(_has_lone_surrogate(k) or _has_lone_surrogate(x) for k, x in v.items())
    if isinstance(v, float):
        return math.isinf(v)  # 1e400 overflows to inf: implementation-defined, treated as reject
    return False


def canonical(v) -> str:
    """Canonical text for comparing parsed values across implementations."""
    return json.dumps(v, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
