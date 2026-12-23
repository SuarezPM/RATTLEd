"""AnTT token lexer for clause bodies and specs (PB-FR-001).

AnTT splits names only at whitespace and brackets: `a+b` and `x∷[]`'s `x∷` are single names, while
`a + b` is three tokens. Brackets ( ) [ ] { } and `,` `;` are always their own tokens; a `.` joins a path.
"""
import re

BRACKETS = set("()[]{},;")
COMMENT = re.compile(r"--[^\n]*|\{-.*?-\}", re.S)


def tokens(text: str) -> list[str]:
    text = COMMENT.sub(" ", text)
    out, cur = [], []
    for ch in text:
        if ch.isspace() or ch in BRACKETS:
            if cur:
                out.append("".join(cur))
                cur = []
            if ch in BRACKETS:
                out.append(ch)
        else:
            cur.append(ch)
    if cur:
        out.append("".join(cur))
    return out


OPERATORS = {"+", "-", "*", "/", "%", "^", "<", "≤", "≡", "≢", "→", "×", "∷", "++", "&&", "||", "<ℤ", "+ℤ", "-ℤ", "*ℤ", "≤ℤ", ">", "≥", "↦", "|", ":", "=", "λ", "∙", "⊎", "↔"}


def glued_operator(tok: str) -> str | None:
    """A token that hides an operator without spaces, e.g. `a+b`, `x∷xs`, `n-1`; returns the operator."""
    if tok in OPERATORS or len(tok) < 2:
        return None
    for op in sorted(OPERATORS, key=len, reverse=True):
        if op in ("-", "|", ":", "=", "λ", ">", "<") :
            continue  # dashes join names (`length-append`); ':' and '=' appear in record/let syntax
        idx = tok.find(op)
        if 0 < idx < len(tok) - len(op) + 1 and idx + len(op) <= len(tok) and (idx > 0):
            left, right = tok[:idx], tok[idx + len(op):]
            if left and (right or op == "∷"):
                return op
    return None


def names(text: str) -> list[str]:
    return [t for t in tokens(text) if t not in BRACKETS and t not in OPERATORS and not t.isdigit()]
