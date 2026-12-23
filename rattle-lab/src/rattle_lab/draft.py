"""`lab finding draft`: render the upstream issue template (research.md §R7)."""
import json

from .paths import DATA, hashes_file

FENCE = "`" * 3


def render(f: dict) -> str:
    h = json.loads(hashes_file().read_text()) if hashes_file().exists() else {}
    dd = f.get("dedupe", {})
    rp = f.get("reproducer", {})
    code = ""
    if rp.get("path"):
        try:
            code = open(rp["path"], encoding="utf-8").read().rstrip()
        except OSError:
            code = f"<see {rp['path']}>"
    tiers = ", ".join(f.get("tiers", []))
    return f"""### Summary
{f['title']}

### Tier
PROVED-claim affected: {'yes' if 'PROVED' in f.get('tiers', []) else 'no'} · Tiers: {tiers or 'n/a'} · Severity: {f['severity']} · Class: {f['class']}

### Reproducer (minimal, {rp.get('lines', '?')} lines)
{FENCE}rattle
{code}
{FENCE}

### Commands (toolchain sha256: rattle={h.get('rattle_sha256', '?')} antt={h.get('antt_sha256', '?')}; upstream {h.get('rattle_commit', '3237c1496')[:9]})
{FENCE}sh
{chr(10).join(f.get('commands', []))}
{FENCE}
**Expected** (per {f.get('oracle', '?')}): {f.get('expected', '?')}
**Observed**: {f.get('observed', '?')}

### Deduplication
- THREAT_MODEL_DETAILS.md: {dd.get('threat_model', '?')}
- reference/README.md known faults: {dd.get('reference_readme', '?')}
- AnTT soundness record: {dd.get('antt_soundness', '?')}
- Existing issues searched: `{dd.get('issues_query', '?')}` → {dd.get('issues_result', '?')}

### Context
Found by the Rattle research program ({f['project']}), RunRecords {', '.join(f.get('run_ids', []))}. Not a security report: Rattle is a research preview.
"""


def write(f: dict, root=None) -> str:
    d = (root or DATA) / "drafts"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{f['finding_id']}.md"
    p.write_text(render(f))
    return str(p)
