"""On the host: asks a model about changes of stack/ and has serve4.py judge. usage: ask4.py LIST.json CRATE WORK OUT.jsonl TALKS ROUNDS
LIST has {crate, name, number}. MODEL and EFFORT from the environment."""
import json, os, re, resource, subprocess, sys, tempfile, threading, time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
F = Path(__file__).resolve().parent
resource.setrlimit(resource.RLIMIT_DATA, (3 << 30, 3 << 30))  # a mistake here ends this program and nothing else
sys.path[:0] = [str(F / "stack4/stack"), str(F / "st4")]
from pbw import probe, refusal_agents as ra, refusals, rtscan
from pbw.second_rater import ROLE, language
import proof_controls as pc
from helper import helper, No

todo, crate, WORK, out, talks, ROUNDS = json.load(open(sys.argv[1])), sys.argv[2], Path(sys.argv[3]).resolve(), Path(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
RUNS = os.environ.get("RUNS", "st4/runs.k.jsonl")
folder = F / "stack4/stack" / crate; c = pc.Crate(folder)
planted = {x.number: (p, t, x) for p, t, x in pc.planted(c, ["*"], [], pc.KINDS, ("own", "trait", "none"))}
fns = {k: r for r in json.load(open(F / "fns.json")) if r["crate"] == crate for k in r["changes"]}
def goal_name(f, it):
    """The name that the prover uses: a crate's root gives no prefix, whatever its file is called."""
    n = probe.goal_name(folder, f, it); return n.removeprefix(Path(f).stem + "-") if Path(f) == c.root else n


def strip(text, fn, others):
    """The file without the answers of `fn`, and those answers. A lemma that is only named after the function stays."""
    out, gone, name, indent = [], [], None, 0
    for line in text.split("\n"):
        lead = len(line) - len(line.lstrip()); d = refusals.DECL.match(line)
        if name is not None:
            word = re.split(r"[\s{(:]", line.strip(), maxsplit=1)[0]
            if not line.strip() or lead > indent or word in (name, "unfolding"): gone.append(line); continue
            name = None
        if d and d[2] and refusals.mine(d[3], fn, others) and f"{d[3]}-goal" in line:
            name, indent = d[3], lead; gone.append(line); continue
        out.append(line)
    return "\n".join(out), "\n".join(gone).strip()


functions = {goal_name(f, it) for f in probe.sources(folder)[1] for it in rtscan.scan_text(f.read_text(), str(f))}
rows = [json.loads(l) for l in open(F / RUNS)]; base = {x["name"]: x for x in rows if x["number"] == 0 and x["crate"] == crate}; ran = {x["number"]: x for x in rows if x["number"] and x["crate"] == crate}
CERT = Path(os.environ["CERT"]).resolve() if "CERT" in os.environ else None  # another session, on `crypto/aes`, for the helpers of `Gcm`
calls, lock, n = [], threading.Lock(), 0
stop = threading.Event()


class Talk:
    def __init__(self):
        self.dir = tempfile.TemporaryDirectory(prefix="asked-"); role = Path(self.dir.name) / "system.md"; role.write_text(ROLE + language())
        self.p = subprocess.Popen(["claude", "-p", "--model", os.environ["MODEL"], "--effort", os.environ["EFFORT"], "--tools", "", "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence", "--verbose",
                                   "--input-format", "stream-json", "--output-format", "stream-json", "--system-prompt-file", str(role)], cwd=self.dir.name, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.cost = 0

    def ask(self, text):
        start = time.time()
        self.p.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": text}}) + "\n"); self.p.stdin.flush()
        for line in self.p.stdout:
            j = json.loads(line)
            if j.get("type") == "result": break
        else: raise RuntimeError("the talk ended")
        with lock: calls.append({"usage": j.get("usage"), "cost": round(j["total_cost_usd"] - self.cost, 5), "seconds": round(time.time() - start, 1)})
        self.cost = j["total_cost_usd"]
        if j.get("is_error"):
            if "limit" in str(j.get("result")).lower(): stop.set()
            raise RuntimeError("asked: " + str(j.get("result"))[:200])
        return json.dumps({"type": "text", "part": {"text": j["result"]}})

    def close(self):
        self.p.stdin.close(); self.p.wait(30); self.dir.cleanup()


def serve(q):
    global n
    work = CERT if CERT and q["kind"] == "cert" else WORK
    with lock: n += 1; name = f"{os.getpid()}-{n:05d}.json"
    t = work / "req" / (name + ".tmp"); t.write_text(json.dumps(q, ensure_ascii=False)); t.rename(work / "req" / name)
    for _ in range(9000):
        if (work / "res" / name).exists(): return json.loads((work / "res" / name).read_text())
        time.sleep(0.1)
    raise TimeoutError(name)


def cases(k, x=None, b=None, first=0):
    """The helpers of a change: (case, source, control source, what was seen)."""
    r = fns[k]; x = x or ran[k]; b = b or base[x["name"]]; mod = "aes-" if CERT else "" if folder / r["file"] == c.root else Path(r["file"]).stem + "-"
    found = []
    for i, bad in x["differs"].items():
        if bad.startswith(("stops", "hang")): continue
        case, good = b["cases"][int(i)], b["base"][i]; name = f"strength_w_{k}_{int(i) + first}"
        try: found.append((name, mod + name, helper(name, case, good, bad, mod), helper(name, case, good, bad, mod, True), f"{'; '.join(case[0])} {case[1]}\n  the original gave: {good[:700]}\n  the changed one:   {bad[:700]}"))
        except No: pass
    return found


BAD = re.compile(refusals.BANNED.pattern + r"|\bsorry\b|strength_(?!w_)|-prove-goal\s*(?:\{[^}]*\}\s*)?=")
def cert(h, a, control=False):
    name, full, src, ctl, _ = h; g = lambda x: str(a.get(x) or "").strip(); body = g("body").replace("HELPER", full)
    body = re.sub(rf"^(?:{re.escape(full)}-prove\s+)?", "", body)
    text = g("lemmas").replace("HELPER", full) + f"\n\npub {full}-prove {{𝓁}} : {full}-prove-goal {{𝓁}}\n" + (f"unfolding {g('unfolding').replace(',', ' ')}\n" if g("unfolding") else "") + f"{full}-prove {body}\n"
    return serve({"kind": "cert", "file": "src/aes.rt" if CERT else fns[int(name.split('_')[2])]["file"], "name": name, "full": full, "source": ctl if control else src,
                  "imports": f"from Rattle.{'aes' if CERT else c.name}.crate.needs use {full}-prove-goal\n" + g("imports").replace("HELPER", full), "text": text})


def solve(item, known):
    k = item["number"]; p, text, ch = planted[k]; row = {**item, "model": os.environ["MODEL"], "effort": os.environ["EFFORT"]}
    hs = cases(k)
    for a in known:  # an answer that served another change of this function
        for h in hs[:3]:
            if cert(h, a)["status"] == 0 and cert(h, a, True)["status"] == 1: return {**row, "answer": "forbidden", "rounds": 0, "case": h[0], "source": h[2], "claim": a}
    it = [i for i in rtscan.scan_text(text, str(p)) if i.line_start <= text[:ch.start].count("\n") + 1 <= i.line_end]
    fn = goal_name(p, it[-1]); old = text[ch.start:ch.end]
    m = {"file": str(p), "start": ch.start, "end": ch.end, "original": old, "replacement": ch.new, "line": text[:ch.start].count("\n") + 1, "goal": fn, "mutant_id": str(k)}
    job = {"crate_dir": str(folder), "crate": c.name, "functions": sorted(functions)}
    texts = {q.relative_to(folder / "proofs").as_posix(): (q.read_text() if q.name == "Invariants.antt" else strip(q.read_text(), fn, functions)[0]) for q in (folder / "proofs").rglob("*.antt")}
    was = "\n\n".join(t for q in sorted((folder / "proofs").rglob("*.antt")) if q.name != "Invariants.antt" for t in [strip(q.read_text(), fn, functions)[1]] if t)
    look = serve({"kind": "crate", "number": k, "files": texts, "nothing": True})
    if look["status"] == 0: return {**row, "answer": "allowed", "rounds": 0, "files": texts, "nothing": look.get("nothing")}
    said = f"{(F / 'ask4.prompt.md').read_text().replace('ROUNDS', str(ROUNDS))}\n\n# The case\n\nCrate `{c.name}`, function `{fn}`.\n\n{ra.material(job, m)}\n\n"
    for j, h in enumerate(hs):
        said += f"=== case {j + 1}, HELPER = `{h[1]}` ===\n{h[4]}\n"
    if hs: said += f"\n=== what the prover says of case 1's helper, without an answer ===\n{serve({'kind': 'cert', 'file': 'src/aes.rt' if CERT else fns[k]['file'], 'name': hs[0][0], 'full': hs[0][1], 'source': hs[0][2]})['text'][:7000]}\n"
    else: said += "We saw no result that differs and can be written down. `forbidden` needs an input of yours.\n"
    said += f"\n=== what the prover says of the changed crate, without this function's old answers ===\n{look['text'][:9000]}\n"
    if was: said += f"\n=== the function's old answers, which fitted the original code ===\nIf the change is allowed, they mostly need little: a fact that got another name or place, or a term that is turned round. They may be given again as they are, with the change.\n{was[:16000]}\n"
    for e in EXAMPLES.get(item["name"], [])[:1] or sum(EXAMPLES.values(), [])[:1]:
        said += f"\n=== an accepted answer to another change of this crate, in `{e['name']}` ===\n{e['source'][:3000]}\n{json.dumps(e['claim'], ensure_ascii=False)[:5000]}\n"
    tried, talk, unknown = [], Talk(), 0
    try:
        for r in range(1, ROUNDS + 1):
            if stop.is_set(): return {**row, "answer": "not asked", "why": "a limit"}
            try: a = ra.answer(talk.ask(said))
            except ValueError as x: tried.append(repr(x)[:200]); said = "That had no JSON object that can be read. Answer again."; continue
            kind = a.get("answer")
            if kind == "forbidden" and hs:
                own = "\n".join(str(a.get(x) or "") for x in ("imports", "lemmas", "unfolding", "body"))
                try: h = hs[int(a.get("case", 1)) - 1]
                except (ValueError, IndexError): said = f"`case` has to be 1 to {len(hs)}."; continue
                if BAD.search(own): why = "The text has something that isn't allowed."
                else:
                    res = cert(h, a); why = res["text"][:9000]
                    if res["status"] == 0:
                        ctl = cert(h, a, True)["status"]; tried.append({"round": r, "kind": kind, "status": 0, "control": ctl})
                        if ctl == 1: return {**row, "answer": "forbidden", "rounds": r, "case": h[0], "source": h[2], "claim": a, "tried": tried}
                        return {**row, "answer": "open", "why": "the control wasn't refused", "tried": tried, "claim": a}
            elif kind == "allowed":
                fs = {q.removeprefix("proofs/"): v for q, v in (a.get("files") or {}).items()}
                if a.get("text") or a.get("imports"):
                    L = (fs.get("Lib.antt") or texts.get("Lib.antt", "")).splitlines(); at = next((i for i, l in enumerate(L) if l.startswith("mod proofs")), -1) + 1
                    fs["Lib.antt"] = "\n".join(L[:at] + [str(a.get("imports") or "")] + L[at:]) + "\n\n" + str(a.get("text") or "") + "\n"
                if refusals.BANNED.search("\n".join(fs.values()).replace(texts.get("Lib.antt", "\0"), "")): why = "The text has something that isn't allowed."
                elif not all(re.fullmatch(r"[\w/]+\.antt", q) for q in fs): why = "Only .antt files of proofs/."
                else:
                    res = serve({"kind": "crate", "number": k, "files": {**texts, **fs}, "nothing": True}); why = res["text"][:9000]
                    if res["status"] == 0: return {**row, "answer": "allowed", "rounds": r, "files": fs, "nothing": res.get("nothing"), "tried": tried}
            elif kind == "case":
                setup = [t for t in [str(a.get("setup") or "").strip()] if t]; see = base[item["name"]]["cases"][0][2]
                res = serve({"kind": "try", "number": k, "case": [setup, str(a.get("call") or "").strip().rstrip(";"), see]})
                g0, g1 = ([x for x in res.get("rows", []) if bool(x["number"]) == t] for t in (False, True)); tried.append({"round": r, "kind": kind, "call": str(a.get("call"))[:300]})
                if not g0 or not g1 or "error" in g0[0] or "error" in g1[0]: said = "That can't be run: " + str([x.get("error") for x in g0 + g1 if "error" in x] or res.get("text"))[:2500]; continue
                if g0[0]["base"].get("0", "stops").startswith(("stops", "hang", "no out")): said = f"The original itself stops there ({g0[0]['base'].get('0', '')[:200]}), so the input doesn't meet `requires`. Choose another."; continue
                new = cases(k, {**g1[0], "name": item["name"]}, g0[0], 1000 + r)
                if not new: said = f"Both give the same there, or a result that can't be written down: {g0[0]['base'].get('0', '')[:500]} and {str(g1[0].get('differs'))[:500]}. Choose another."; continue
                hs += new; h = new[0]; said = f"A new case {len(hs)}, HELPER = `{h[1]}`:\n{h[4]}\n\nThe prover says of its helper, without an answer:\n{serve({'kind': 'cert', 'file': 'src/aes.rt' if CERT else fns[k]['file'], 'name': h[0], 'full': h[1], 'source': h[2]})['text'][:5000]}\n\nAnswer it, or choose otherwise."; continue
            else:
                unknown += 1; tried.append({"round": r, "kind": str(kind), "why": str(a.get("why"))[:300]})
                if unknown >= 4: break
                said = f"You have {ROUNDS - r} answers left, and we run each of them. Send a draft now, `forbidden`, `allowed` or `case`, with `?name` holes where you don't know a term: the prover's answer will show you the types and the facts."; continue
            tried.append({"round": r, "kind": kind, "case": a.get("case"), "why": why[:300]})
            said = f"It was refused.\n\n{why}\n\nAnswer again, with one JSON object."
        return {**row, "answer": "open", "rounds": len(tried), "tried": tried}
    finally: talk.close()


EXAMPLES = defaultdict(list)
for f in sorted(F.glob("L.[bcdef]-*.jsonl")):
    for x in map(json.loads, f.open()):
        if x["crate"] == crate and x["answer"] == "forbidden" and x.get("claim"): EXAMPLES[x["name"]].append(x)


def group(items):
    known = []
    for e in EXAMPLES.get(items[0]["name"], []):
        if e["claim"] not in known and len(known) < 4: known.append(e["claim"])
    for x in items:
        if stop.is_set(): return
        try: r = solve(x, known)
        except Exception as e: r = {**x, "answer": "failed", "why": repr(e)[:400]}
        if r["answer"] == "forbidden" and r["rounds"]: known.insert(0, r["claim"])
        with lock:
            print(x["name"], x["number"], "=>", r["answer"], r.get("rounds"), str(r.get("why") or "")[:120], f"${sum(q['cost'] for q in calls):.2f}", flush=True)
            with out.open("a") as h: h.write(json.dumps(r, ensure_ascii=False) + "\n")


have = {json.loads(l)["number"] for l in out.open()} if out.exists() else set()
by = defaultdict(list)
for x in todo:
    if x["crate"] == crate and x["number"] not in have: by[x["name"]].append(x)
with ThreadPoolExecutor(talks) as pool: list(pool.map(group, by.values()))
with open(str(out) + ".calls", "a") as h: h.write("".join(json.dumps(q) + "\n" for q in calls))
(WORK / "req" / "stop").write_text("")
print("end", len(calls), "calls", f"${sum(q['cost'] for q in calls):.2f}")
