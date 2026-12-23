"""Gates G0–G6 (plan.md §Gates), evaluated from ledgers and data files only."""
import datetime as dt
import json
import shutil
from pathlib import Path

from . import finding, ledger
from .paths import DATA, ROOT, hashes_file

WS = ROOT / "workspaces"
PENDING = "0" * 64
FRAMES = "fe6663a52069eca620675ae3cc4332968747e571b0226b7d8f9f03a14ab6bcf8"
TIMELINE = {"G0": "2026-12-21", "G1": "2027-01-04", "G2": "2027-01-18", "G3": "2027-02-15", "G4": "2027-02-01", "G5": "2027-03-15", "G6": "2027-05-03"}


def _ok_runs(kind_prefix, project=None, ld=None):
    return [r for r in ledger.find(lambda r: r["kind"].startswith(kind_prefix), project, ld) if r["exit_code"] == 0]


def g0(ld=None, data=DATA):
    reasons = []
    hf = data / "toolchain" / "hashes.json"
    h = json.loads(hf.read_text()) if hf.exists() else {}
    for k in ("rattle_sha256", "antt_sha256", "antt_core_sha256"):
        if not h.get(k) or h[k] == PENDING:
            reasons.append(f"hashes.json lacks {k}")
    if not _ok_runs("toolchain.bootstrap", "OR", ld):
        reasons.append("no successful toolchain.bootstrap RunRecord")
    smokes = {r["kind"] for r in _ok_runs("toolchain.smoke", "OR", ld)}
    need = {"toolchain.smoke.cat", "toolchain.smoke.antt", "toolchain.smoke.rattle-help", "toolchain.smoke.x86-run"}
    if not need <= smokes:
        reasons.append(f"missing smoke runs: {sorted(need - smokes)}")
    bad = ledger.verify(ld)
    if bad:
        reasons.append(f"ledger verify: {len(bad)} problems (first: {bad[0]})")
    sbx = [r for r in ledger.find(lambda r: r["kind"] == "selftest.sandbox", "OR", ld) if r["exit_code"] == 0 and r["sandbox"]["profile"] == "bwrap+mem15"]
    if not sbx:
        reasons.append("no sandbox smoke with profile bwrap+mem15")
    mf = data / "corpus" / "manifest.v1.jsonl"
    pinned = [json.loads(line) for line in mf.read_text().splitlines()] if mf.exists() else []
    pinned = [p for p in pinned if p["build_status"] != "upstream-gone"]
    if len(pinned) < 150:
        reasons.append(f"corpus manifest v1 has {len(pinned)} pinned entries (< 150)")
    return reasons


def g1(ld=None, data=DATA):
    reasons = []
    pb = WS / "proved-but-wrong"
    crates = {r.get("metrics", {}).get("crate") for r in ledger.find(lambda r: r["kind"].startswith("pb."), "PB", ld)} - {None}
    if len(crates) < 10:
        reasons.append(f"PB tools ran on {len(crates)} crates (< 10)")
    if not (pb / "results" / "calibration.json").exists():
        reasons.append("PB calibration results missing (results/calibration.json)")
    if not [f for f in finding.all_findings() if f["project"] == "PB" and any(h["to"] == "deduped" for h in f["history"])]:
        reasons.append("no PB finding reached deduped")
    return reasons


def g2(ld=None, data=DATA):
    reasons = []
    tr = WS / "twinrattle"
    if not (tr / "results" / "phase0-coverage.md").exists():
        reasons.append("TR Phase 0 coverage table missing (results/phase0-coverage.md)")
    if not ledger.find(lambda r: r["kind"].startswith("tr.stage0"), "TR", ld):
        reasons.append("no stage0 batch cost RunRecords (kind tr.stage0*)")
    full = [r for r in ledger.find(lambda r: r["kind"] == "tr.diff.batch", "TR", ld) if (r.get("metrics") or {}).get("programs", 0) >= 50 and (r.get("metrics") or {}).get("three_way")]
    if not full:
        reasons.append("no three-way differential batch of >= 50 programs")
    kb = tr / "results" / "kfb-pilot.json"
    if not kb.exists() or json.loads(kb.read_text()).get("rediscovered", 0) < 3:
        reasons.append("known-bug rediscovery pilot < 3/10 (results/kfb-pilot.json)")
    return reasons


def g3(ld=None, data=DATA):
    m = WS / "proved-but-wrong" / "results" / "matrix.jsonl"
    if not m.exists():
        return ["PB results/matrix.jsonl missing"]
    rows = [json.loads(line) for line in m.read_text().splitlines() if line.strip()]
    reasons = []
    incomplete = [r for r in rows if not r.get("excluded") and len(set(r.get("techniques", []))) < 4]
    if incomplete:
        reasons.append(f"{len(incomplete)} PB entries lack all four techniques")
    if not (WS / "proved-but-wrong" / "results" / "kappa.json").exists():
        reasons.append("triage kappa not computed (results/kappa.json)")
    return reasons


def g4(ld=None, data=DATA):
    ok = [r for r in ledger.find(lambda r: (r.get("metrics") or {}).get("frames_sha256") == FRAMES, "RL", ld) if r["exit_code"] == 255]
    return [] if ok else ["no RL run with frames_sha256 = fe6663a5…bcf8 and exit 255"]


def g5(ld=None, data=DATA):
    tv = WS / "twinrattle" / "tv" / "results.jsonl"
    proved = [json.loads(line) for line in tv.read_text().splitlines() if line.strip()] if tv.exists() else []
    proved = [p for p in proved if p.get("status") == "proved" and p.get("nontrivial")]
    if len(proved) >= 20 or (WS / "twinrattle" / "decisions" / "TR-D-pivot.md").exists():
        return []
    return [f"Rung B proved for {len(proved)} non-trivial functions (< 20) and no TR-D-pivot"]


def g6(ld=None, data=DATA):
    reasons = []
    v = [r for r in ledger.find(lambda r: r["kind"] == "rl.verdict", "RL", ld) if r["exit_code"] == 0 and r["verdict"] == "proved" and (r.get("metrics") or {}).get("axioms", 1) == 0]
    if not v:
        reasons.append("no RL proved verdict RunRecord without axioms")
    x = [r for r in ledger.find(lambda r: r["kind"].startswith("rl.x86-run"), "RL", ld) if (r.get("metrics") or {}).get("frames_sha256") == FRAMES]
    if not x:
        reasons.append("no RL x86-run RunRecord matching the frame hash")
    for p in ("PB", "TR"):
        if not ledger.find(lambda r, p=p: r["kind"] == "claims.verify" and r["exit_code"] == 0, p, ld):
            reasons.append(f"{p}: no passing claims.verify RunRecord")
    return reasons


GATES = {"G0": g0, "G1": g1, "G2": g2, "G3": g3, "G4": g4, "G5": g5, "G6": g6}


def check(gate: str, ld=None, data=DATA) -> list[str]:
    return GATES[gate](ld, data)


def status(ld=None, data=DATA) -> str:
    today = dt.date.today()
    lines = [f"# Program status {today.isoformat()}", "", "| Gate | State | Planned | Slip (days) | First reason |", "|---|---|---|---|---|"]
    for g, fn in GATES.items():
        try:
            rs = fn(ld, data)
        except Exception as e:  # missing data counts as FAIL
            rs = [f"error: {e}"]
        planned = dt.date.fromisoformat(TIMELINE[g])
        slip = (today - planned).days if rs else 0
        flag = " ⚠" if slip > 14 else ""
        lines.append(f"| {g} | {'PASS' if not rs else 'FAIL'} | {planned} | {max(slip, 0)}{flag} | {rs[0] if rs else ''} |")
    ooms = [r for r in ledger.find(lambda r: r["lane"] == "heavy" and r["exit_code"] == "oom", ledger_dir=ld)]
    free = shutil.disk_usage(data if Path(data).exists() else "/").free / 1e9
    lines += ["", f"- Heavy-lane OOMs: {len(ooms)}", f"- Disk free: {free:.0f} GB"]
    return "\n".join(lines) + "\n"
