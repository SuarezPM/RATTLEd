"""The first rater's labels, written down from the triage notes of lab/STATUS-PB.md (2026-12-20 to 2026-12-22)."""
import json
import re
from pathlib import Path

from pbw import triage

DATA = Path(__file__).resolve().parents[1] / "data"
RULES = [  # case pattern, class, date of the note, reason, finding
    (r"rattle-cycles@.*#split-closing_part", "K2", "2026-12-20T20:34:12Z", "bounds only: closing nothing is allowed; the README sets no limit", "PB-F-0001"),
    (r"rattle-funding@.*#clamp-bounded", "K2", "2026-12-21T01:17:00Z", "a constant in the range is allowed", "PB-F-0002"),
    (r"rattle-orderbook@.*#pricing-take_quantity", "K2", "2026-12-21T01:48:00Z", "taking nothing is allowed; the README claims contracts for fill quantity", "PB-F-0003"),
    (r"rjaq@.*#builtins-calendar-days", "K2", "2026-12-21T11:19:00Z", "the README lists month lengths; only two months are pinned", "PB-F-0004"),
    (r"rjaq@.*#(eval-|builtins-time-(apply|zone_info)|cli_modules-load)", "none", "2026-12-21T11:19:00Z", "README: filter equivalence to jaq and the codecs are outside the proofs", None),
    (r"rjaq@.*#builtins-time-impl-Date-ordinal", "none", "2026-12-21T11:19:00Z", "a bounds-only contract that the README doesn't list", None),
    (r"rattle-base32@.*#trunc-", "none", "2026-12-21T01:17:00Z", "the README states exactly the proved bounds", None),
    (r"rattle-vpvr@.*#bins-", "none", "2026-12-21T01:48:00Z", "the README states exactly the proved bounds", None),
    (r"rattle-perps@.*#margin-band_width", "none", "2026-12-21T01:48:00Z", "the module says `Arithmetic bounds`, and the README that the contracts are of the kernel", None),
    (r"rattle-png@.*#", "none", "2026-12-21T01:48:00Z", "README, What is proved: termination and bounds only; the round trip is tested", None),
    (r"akashi@.*#grammar-visit", "none", "2026-12-20T23:20:00Z", "README: token spans and the tree rely on tests", None),
    (r"akashi@.*#router-pivot", "none", "2026-12-20T23:20:00Z", "searches stay right by the fallback; the test is about the tree's shape", None),
    (r"rason@.*#number-", "none", "2026-12-21T00:20:00Z", "CONFORMANCE.md: completeness of the conversion is tested, not proved", None),
    (r"rason@.*#writer-escape", "none", "2026-12-21T00:20:00Z", "CONFORMANCE.md limits the string contracts to the short escapes", None),
]
out = []
for case in triage.queue(sorted(DATA.glob("mutants.v1.?.jsonl"))):
    (hit,) = [r for r in RULES if re.search(r[0], case)]
    out.append({"case": case, "class": hit[1], "rater": "agent-1", "at": hit[2], "note": hit[3], **({"finding_id": hit[4]} if hit[4] else {})})
(DATA / "labels.v1.jsonl").write_text("".join(json.dumps(r) + "\n" for r in out))
