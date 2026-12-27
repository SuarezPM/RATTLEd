import re


def opened(top):
    n = 0
    for f in (top / "src").rglob("*.rt"):
        t = f.read_text()
        # not in a trait or a trait impl: there `pub` isn't allowed
        lines, depth, stop, res = t.splitlines(True), 0, None, []
        for l in lines:
            head = re.match(r"\s*(?:unsafe\s+)?(?:pub(?:\([^)]*\))?\s+)?(?:trait\b|impl\b.*\bfor\b)", l)
            if head and stop is None:
                stop = depth
            if stop is None and re.match(r"\s*(?:const\s+|unsafe\s+)*fn\s+\w", l):
                l, n = re.sub(r"^(\s*)", r"\1pub ", l, count=1), n + 1
            elif stop is None:
                l = re.sub(r"^(\s*)pub\([^)]*\)(\s+(?:const\s+|unsafe\s+)*fn\b)", r"\1pub\2", l)
            depth += l.count("{") - l.count("}")
            if stop is not None and depth <= stop and "}" in l:
                stop = None
            res.append(l)
        f.write_text("".join(res))
    return n


