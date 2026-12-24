# /// script
# dependencies = ["fonttools", "pymunk"]
# ///
"""The pictures of README.md: `uv run media/make.py`.

In all of them one block is one real thing, and the counts are those of the papers.
SVG with CSS animation, letters as outlines, still under prefers-reduced-motion."""
import pathlib, random, subprocess
import pymunk
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

OUT = pathlib.Path(__file__).parent
YELLOW, INK, FALLEN = "#f5b800", "#1c1a16", "#a97c00"
THEMES = {"light": dict(ink="#1f2328", soft="#59636e", mark="#f5b800", edge="#1f2328"),
          "dark": dict(ink="#f0f6fc", soft="#9198a1", mark="#f5b800", edge="#f5b800")}


def face(style):
    path = subprocess.check_output(["fc-match", "-f", "%{file}", f"Nimbus Sans Narrow:{style}:fontformat=CFF"], text=True)
    f = TTFont(path)
    return f, f.getGlyphSet(), f.getBestCmap(), f["head"].unitsPerEm


FACES = {"bold": face("bold"), "regular": face("regular")}


def text(s, x, y, size, fill, style="regular", anchor="start"):
    font, glyphs, cmap, upm = FACES[style]
    k = size / upm
    width = sum(glyphs[cmap[ord(c)]].width for c in s) * k
    x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    for c in s:
        g = glyphs[cmap[ord(c)]]
        g.draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
        x += g.width * k
    return f'<path fill="{fill}" d="{pen.getCommands()}"/>', width


def svg(name, w, h, css, body, title):
    still = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
    (OUT / name).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img"><title>{title}</title>'
                            f"<style>{css}{still}</style>{body}</svg>\n")


# The banner. RATTLEd is 176 blocks: the changes that alter Doom. 169 fall: those that pass with twelve rules proved.
LETTERS = """
11111. .1111. 111111 111111 11.. 1111. ....11
11..11 11..11 ..11.. ..11.. 11.. 11... ....11
11..11 11..11 ..11.. ..11.. 11.. 11... ....11
11..11 11..11 ..11.. ..11.. 11.. 111.. .11111
11111. 111111 ..11.. ..11.. 11.. 11... 11..11
11.11. 11..11 ..11.. ..11.. 11.. 11... 11..11
11..11 11..11 ..11.. ..11.. 11.. 11... 11..11
11..11 11..11 ..11.. ..11.. 1111 11111 .11111
""".split()


def banner():
    W, H, C = 1280, 520, 25
    rows = [LETTERS[i:i + 7] for i in range(0, 56, 7)]
    cells, col = [], 0
    for n in range(7):
        cells += [(n, col + i, r) for r in range(8) for i, c in enumerate(rows[r][n]) if c == "1"]
        col += len(rows[0][n]) + 1
    assert len(cells) == 176
    x0, y0 = (W - (col - 1) * C) / 2, 92
    rng = random.Random(7)
    keep = {rng.choice([c for c in cells if c[0] == n and 1 <= c[2] <= 6]) for n in range(7)}
    assert len(keep) == 7
    space = pymunk.Space(); space.gravity = (0, 1500); space.iterations = 40
    for a, b in [((-60, H - 18), (W + 60, H - 18)), ((14, -500), (14, H)), ((W - 14, -500), (W - 14, H))]:
        s = pymunk.Segment(space.static_body, a, b, 4); s.friction = .8; space.add(s)
    bodies = []
    for n, cx, r in cells:
        if (n, cx, r) in keep: continue
        b = pymunk.Body(1, pymunk.moment_for_box(1, (C - 2, C - 2)))
        b.position = x0 + (cx + .5) * C, y0 + (r + .5) * C
        s = pymunk.Poly.create_box(b, (C - 2, C - 2)); s.friction, s.elasticity = .6, .15
        bodies.append((b, s, (7 - r) * .07 + rng.random() * .5, []))
    dt, T, t = 1 / 240, 3.4, 0
    home = [tuple(b.position) for b, *_ in bodies]
    step = 0
    while t < T:
        for (b, s, start, _) in bodies:
            if t >= start and b.space is None:
                b.velocity = rng.uniform(-110, 110), rng.uniform(-60, 0); b.angular_velocity = rng.uniform(-5, 5)
                space.add(b, s)
        space.step(dt); t += dt; step += 1
        if step % 12 == 0:
            for (b, _, _, log), (hx, hy) in zip(bodies, home):
                log.append((t, b.position.x - hx, b.position.y - hy, b.angle * 57.29578))
    LOOP, FALL, BACK = 13.0, 3.6, 10.6  # seconds: the loop, the first block that falls, the way back

    def thin(log):  # drop the samples that a straight line gives anyway
        def rec(a, z):
            ta, tz = log[a][0], log[z][0]
            worst, at = 0, None
            for i in range(a + 1, z):
                u = (log[i][0] - ta) / (tz - ta)
                e = max(abs(log[a][k] + u * (log[z][k] - log[a][k]) - log[i][k]) for k in (1, 2, 3))
                if e > worst: worst, at = e, i
            return rec(a, at) + rec(at, z) if worst > 3 else [log[z]]
        return [log[0]] + rec(0, len(log) - 1)
    pct = lambda s: f"{s / LOOP * 100:.2f}".rstrip("0").rstrip(".") + "%"
    css = [f".b{{fill:{INK}}}.f{{animation:{LOOP}s linear infinite}}.w{{animation:w {LOOP}s linear infinite}}"
           ".f rect{animation:c 13s linear infinite}"
           f"@keyframes c{{0%,{pct(FALL + .3)}{{fill:{INK}}}{pct(FALL + 2.4)},{pct(BACK)}{{fill:{FALLEN}}}{pct(BACK + 1)},to{{fill:{INK}}}}}"]
    shake = [(0, 0, 0), (2.2, 0, 0)]
    s, sign = 2.25, 1
    while s < FALL + .35:
        a = 9 * min(1, (s - 2.1) / 1.2)
        shake.append((s, sign * a, rng.uniform(-a, a) * .35)); s += .055; sign = -sign
    shake += [(FALL + .5, 0, 0), (LOOP, 0, 0)]
    css.append("@keyframes w{" + "".join(f"{pct(s)}{{transform:translate({x:.1f}px,{y:.1f}px)}}" for s, x, y in shake) + "}")
    body = [f'<rect width="{W}" height="{H}" fill="{YELLOW}"/><g class="w">']
    for n, cx, r in keep:
        body.append(f'<rect class="b" x="{x0 + cx * C + 1:g}" y="{y0 + r * C + 1:g}" width="{C - 2}" height="{C - 2}"/>')
    for i, ((b, _, start, log), (hx, hy)) in enumerate(zip(bodies, home)):
        pts = thin([p for p in [(0, 0, 0, 0)] + log if p[0] == 0 or p[0] > start - .05])
        at = lambda p: f"translate({p[1]:.0f}px,{p[2]:.0f}px) rotate({p[3]:.0f}deg)"
        frames = f"0%,{pct(FALL + max(0, start - .02))}{{transform:none}}" + "".join(f"{pct(FALL + p[0])}{{transform:{at(p)}}}" for p in pts[1:])
        back = BACK + .5 * rng.random()
        frames += f"{pct(back)}{{transform:{at(pts[-1])};animation-timing-function:cubic-bezier(.5,0,.1,1)}}{pct(back + 1.1)},to{{transform:none}}"
        css.append(f"@keyframes k{i}{{{frames}}}")
        body.append(f'<g transform="translate({hx:g},{hy:g})"><g class="f" style="animation-name:k{i}">'
                    f'<rect class="b" x="{1 - C / 2:g}" y="{1 - C / 2:g}" width="{C - 2}" height="{C - 2}"/></g></g>')
    body.append("</g>")
    svg("rattled.svg", W, H, "".join(css), "".join(body), "RATTLEd")


# How much is stopped. In each lane 25 blocks run at the prover, in the measured proportion.
LANES = [("Asked only to be safe: Doom", 9, 179), ("Safe, and twelve rules: Doom", 7, 176),
         ("As 37 public projects ask", 3893, 4843), ("Asked for everything: small functions", 241, 241)]


def scale(theme):
    c = THEMES[theme]
    W, C, N, GATE, LOOP = 1280, 24, 25, 644, 11
    top, lane = 72, 138
    H = top + lane * 4
    css = [f".s{{fill:{c['ink']}}}.p{{fill:{c['mark']};stroke:{c['edge']};stroke-width:2}}.r{{animation:{LOOP}s linear infinite}}"]
    body = [text("stopped by the prover", GATE - 24, 38, 38, c["soft"], anchor="end")[0],
            text("gets through, with its proof", GATE + 24, 38, 38, c["soft"])[0]]
    rng = random.Random(3)
    kinds = {}
    for l, (name, stopped, total) in enumerate(LANES):
        y = top + l * lane
        body.append(text(name, 12, y + 38, 44, c["ink"], "bold")[0])
        body.append(text(f"{stopped:,} of {total:,} stopped", W - 12, y + 38, 44, c["ink"], anchor="end")[0])
        n = round(stopped / total * N)
        order = [True] * n + [False] * (N - n); rng.shuffle(order)
        left = right = 0
        for i, stop in enumerate(order):
            if stop:
                x = GATE - 10 - (left + 1) * (C + 1); left += 1
            else:
                x = GATE + 10 + (N - n - 1 - right) * (C + 1); right += 1
            start = .3 + i * .13 + l * .25
            dist = x + 60
            end = start + dist / 620
            key = f"r{l}_{i}"
            pct = lambda s: f"{s / LOOP * 100:.2f}%"
            css.append(f"@keyframes {key}{{0%,{pct(start)}{{transform:translateX({-dist:g}px)}}{pct(end)},96%{{transform:none;opacity:1}}99%,to{{transform:none;opacity:0}}}}")
            inset = 0 if stop else 1
            body.append(f'<rect class="r {"s" if stop else "p"}" style="animation-name:{key}" x="{x + inset:g}" y="{y + 58 + inset}" width="{C - 2 * inset}" height="{C - 2 * inset}"/>')
        body.append(f'<rect x="{GATE - 3}" y="{y + 52}" width="6" height="{C + 12}" fill="{c["ink"]}"/>')
    svg(f"scale-{theme}.svg", W, H, "".join(css), "".join(body), "How much the prover stops, by what it was asked")


def grid(name, theme, total, hit, cols, C, legend, title):
    """`total` blocks, `hit` of them found by a scan from left to right."""
    c = THEMES[theme]
    W, LOOP = 1280, 9
    pitch = W / cols
    size = pitch - 5
    rows = -(-total // cols)
    H = 82 + rows * pitch
    hits = {(k % rows) * cols + k // rows for k in range(hit)}  # column by column: the grid is a bar
    css = [f".o{{fill:none;stroke:{c['soft']};stroke-width:2}}.h{{fill:{c['mark']};stroke:{c['edge']};stroke-width:2;animation:{LOOP}s linear infinite}}"]
    seen = set()
    body = [text(legend[0], 38, 38, 44, c["ink"], "bold")[0]]
    body.insert(0, f'<rect x="2" y="10" width="26" height="26" fill="{c["mark"]}" stroke="{c["edge"]}" stroke-width="2"/>')
    t, w = text(legend[1], W - 4, 38, 44, c["ink"], anchor="end")
    body += [t, f'<rect x="{W - 4 - w - 38:.0f}" y="10" width="26" height="26" class="o"/>']
    for i in range(total):
        x, y = (i % cols) * pitch + 2, 64 + (i // cols) * pitch
        box = f'x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}"'
        body.append(f'<rect class="o" {box}/>')
        if i in hits:
            col = i % cols
            at = 5 + col / cols * 30
            if col not in seen:
                seen.add(col)
                css.append(f"@keyframes g{col}{{0%,{at:.1f}%{{opacity:0;transform:translateY(-14px)}}{at + 3:.1f}%,95%{{opacity:1;transform:none}}98%,to{{opacity:0;transform:none}}}}")
            body.append(f'<rect class="h" style="animation-name:g{col}" {box}/>')
    svg(f"{name}-{theme}.svg", W, round(H), "".join(css), "".join(body), title)


def badge(name, left, right):
    H, pad, size = 30, 11, 17
    _, a = text(left, 0, 0, size, INK, "bold")
    _, b = text(right, 0, 0, size, INK, "bold")
    w1, w2 = a + 2 * pad, b + 2 * pad
    body = (f'<rect width="{w1:.1f}" height="{H}" fill="{INK}"/><rect x="{w1:.1f}" width="{w2:.1f}" height="{H}" fill="{YELLOW}"/>'
            + f'<rect x="1" y="1" width="{w1 + w2 - 2:.1f}" height="{H - 2}" fill="none" stroke="{YELLOW}" stroke-width="2"/>'
            + text(left, pad, 21, size, "#ffffff", "bold")[0] + text(right, w1 + pad, 21, size, INK, "bold")[0])
    (OUT / f"badge-{name}.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w1 + w2:.1f}" height="{H}" role="img"><title>{left}: {right}</title>{body}</svg>\n')


banner()
for theme in THEMES:
    scale(theme)
    grid("main", theme, 37, 2, 37, 0, ("2 promise something as a whole", "35 promise nothing"), "The main function of 37 public programs")
    grid("faults", theme, 120, 77, 30, 0, ("77 shown by the tests", "43 not shown"), "120 faults and gaps that Rattle's documents list")
badge("twinrattle", "TwinRattle", "10.5281/zenodo.25584310")
badge("whatproved", "What Did You Prove?", "10.5281/zenodo.25584308")
badge("artifact", "Repeat it", "two containers, no network")
