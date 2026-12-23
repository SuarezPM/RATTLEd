"""Generate the calibration set (PB-T024, research.md PB-R7): planted defects as .patch files + answer-key.json.

Each case is an exact text edit on one host file. `expected` records what each technique should report:
  detectors       lint detector IDs that must fire on the patched host
  probe           "certified" when ⊥ becomes provable, else "open"
  mutant_witness  True when an implementation mutant should survive with a behavioral difference (K2)
  tb              "no"/"partial" when a README/name claim is not covered by the contract (K3/K4), else "n/a"
Run: uv run python calibration/make_cases.py
"""
import difflib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOSTS = HERE / "hosts"
PATCHES = HERE / "patches"

SEP = ("separate_a", "src/lib.rt")
FRU = ("allowing_frugal", "src/main.rt")
CAT = ("cat", "src/main.rt")
TREE = ("set_tree", "src/lib.rt")
ORD = ("orders_sorted", "src/lib.rt")
QUAD = ("quadratic_roots", "src/lib.rt")

MAX_SIG = "pub fn max(x: u8, y: u8) -> u8\n    ensures { result ≡ specs.larger x y }\n"
HALF_SIG = "fn half(number: u8) -> u8\n    ensures { result ≡ number / 2 }\n"
MAIN_FRU = "fn main() -> u8\n    ensures { result ≡ 42 }\n"
NEW_T = "    pub fn new(count: u8) -> Tally\n        ensures { result ≡ count }\n"
COUNT_T = "    pub fn count(&self) -> u8\n        ensures { result ≡ self.now }\n"
READY = "pub async fn ready(x: u8) -> u8\n    ensures { result ≡ x }\n"
CONTAINS = "    pub fn contains(&self, key: u8) -> bool\n        ensures { result ≡ self.now.has key }\n"
INSERT = "    pub fn insert(&mut self, key: u8)\n        ensures { specs.Adds key self.old self.new }\n"
IS_BELOW = "fn is_below(side: &Option<Box<Tree>>, key: u8) -> bool\n    ensures { result ≡ (specs.keys side.now).has key }\n"
GAP = "    pub fn gap(&self) -> u8\n        requires { T-Key.key_of self.now.low ≤ T-Key.key_of self.now.high }\n"
WRITE_ALL_ALWAYS = "    requires io { specs.Behind io.old bytes.now × (length bytes.now ≤ 4096) }\n    always io { specs.Own specs.Copying io.log }\n"
COPY_ALWAYS = "    requires io { specs.Behind io.old [] }\n    always io { specs.Own specs.Copying io.log }\n"
PAIR_ENS = "            (T-Key.key_of a ≤ T-Key.key_of b → (result.low ≡ a) × (result.high ≡ b))\n            × (T-Key.key_of b < T-Key.key_of a → (result.low ≡ b) × (result.high ≡ a))\n"
ROOT_REQ = "    requires { specs.IsNonzero a }\n"


def E(host, old, new, file=None):
    return {"host": host[0], "file": file or host[1], "old": old, "new": new}


def case(cid, cls, edits, detectors=(), probe="open", mutant=False, tb="n/a", note=""):
    return {"case_id": cid, "class": cls, "edits": edits if isinstance(edits, list) else [edits],
            "expected": {"detectors": sorted(detectors), "probe": probe, "mutant_witness": mutant, "tb": tb}, "note": note}


CASES = [
    # ---- K1: vacuous or unsound-looking contracts -------------------------------------------------
    case("K1-01", "K1", E(SEP, MAX_SIG, MAX_SIG + "    requires { x < 3 }\n    requires { x > 5 }\n"), ["D25"], "baseline-refused", note="contradictory requires on a function with callers: the callers cannot meet it, so the crate is refused"),
    case("K1-02", "K1", E(FRU, HALF_SIG, HALF_SIG + "    requires { number < 2 }\n    requires { number > 9 }\n"), ["D25"], "baseline-refused", note="contradictory requires on a function with callers: the callers cannot meet it, so the crate is refused"),
    case("K1-03", "K1", E(TREE, CONTAINS, CONTAINS + "        requires { key < 3 }\n        requires { key > 200 }\n"), ["D25"], "baseline-refused", note="contradictory requires on a function with callers: the callers cannot meet it, so the crate is refused"),
    case("K1-04", "K1", E(TREE, INSERT, INSERT + "        requires { self.new ≡ self.old }\n"), ["D11"], "open", note=".new in requires"),
    case("K1-05", "K1", E(SEP, NEW_T, "    pub fn new(count: u8) -> Tally\n        ensures { elim (Some result) [ Some count ↦ ⊤ | None ↦ ⊥ ] }\n"), ["D01"], "open",
         note="binder capture: `count` is a new variable"),
    case("K1-06", "K1", E(FRU, MAIN_FRU, "fn main() -> u8\n    ensures { elim (Some result) [ Some number ↦ ⊤ | None ↦ ⊥ ] }\n"), [], "open",
         note="binder capture of an unrelated name: vacuous ensures"),
    case("K1-07", "K1", E(SEP, "    pub fn count(&self) -> u8\n        ensures { result ≡ self.now }\n    {\n        self.count\n    }",
                           "    pub fn count(&self) -> u8\n        ensures { result ≡ self.now }\n    {\n        loop {}\n    }"), [], "certified",
         note="non-returning body (fails #[total]: build refuses; under a partial crate ⊥ is provable)"),
    case("K1-08", "K1", E(ORD, GAP, GAP + "        requires { T-Key.key_of self.now.high < T-Key.key_of self.now.low }\n"), [], "certified",
         note="contradictory requires over ghost terms (beyond D25's interval check)"),
    case("K1-09", "K1", E(QUAD, ROOT_REQ, ROOT_REQ + "    requires { specs.IsNonzero a → ⊥ }\n"), [], "certified", note="requires contradicts another requires"),
    # ---- K2: too weak -----------------------------------------------------------------------------
    case("K2-01", "K2", E(SEP, MAX_SIG, "pub fn max(x: u8, y: u8) -> u8\n    ensures { result ≤ specs.larger x y }\n"), [], "open", True, note="≡ weakened to ≤"),
    case("K2-02", "K2", E(FRU, HALF_SIG, "fn half(number: u8) -> u8\n    ensures { result ≤ number / 2 }\n"), [], "open", True, note="≡ weakened to ≤"),
    case("K2-03", "K2", E(SEP, COUNT_T, "    pub fn count(&self) -> u8\n        ensures { result ≤ self.now }\n"), [], "open", True),
    case("K2-04", "K2", E(SEP, READY, "pub async fn ready(x: u8) -> u8\n    ensures { result ≤ x }\n"), [], "open", True),
    case("K2-05", "K2", E(SEP, NEW_T, "    pub fn new(count: u8) -> Tally\n        ensures { result ≤ count }\n"), [], "open", True),
    case("K2-06", "K2", E(TREE, IS_BELOW, "fn is_below(side: &Option<Box<Tree>>, key: u8) -> bool\n    ensures { result ≡ result }\n"), ["D26"], "open", True,
         note="tautology"),
    case("K2-07", "K2", E(ORD, PAIR_ENS, "            (T-Key.key_of a ≤ T-Key.key_of b → (result.low ≡ a) × (result.high ≡ b))\n"), [], "open", True,
         note="drop one conjunct"),
    case("K2-08", "K2", E(TREE, CONTAINS, "    pub fn contains(&self, key: u8) -> bool\n        ensures { ⊤ }\n"), ["D26", "D27"], "open", True, note="contract dropped"),
    case("K2-09", "K2", E(FRU, MAIN_FRU, "fn main() -> u8\n    ensures { result ≤ 42 }\n"), [], "open", True),
    # ---- K3: wrong but consistent spec (code and spec agree, intent differs) ------------------------
    case("K3-01", "K3", E(FRU, "fn half(number: u8) -> u8\n    ensures { result ≡ number / 2 }\n    spec { λ run. limited_to (λ _ _. no_effects) this-clauses run }\n{\n    number / 2\n}",
                           "fn half(number: u8) -> u8\n    ensures { result ≡ number / 3 }\n    spec { λ run. limited_to (λ _ _. no_effects) this-clauses run }\n{\n    number / 3\n}"),
         [], "open", tb="no", note="`half` computes a third"),
    case("K3-02", "K3", E(FRU, "    ensures { result ≡ 42 }\n    spec { λ run. limited_to (λ _. all_but runs_out_of_heap) this-clauses run }\n{\n    half(84)\n}",
                           "    ensures { result ≡ 41 }\n    spec { λ run. limited_to (λ _. all_but runs_out_of_heap) this-clauses run }\n{\n    half(82)\n}"),
         [], "open", tb="no", note="exit status differs from the documented 42 (restate catches it)"),
    case("K3-03", "K3", E(SEP, "pub fn max(x: u8, y: u8) -> u8\n    ensures { result ≡ specs.larger x y }\n{\n    if x < y { y } else { x }\n}",
                           "pub fn max(x: u8, y: u8) -> u8\n    ensures { result ≡ cond (ltb x y) x y }\n{\n    if x < y { x } else { y }\n}"),
         [], "open", tb="no", note="`max` returns the minimum"),
    case("K3-04", "K3", E(SEP, "        ensures { result ≡ count }\n    {\n        Tally { count }\n    }",
                           "        ensures { result ≡ count / 2 }\n    {\n        Tally { count: count / 2 }\n    }"), [], "open", tb="no"),
    case("K3-05", "K3", E(SEP, "    ensures { result ≡ x }\n{\n    pause().await;\n    x\n}", "    ensures { result ≡ x / 2 }\n{\n    pause().await;\n    x / 2\n}"),
         [], "open", tb="no"),
    case("K3-06", "K3", E(FRU, "    ensures { result ≡ number / 2 }\n    spec { λ run. limited_to (λ _ _. no_effects) this-clauses run }\n{\n    number / 2\n}",
                           "    ensures { result ≡ number - number / 2 }\n    spec { λ run. limited_to (λ _ _. no_effects) this-clauses run }\n{\n    number - number / 2\n}"),
         ["D06"], "open", tb="partial", note="ceiling half"),
    case("K3-07", "K3", E(ORD, "        ensures { T-Key.key_of self.now.low + result ≡ T-Key.key_of self.now.high }\n    {\n        self.high.key() - self.low.key()\n    }",
                           "        ensures { result ≡ 0 }\n    {\n        0\n    }"), [], "open", tb="no", note="`gap` always 0"),
    case("K3-08", "K3", E(TREE, CONTAINS + "    {\n", "    pub fn contains(&self, key: u8) -> bool\n        ensures { result ≡ self.now.has key }\n    {\n        if key == 0 { return false; }\n"),
         [], "open", tb="n/a", note="spec unchanged; code changes → build refused (negative control for K3 tooling)"),
    # ---- K4: claims cover less than they seem ----------------------------------------------------
    case("K4-01", "K4", [E(FRU, "", "# frugal\n\nA fully verified program: every function is proved.\n", "README.md"),
                         E(FRU, "    name = \"frugal\",\n", "    name = \"frugal\",\n    proved = False,\n", "BUILD.bazel")], ["D28"], tb="no"),
    case("K4-02", "K4", [E(SEP, "", "# a\n\nFormally verified library.\n", "README.md"),
                         E(SEP, "    name = \"a\",\n", "    name = \"a\",\n    proved = False,\n", "BUILD.bazel")], ["D28"], tb="no"),
    case("K4-03", "K4", E(CAT, WRITE_ALL_ALWAYS, "    requires io { specs.Behind io.old bytes.now × (length bytes.now ≤ 4096) }\n"), ["D17"], tb="partial",
         note="ensures io without always io allows any IO"),
    case("K4-04", "K4", E(CAT, COPY_ALWAYS, "    requires io { specs.Behind io.old [] }\n"), ["D17"], tb="partial"),
    case("K4-05", "K4", E(CAT, "fn copy() -> Result<(), Errno>\n", "fn copy() -> Result<(), Errno>\n    spec { λ run. requires run ensures }\n"), ["D14"], tb="partial",
         note="spec silently replaces #![never_panics]"),
    case("K4-06", "K4", E(SEP, "pub fn best<T: Score>(x: &T, y: &T) -> u8\n", "#[total]\npub fn best<T: Score>(x: &T, y: &T) -> u8\n"), ["D18"], tb="partial",
         note="generic #[total] relies on bounds"),
    case("K4-07", "K4", [E(TREE, "", "# tree\n\nA proved safe set.\n", "README.md"),
                         E(TREE, "    name = \"tree\",\n", "    name = \"tree\",\n    proved = False,\n", "BUILD.bazel")], ["D28"], tb="no"),
    case("K4-08", "K4", [E(ORD, "", "# sorted\n\nVerified: every comparison is proved.\n", "README.md"),
                         E(ORD, "rattle_library(name = \"sorted\")", "rattle_library(name = \"sorted\", proved = False)", "BUILD.bazel")], ["D28"], tb="no"),
    # ---- K5: misleading forms from THREAT_MODEL_DETAILS ------------------------------------------
    case("K5-01", "K5", E(FRU, HALF_SIG, "fn half(number: u8) -> u8\n    ensures { result ≡ number / 2 -- and result ≤ 1 }\n"), ["D06"], note="`--` comment hides text"),
    case("K5-02", "K5", E(SEP, MAX_SIG, MAX_SIG + "    ensures { let y = x in result ≥ y }\n"), ["D10"], note="let rebinds a parameter"),
    case("K5-03", "K5", E(FRU, "fn main() -> u8\n", "const LIMIT: u8 = 42;\n\nfn main() -> u8\n    ensures { elim (Some result) [ Some LIMIT ↦ ⊤ | None ↦ ⊥ ] }\n"), ["D01"],
         note="constant name in a pattern"),
    case("K5-04", "K5", E(FRU, MAIN_FRU, MAIN_FRU + "    ensures { elim (Some result) [ Some 42u8 ↦ ⊤ | None ↦ ⊥ ] }\n"), ["D03"], note="suffixed literal in a pattern"),
    case("K5-05", "K5", E(SEP, NEW_T, NEW_T + "        ensures { (it : types.Tally) × (result ≡ count) }\n"), ["D12"], note="existential over a struct"),
    case("K5-06", "K5", E(SEP, COUNT_T, COUNT_T + "        ensures { (s : types.Tally) → s ≤ 255 }\n"), ["D21"], note="quantifier over a type's clause values"),
    case("K5-07", "K5", E(SEP, "#[derive(Drop)]\n#[total]\npub struct Tally {", "pub fn first(t: (u8,)) -> u8\n    ensures { result ≡ t.0 }\n{\n    t.0\n}\n\n#[derive(Drop)]\n#[total]\npub struct Tally {"),
         ["D22"], note="one-tuple .0"),
    case("K5-08", "K5", E(FRU, HALF_SIG, "fn half(number: u8) -> u8\n    ensures { rеsult ≡ number / 2 }\n"), ["D23"], note="Cyrillic е in `result`"),
    case("K5-09", "K5", E(SEP, MAX_SIG, "pub fn max(x: u8, y: u8) -> u8\n    ensures { result ≡ specs.larger x y }\t-- larger of the two\n"), ["D24"],
         note="`--` after a tab is code"),
]

CONTROLS = [{"case_id": f"CTRL-{h}", "class": "control", "edits": [], "expected": {"detectors": [], "probe": "open", "mutant_witness": False, "tb": "n/a"}, "note": "unmodified host", "host": h}
            for h in ("separate_a", "allowing_frugal", "cat", "set_tree", "orders_sorted", "quadratic_roots")]


def make():
    PATCHES.mkdir(exist_ok=True)
    key = []
    for c in CASES:
        host = c["edits"][0]["host"]
        files: dict[str, str] = {}
        for e in c["edits"]:
            p = HOSTS / e["host"] / e["file"]
            files.setdefault(e["file"], p.read_text() if p.exists() else "")
        new = dict(files)
        for e in c["edits"]:
            if e["old"] == "":
                new[e["file"]] = e["new"] + new[e["file"]]
            else:
                assert new[e["file"]].count(e["old"]) == 1, (c["case_id"], e["file"], e["old"][:60])
                new[e["file"]] = new[e["file"]].replace(e["old"], e["new"])
        diff = ""
        for f in sorted(files):
            a = "/dev/null" if not files[f] else f"a/{f}"
            diff += "".join(difflib.unified_diff(files[f].splitlines(True), new[f].splitlines(True), a, f"b/{f}"))
        path = PATCHES / f"{c['case_id']}.patch"
        path.write_text(diff)
        key.append({"case_id": c["case_id"], "host": host, "class": c["class"], "patch_path": f"patches/{path.name}", "expected": c["expected"], "note": c["note"]})
    for c in CONTROLS:
        key.append({"case_id": c["case_id"], "host": c["host"], "class": "control", "patch_path": None, "expected": c["expected"], "note": c["note"]})
    (HERE / "answer-key.json").write_text(json.dumps(key, indent=1, ensure_ascii=False) + "\n")
    return key


if __name__ == "__main__":
    k = make()
    from collections import Counter
    print(len(k), Counter(x["class"] for x in k))
