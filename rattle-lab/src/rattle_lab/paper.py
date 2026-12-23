"""`lab paper init`: acmart skeleton bound to claims and figures (Art. X)."""
from pathlib import Path

from .paths import ROOT

TITLES = {"PB": "Proved but Wrong: How Verified Rattle Programs Still Go Wrong",
          "TR": "TwinRattle: Differential Testing and Translation Validation of a Verified Compiler's Front End",
          "RL": "Rattloom: Porting Doom to a Verified Systems Language"}

MAIN = r"""\documentclass[sigplan,screen,review,anonymous]{acmart}
\usepackage{siunitx}
\newcommand{\tier}[1]{\textsc{#1}}
\begin{document}
\title{%TITLE%}
\author{Anonymous}
\begin{abstract}
TODO. Every number is generated into the figures folder and included from there; every claim is listed in claims.jsonl.
\end{abstract}
\maketitle
\section{Introduction}
\section{Background: Rattle's trusted base}
\section{Method}
\section{Results}
\section{Threats to validity}
See \texttt{threats.md}.
\section{Related work}
\bibliographystyle{ACM-Reference-Format}
\bibliography{related}
\end{document}
"""

BIB = """% Seeded from sdd/specs/000-orchestrator/research.md §R5. Every entry: % VERIFY before submission.
@misc{rattle2026, title = {Rattle}, author = {{Anthropic}}, year = {2026}, howpublished = {\\url{https://github.com/anthropics/rattle}}} % VERIFY
@inproceedings{csmith, title = {Finding and Understanding Bugs in {C} Compilers}, author = {Yang, Xuejun and Chen, Yang and Eide, Eric and Regehr, John}, booktitle = {PLDI}, year = {2011}} % VERIFY
@article{compcert, title = {Formal Verification of a Realistic Compiler}, author = {Leroy, Xavier}, journal = {CACM}, year = {2009}} % VERIFY
@inproceedings{emi, title = {Compiler Validation via Equivalence Modulo Inputs}, author = {Le, Vu and Afshari, Mehrdad and Su, Zhendong}, booktitle = {PLDI}, year = {2014}} % VERIFY
@inproceedings{tv, title = {Translation Validation}, author = {Pnueli, Amir and Siegel, Michael and Singerman, Eli}, booktitle = {TACAS}, year = {1998}} % VERIFY
"""

FIG_MAKE = """# Every figure/number used by the paper is generated here from ledger data; never hand-typed.
all:
\t@echo "add figure rules; outputs go to figures/*.tex|*.pdf"
"""


def init(project: str, repo: Path) -> list[Path]:
    made = []
    (repo / "paper").mkdir(parents=True, exist_ok=True)
    (repo / "figures").mkdir(parents=True, exist_ok=True)
    files = {repo / "paper" / "main.tex": MAIN.replace("%TITLE%", TITLES[project]),
             repo / "paper" / "claims.jsonl": "", repo / "paper" / "threats.md": f"# Threats to validity ({project})\n\n- Internal:\n- External:\n- Construct:\n",
             repo / "paper" / "related.bib": BIB, repo / "figures" / "Makefile": FIG_MAKE}
    for p, text in files.items():
        if not p.exists():
            p.write_text(text)
            made.append(p)
    return made
