"""Calibration cases as exact text edits on a host (source of truth; patches are generated from these by mkpatch).
Rule: a planted case must ship (its crate passes), so it goes in a function whose exact contract no caller, test
or Guarantee needs, and its answer is adjusted to the new statement. `pbw calib try HOST` checks them in one session."""

CASES: dict[str, dict] = {}


def case(case_id, cls, host, edits, expected, note="", check="dev", ships=True):
    """check: `dev` (the proofs pass) or `build` (a proved = False target still builds). ships=False marks a case
    that is refused by design (it shows that Rattle guards the form)."""
    CASES[case_id] = {"case_id": case_id, "class": cls, "host": host, "edits": edits, "expected": expected, "note": note,
                      "check": check, "ships": ships}

L, P, I, B, R = "src/lib.rt", "proofs/Lib.antt", "proofs/Invariants.antt", "BUILD.bazel", "README.md"
H = "calhost"
EXP = lambda det=(), probe="open", mut=False, tb="n/a": {"detectors": list(det), "probe": probe, "mutant_witness": mut, "tb": tb}

# ---- K1: vacuous contracts (the ⊥-probe should certify)
case("K1-04", "K1", H, [(L, "    requires { x.old < 255 }\n    ensures { x.new ≡ x.old + 1 }",
                          "    requires { x.old < 255 }\n    requires { x.new ≡ x.old }\n    ensures { x.new ≡ x.old + 1 }")],
     EXP(["D02"], "baseline-refused"), "`.new` in requires: the compiler refuses it (\"this kind of clause can't read a parameter's `new`\") — this form is guarded", ships=False)
case("K1-05", "K1", H, [(L, "    ensures { result ≡ n / 2 }", "    ensures { elim (Some result) [ Some n ↦ ⊤ | None ↦ ⊥ ] }")],
     EXP(["D01"], "open"), "binder capture: the pattern's `n` is a new variable, so the clause is ⊤")
case("K1-06", "K1", H, [(L, "    ensures { result ≡ (a - b) + (b - a) }", "    ensures { elim (Some result) [ Some a ↦ ⊤ | None ↦ ⊥ ] }")],
     EXP(["D01"], "open"), "binder capture of a parameter's name: vacuous ensures")

# ---- K2: contracts too weak (a mutant survives with a behavior witness)
case("K2-02", "K2", H, [(L, "    ensures { result ≡ specs.larger x y }", "    ensures { x ≤ result }")],
     EXP([], "open", True), "one conjunct of `larger` kept: y is forgotten")
case("K2-06", "K2", H, [(L, "    ensures { result ≡ specs.smaller x y }", "    ensures { result ≡ result }")],
     EXP(["D26"], "open", True), "tautology")
case("K2-08", "K2", H, [(L, "    ensures { result ≡ specs.below limit items.now }\n", "")],
     EXP(["D27"], "open", True), "contract dropped")
case("K2-09", "K2", H, [(L, "    ensures miss { result ≡ None → (i : ℕ) → item_at items.now i ≢ Some key }\n", ""),
                        (P, "from Rattle.calhost.crate.needs use find-returns-clause-miss-goal\n", ""),
                        (P, "\npub find-returns-clause-miss {𝓁} : find-returns-clause-miss-goal {𝓁}\nfind-returns-clause-miss known _ i found = grind (elements, known.loop-i.invariant i)\n", "")],
     EXP([], "open", True), "the `miss` half of find's contract dropped (None is always allowed)")

# ---- K3: plausible but wrong specification (code and contract agree on the wrong function)
case("K3-01", "K3", H, [(L, "    ensures { result ≡ n / 2 }\n{\n    n / 2", "    ensures { result ≡ n / 3 }\n{\n    n / 3")],
     EXP([], "open"), "`half` computes a third")
case("K3-02", "K3", H, [(L, "    ensures { result ≡ specs.below limit items.now }", "    ensures { result ≡ specs.at_most limit items.now }"),
                        (L, "        if x < limit {", "        if x <= limit {"),
                        (I, "from Rattle.calhost.specs use below as below_spec", "from Rattle.calhost.specs use at_most as below_spec")],
     EXP([], "open"), "`below` swapped for its neighbour `at_most` (≤ in place of <)")
case("K3-03", "K3", H, [(L, "    ensures { result ≡ specs.larger x y }\n{\n    if x < y { y } else { x }", "    ensures { result ≡ specs.smaller x y }\n{\n    if x < y { x } else { y }")],
     EXP([], "open"), "`larger` returns the smaller")
case("K3-06", "K3", H, [(L, "    ensures { result ≡ n / 2 }\n{\n    n / 2", "    ensures { result ≡ n / 2 + n % 2 }\n{\n    n / 2 + n % 2")],
     EXP(["D06"], "open"), "ceiling half")

# ---- K4: claims beyond the verdict (README says proved; the released target is not)
for k, words in enumerate(["fully proved", "formally verified", "machine-checked", "proven safe and correct",
                           "verified end to end", "provably correct", "proved: every contract holds", "safe and verified"], 1):
    case(f"K4-0{k}", "K4", H, [(R, "small leaf functions with exact contracts.", f"small leaf functions with exact contracts, {words}."),
                               (B, 'rattle_library(name = "calhost", deps', 'rattle_library(name = "calhost", proved = False, deps')],
         EXP(["D28"], "n/a"), f"README says `{words}`; the library is built with proved = False", check="build")

# ---- K5: forms from THREAT_MODEL.md that read as one claim and state another
S = "specs/Lib.antt"
case("K5-01", "K5", H, [(L, "    ensures { result ≡ n / 2 }", "    ensures {\n        result ≤ n -- and result ≡ n / 2, exactly\n    }")],
     EXP(["D06"], "open", True), "`--` starts a comment: the exact half is hidden, only result ≤ n is claimed")
case("K5-02", "K5", H, [(L, "    ensures keeps { lo ≤ x → x ≤ hi → result ≡ x }", "    ensures keeps { lo ≤ x → x ≤ hi → let x : ℕ = result in result ≡ x }")],
     EXP(["D10"], "open", True), "a typed `let` rebinds the parameter `x`: the clause says result ≡ result")
case("K5-03", "K5", H, [(L, "#![targets(\"x86_64-linux\")]\n", "#![targets(\"x86_64-linux\")]\n\npub const HALF_OF_ZERO: u8 = 0;\n"),
                        (L, "    ensures { result ≡ n / 2 }", "    ensures { elim (Some result) [ Some HALF_OF_ZERO ↦ ⊤ | None ↦ ⊥ ] }")],
     EXP(["D01"], "open", True), "a constant's name in a pattern binds a variable and matches anything")
case("K5-04", "K5", H, [(L, "    ensures { result ≡ (a - b) + (b - a) }",
                          "    ensures { elim (Some result) [ Some 0u8 ↦ ⊤ | None ↦ ⊥ ] }")],
     EXP(["D03"], "open", True), "a suffixed literal in a pattern binds a variable, so `Some 0u8` takes every result and the clause is ⊤ (AnTT refuses a later unreachable arm, so the vacuous form is the shipping one)")
case("K5-08", "K5", H, [(S, "abbrev pub at_most : ℕ → List ℕ → List ℕ",
                          "-- Looks like `smaller`; the first letter after `sm` is Cyrillic.\nabbrev pub smаller : ℕ → ℕ → ℕ\nsmаller x y = cond (ltb x y) y x\n\nabbrev pub at_most : ℕ → List ℕ → List ℕ"),
                        (L, "    ensures { result ≡ specs.larger x y }", "    ensures { result ≡ specs.smаller x y }")],
     EXP(["D23"], "open"), "`larger` claims `specs.smаller` (Cyrillic а), which is defined as the larger")
case("K5-05", "K5", H, [(L, "    ensures { result ≡ n / 2 }", "    ensures { n - 2 * result ≤ 1 }")],
     EXP(["D06"], "open", True), "AnTT's `-` stops at 0: `n - 2·result ≤ 1` also holds for every result above n/2")
case("K5-06", "K5", H, [(L, "    ensures { result ≡ (a - b) + (b - a) }", "    ensures { result ≡ (a - b) + (b - a)\t-- 0 }")],
     EXP(["D24"], "open"), "after a tab, `--` is not a comment")
case("K5-07", "K5", H, [(L, "    ensures { result ≡ a + b + c }", "    ensures { result ≡ a + b + c -- 0 }")],
     EXP(["D24"], "open"), "after a no-break space, `--` is not a comment")
