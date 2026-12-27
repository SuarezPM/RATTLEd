"""The helpers of step 3, whose statement is ours: on this input the function does not give that result."""
import json, re


# `Vec<&[u8]>`: a clause sees the slices through `now`
SLICES = {"split_into": "map (λ c. c.now) %s", "codings_of": "map (λ c. c.now) %s"}


class No(Exception): pass


def antt(text, mod):
    """An AnTT term for what `{:?}` printed."""
    toks = re.findall(r'"(?:\\.|[^"\\])*"|-?\d+|\w+|[\[\](){},:]', text); at = 0
    def peek(): return toks[at] if at < len(toks) else ""
    def take(want=None):
        nonlocal at
        t = peek(); at += 1
        if not t: raise No("the text is cut: " + text[:60])  # without this a list that never closes grew until memory was full (27 December)
        if want and t != want: raise No(text[:80])
        return t
    def many(end):
        xs = []
        while peek() != end:
            xs.append(term())
            if peek() == ",": take()
        take(end); return xs
    def term():
        t = take()
        if t.lstrip("-").isdigit():
            if t[0] == "-": raise No("negative")
            return t
        if t.startswith('"'):
            b = json.loads(t).encode(); return "[ " + ", ".join(map(str, b)) + " ]" if b else "[]"
        if t == "[": xs = many("]"); return "[ " + ", ".join(xs) + " ]" if xs else "[]"
        if t == "(": xs = many(")"); return "tt" if not xs else "(" + ", ".join(xs) + ")"
        if t in ("true", "false", "None"): return t
        if peek() == "{":
            take(); fs = []
            while peek() != "}":
                n = take(); take(":"); fs.append(f"{n} = {term()}")
                if peek() == ",": take()
            take("}"); return "record { " + "; ".join(fs) + " }"
        head = t if t in ("Some", "Ok", "Err") else f"types.{t}"
        if peek() == "(": take(); return "(" + head + " " + " ".join(many(")")) + ")"
        return head
    r = term()
    if at != len(toks): raise No(text[:80])
    return r


def answers(t):
    return {int(k): v for k, v in re.findall(r"^(\d+)=(.*)$", t, re.M)}


def helper(name, case, base, bad, mod, control=False):
    """With `control`, the same about the original's own answer: that has to be refused."""
    setup, call, see = case
    b, o = answers(bad), answers(base)
    lets, parts = [], []
    for k in b:
        if b[k] == o.get(k): continue
        e = see[k]; cut = re.fullmatch(r"&([\w.]+)\[\.\.([\w.]+)\]", e)
        if cut: e = f"(take {cut[2]} {cut[1]})"
        elif "(" in e: lets.append(f"let o{k} = {e};"); e = f"o{k}"  # what a call gives can't stand in a clause
        if e == "g.y":  # a clause sees a GHash as its two numbers
            parts.append(("g.1", f"specs.block_of_words {antt((o if control else b)[k], mod)}")); continue
        parts.append((SLICES.get(call.split("(")[0], "%s") % e, antt((o if control else b)[k], mod)))
        if lets and re.search(r"\.finish\(", lets[-1]): break
    if not parts: raise No("nothing to compare")
    body = list(setup) + [f"let r = {call};" if any(re.match(r"&?r\b", s) for s in see) else f"{call};"] + lets
    goal = " → ".join(f"({e} ≡ {v})" for e, v in parts) + " → ⊥"
    body.append(f"prove! {{ {goal} }};")
    # what can't be dropped is given back
    back = []
    for m, t in re.findall(r"let (?:mut )?(\w+) = (Decoder|Request|Sealer|Opener|Sha256|Sha512|Sha384|State512|HmacSha256|Poly1305|GHash|Aes128Gcm|Aes256Gcm|Aes)\b", "; ".join(setup)):
        if not re.search(rf"\b{m}\.(?:finish|into_\w+)\(|\({m}\)", "; ".join([call] + see)): back.append((m, t))
    if "r.encrypt_block" in " ".join(see): back.append(("r", "Aes"))
    if "Opened {" in base + bad: back.append(("r", "Result<Opened, OpenError>"))
    body[-1] = body[-1].rstrip(";") + ";"
    if back: body.append(back[0][0] if len(back) == 1 else "(" + ", ".join(m for m, _ in back) + ")")
    gives = "" if not back else " -> " + (back[0][1] if len(back) == 1 else "(" + ", ".join(t for _, t in back) + ")")
    return "#[allow(unused)]\npub fn %s()%s\n{\n    %s\n}\n" % (name, gives, "\n    ".join(body))
