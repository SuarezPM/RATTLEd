"""pbw.session batch helpers: record names, answer composition and error attribution (pure, no Bazel)."""
from pbw import probe, session

LIB = """from Rattle.a.crate.needs use max-needs
from std.Path use refl

max = record { returns = λ known. grind_qf }
"""


def test_needs_function():
    assert session.needs_function("needs.base64-symbol-needs") == "base64-symbol"
    assert session.needs_function(None) is None


def test_compose_spans_and_attribution():
    pending = {"max": ["record", 4, [probe.GOAL]], "min": ["open", [probe.GOAL, "returns-then-x-clause-pbw_probe"]]}
    text = probe.compose_answers(LIB, pending, "a", "omega")
    spans = session.spans_of(text, LIB, pending)
    L = text.split("\n")
    (_, a, _), = spans["max"]
    assert f"{probe.GOAL} = λ known. absurd (omega);" in L[a - 1]
    assert len(spans["min"]) == 2
    _, b, _ = spans["min"][1]
    assert L[b - 1].startswith("pub min-returns-then-x-clause-pbw_probe {𝓁} ")
    r = {"passed": False, "errors": [{"file": "proofs/Lib.antt", "line": b + 1, "message": "x", "missing_fields": [], "function": None}]}
    assert session.attribute(r, spans) == ({"min"}, False)
    r = {"passed": False, "errors": [{"file": "src/lib.rt", "line": 3, "message": "y", "missing_fields": [], "function": None}]}
    assert session.attribute(r, spans) == (set(), True)
    assert session.attribute({"passed": True, "errors": []}, spans) == (set(), False)


def test_level_binder_in_module_header():
    lib = "mod proofs {𝓁} ⦃this_target : ThisTarget⦄ where\nfrom std.Path use refl\n"
    t = probe.insert_answer(lib, "f", "c", "omega")
    assert f"pub f-{probe.GOAL} : f-{probe.GOAL}-goal {{𝓁}}" in t


def test_pending_answer_all_exit_goals():
    from pathlib import Path
    from pbw import devout
    r = devout.parse((Path(__file__).parent / "fixtures/dev/f-tactic-open.txt").read_text())
    a = probe.pending_answer(r, "base64-decode")
    assert a[0] == "open" and len(a[1]) >= 2 and all(probe.is_probe_goal(g) for g in a[1])


def test_test_code_modules(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "lib.rt").write_text("pub mod a;\n#[cfg(test)]\nmod tests;\n#[cfg(test)] mod more { }\n")
    assert session.test_modules(tmp_path) == {"tests", "more"}


def test_record_answer_in_another_proofs_file(tmp_path):
    from pbw import probe
    (tmp_path / "proofs").mkdir()
    (tmp_path / "proofs" / "Lib.antt").write_text("from std.Path use refl\n")
    (tmp_path / "proofs" / "Root.antt").write_text("x\nroot = record {\n  a = b;\n}\n")
    bases = probe.read_proofs(tmp_path)
    r = {"errors": [{"file": "proofs/Root.antt", "line": 2, "message": "m", "record": "root-needs",
                     "missing_fields": [probe.GOAL], "function": None}], "open_goals": []}
    a = probe.pending_answer(r, "root")
    assert a == ["record", 2, [probe.GOAL], "proofs/Root.antt"]
    texts = probe.compose_answers(bases, {"root": a}, "c", "omega")
    assert probe.GOAL in texts["proofs/Root.antt"] and texts["proofs/Lib.antt"] == bases["proofs/Lib.antt"]
    spans = session.spans_of(texts, bases, {"root": a})
    assert spans == {"root": [("proofs/Root.antt", 2, 2)]}
    err = {"passed": False, "errors": [{"file": "../x+/c/proofs/Root.antt", "line": 2, "message": "e", "missing_fields": [], "function": None}]}
    assert session.attribute(err, spans) == ({"root"}, False)
    probe.write_proofs(tmp_path, texts, bases)
    probe.restore_proofs(tmp_path, bases)
    assert probe.read_proofs(tmp_path) == bases


def test_a_large_crate_is_probed_in_batches(tmp_path, monkeypatch):
    """`.dev` prints at most 100 errors, so a batch of more functions says nothing of the rest, which then went one by one (jattle: hours)."""
    import re
    n = 150
    src = tmp_path / "src"
    src.mkdir(), (tmp_path / "proofs").mkdir()
    (src / "lib.rt").write_text("".join(f"#[total]\npub fn f{i}(a: u8) -> u8\n    ensures {{ result ≡ a }}\n{{\n    a\n}}\n" for i in range(n)))
    (tmp_path / "proofs" / "Lib.antt").write_text("pub from Rattle.core.specs.Lemmas.Auto use auto as default_tactic\n")

    class Fake:
        def __init__(self, job):
            self.runs, self.last = 0, ""

        def dev(self, only=None):
            self.runs += 1
            asked = re.findall(r"fn (f\d+)\(a: u8\) -> u8\n    ensures \{ result ≡ a \}\n    ensures pbw_probe", (src / "lib.rt").read_text())
            lib = (tmp_path / "proofs" / "Lib.antt").read_text().split("\n")
            errors, goals = [], []
            for g in asked:
                at = next((i + 2 for i, l in enumerate(lib) if l.startswith(f"pub {g}-{probe.GOAL} ")), None)
                if at is None:
                    goals.append({"function": g, "name": probe.GOAL})
                    errors.append({"file": None, "line": None, "message": f"`{g}` has goals that its tactic doesn't prove", "missing_fields": [], "function": g, "record": None})
                elif g == "f7":  # a goal that the first run hadn't named: this function alone is in doubt
                    errors.append({"file": None, "line": None, "message": f"`{g}` has goals that its tactic doesn't prove", "missing_fields": [], "function": g, "record": None})
                elif not (g == "f149" and "omega" in lib[at - 1]):  # one contract says nothing
                    errors.append({"file": "proofs/Lib.antt", "line": at, "message": "`grind (h a)`; a type nests over 64 deep and was not read", "missing_fields": [], "function": None, "record": None})
            return {"passed": not errors, "errors": errors[:100], "open_goals": goals[:100]}

        def shutdown(self):
            pass

    monkeypatch.setattr(session, "Session", Fake)
    r = session.probe_crate({"crate_dir": str(tmp_path), "root": str(tmp_path), "crate": "c"})
    got = {o["goal"]: o["status"] for o in r["obs"]}
    assert len(got) == n and list(r["candidates"]) == ["f149"] and sum(s == "open" for s in got.values()) == n - 2
    assert got["f7"] == "error"  # alone too, no tactic saw its goal
    assert r["runs"] < 30
