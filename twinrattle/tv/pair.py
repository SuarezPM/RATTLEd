"""TR-T033: loads both MIRs in one AnTT project (stage0's WORK) and states equalities. Usage: pair.py WORK QUOTED-MIR (from quote.awk)"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

from twinrattle.build_r import ANTT, RATTLE_DIR

work, quoted = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
j = json.loads((work / "antt-project.json").read_text())
own = json.loads((RATTLE_DIR / "logic/generated/antt-project.json").read_text())["mounts"]
j["mounts"] = {k: str(Path(v).resolve()) for k, v in j["mounts"].items()}
j["mounts"]["RattleGenerated"] = str(RATTLE_DIR / "logic/generated")
for k, v in own.items():
    j["mounts"].setdefault(k, str((RATTLE_DIR / "logic/generated" / v).resolve()))
(work / "antt-project.json").write_text(json.dumps(j, indent=1))
src = work / "src"
(src / "TvCompiler.antt").write_text(quoted.read_text())
(src / "TvPair.antt").write_text('''-- The compiler's and the reference's MIR of the same program. Declarations of Build.Mir31672 are what stage 0 printed.
from Build.Mir31672 use value as reference
from Build.TvCompiler use item1, item2, item3, item12, item13
from Prim.Native.Nat use ℕ
from RattleReference.Encoding.BuiltIn use Definition, of_code, of_impl, of_static, of_thread_local, of_type
from native.Bool use eqb
from std.Bool use cond
from std.List use List, [], ◌∷◌
from std.Option use Option, none, some
from std.Path use refl, ◌≡◌
use RattleLanguage.Syntax as M

abbrev pub code_at : ℕ → List Definition → Option M.Function
code_at id [] = none
code_at id (of_code it f ∷ rest) = cond (eqb it id) (some f) (code_at id rest)
code_at id (of_type _ _ ∷ rest) = code_at id rest
code_at id (of_impl _ _ ∷ rest) = code_at id rest
code_at id (of_static _ ∷ rest) = code_at id rest
code_at id (of_thread_local _ _ ∷ rest) = code_at id rest

abbrev pub type_at : ℕ → List Definition → Option M.TypeDefinition
type_at id [] = none
type_at id (of_type it f ∷ rest) = cond (eqb it id) (some f) (type_at id rest)
type_at id (of_code _ _ ∷ rest) = type_at id rest
type_at id (of_impl _ _ ∷ rest) = type_at id rest
type_at id (of_static _ ∷ rest) = type_at id rest
type_at id (of_thread_local _ _ ∷ rest) = type_at id rest

-- A type's table of terms may hold one that nothing names, so types are compared without it.
abbrev pub shape : Option M.TypeDefinition → Option (List (List M.Ty) × M.Repr)
shape none = none
shape (some t) = some (t.variants, t.repr)

abbrev pub signature : Option M.Function → Option (List M.Ty × M.Ty)
signature none = none
signature (some f) = some (f.parameters, f.result)

pub noisy : shape (type_at 31673 reference.definitions) ≡ shape (some item12)
noisy = refl

pub shape_ : shape (type_at 31674 reference.definitions) ≡ shape (some item13)
shape_ = refl

pub add_signature : signature (code_at 31676 reference.definitions) ≡ signature (some item2)
add_signature = refl

pub larger_signature : signature (code_at 31677 reference.definitions) ≡ signature (some item3)
larger_signature = refl
''')
(src / "TvBad.antt").write_text('''-- A negative control, and Rung A on `add` as it stands: both have to be refused.
from Build.Mir31672 use value as reference
from Build.TvCompiler use item2, item3
from Build.TvPair use code_at, shape, signature, type_at
from std.Option use some
from std.Path use refl, ◌≡◌

pub wrong_type : shape (type_at 31673 reference.definitions) ≡ shape (type_at 31674 reference.definitions)
wrong_type = refl

pub add_same_text : code_at 31676 reference.definitions ≡ some item2
add_same_text = refl
''')
lib = src / "Lib.antt"
for m in ("TvCompiler", "TvPair", "TvBad"):
    if f"pub mod {m}\n" not in lib.read_text():
        lib.write_text(lib.read_text().rstrip("\n") + f"\npub mod {m}\n")
for m in ("TvPair", "TvBad"):
    t = time.time()
    r = subprocess.run(["/usr/bin/time", "-f", "%M KiB", str(ANTT), "check", "--no-cache" if "--fresh" in sys.argv else "--step-limit", *([] if "--fresh" in sys.argv else ["400000000000"]), f"src/{m}.antt"],
                       cwd=work, capture_output=True, text=True)
    print(m, "exit", r.returncode, round(time.time() - t, 1), "s", (r.stdout + r.stderr)[-1800:])
