"""Round 2 by the first rater: does the project disclose the limit? Written before any other rater answered round 2.
Each quote is looked up in the same material that the others get."""
import json
import re
import sys
from pathlib import Path

from pbw import second_rater, triage

DATA = Path(__file__).resolve().parents[1] / "data"
RJAQ = "Filter equivalence to jaq, termination of arbitrary user programs and correctness of all codecs are outside the proofs."
PNG = "A proof that the container, header interpretation, compression and rows compose into an end-to-end PNG round trip remains open."
RULES = [  # case pattern, answer, quote, reason
    (r"rjaq@.*#builtins-calendar-days", "claimed", "Month lengths, day bounds and microsecond decomposition", "the table of contract coverage lists month lengths"),
    (r"rjaq@.*#(builtins-time-impl-Date-ordinal|cli_modules-load)", "disclosed", "These properties apply to the named operations.", "it isn't among the named operations"),
    (r"rjaq@", "disclosed", RJAQ, "what a filter gives is outside the proofs"),
    (r"base32@.*#trunc-dynamic_offset", "disclosed", "proves `result ≤ 15`, guaranteeing `hmac20[offset..offset + 4]` is always in bounds", "the exact bound is stated, and no more"),
    (r"base32@.*#trunc-otp_digits", "disclosed", "proves `0 < modulus` implies `result < modulus`", "the exact bound is stated, and no more"),
    (r"cycles@.*#split-closing_part", "disclosed", "proves `(result ≤ open_units) × (result ≤ fill_units)`", "the exact bounds are stated. Round 1 overlooked this sentence"),
    (r"funding@.*#clamp-bounded", "claimed", "The signed clamp is an AnTT contract example for formal verification.", "it says that the clamp is what the contract is about"),
    (r"orderbook@.*#pricing-take_quantity", "claimed", "declares `requires` / `ensures` contracts for per-level fill quantity and price distance", "it says that the fill quantity has a contract, not that this only bounds it"),
    (r"perps@.*#margin-band_width", "disclosed", "The margin kernel specifies arithmetic bounds for formal verification with AnTT.", "bounds, and not the width"),
    (r"vpvr@.*#bins-clamp_bin", "disclosed", "proves `0 < count` implies `result < count`", "the exact bound is stated, and no more"),
    (r"vpvr@.*#bins-target_volume", "disclosed", "implies ceiling target volume `result ≤ total`", "the exact bound is stated, and no more"),
    (r"rattle-png@", "disclosed", PNG, "the container and its header are named as not proved"),
    (r"akashi@.*#grammar-visit", "disclosed", "The JSON proof covers the Boolean syntax result.", "the tokens are not part of it"),
    (r"akashi@.*#router-pivot", "disclosed", "Building and searching the index preserves the [linear specification](specs/Lib.antt)", "the answers are proved, and the tree's shape isn't mentioned"),
    (r"rason@.*#number-", "disclosed", "completeness of the conversion are tested.", "refusing a valid number is a lack of completeness"),
    (r"rason@.*#writer-escape", "disclosed", "Contracts cover the required escape set, decoding short escapes, the inverse for emitted short codes", "the long escapes are not in the list"),
]
out = []
for case, ms in triage.queue(sorted(DATA.glob("mutants.v1.?.jsonl"))).items():
    r = next(r for r in RULES if re.search(r[0], case))
    if not triage.quoted(r[2], second_rater.readable(second_rater.question(case, ms, second_rater.PROMPT2))):
        sys.exit(f"{case}: no such sentence: {r[2]}")
    out.append({"case": case, "class": triage.disclosure(r[1]), "answer": r[1], "quote": r[2], "note": r[3], "rater": "agent-1", "at": "2026-12-22T17:23:00Z"})
(DATA / "labels.v2.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out))
print(len(out))
