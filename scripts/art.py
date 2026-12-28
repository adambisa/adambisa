"""Draws every image in the profile README into assets/.

Runs daily in .github/workflows/art.yml with the Actions token. Locally:
    GH_TOKEN=$(gh auth token --user adambisa) python3 scripts/art.py

Images on GitHub can't load web fonts or run JavaScript, so text is drawn from the
outlines in glyphs.json and all motion is CSS inside the SVG. Everything rests in its
finished state, so it still looks right where animation is off.
"""

import json
import math
import os
import random
import urllib.request
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

LOGIN = "adambisa"
SCRIPTS = Path(__file__).resolve().parent
ASSETS = SCRIPTS.parent / "assets"
FONTS = json.loads((SCRIPTS / "glyphs.json").read_text())

INK = "#0d0d0d"
PAPER = "#ecebe6"
SOFT = "#b8b7b2"
MUTED = "#8a8a85"
ACCENT = "#ff4a1c"
W = 840
PULSE_DAYS = 70

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}
"""

Day = tuple[date, int]


def fetch_days(token: str) -> list[Day]:
    body = json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode()
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if "errors" in payload:
        raise SystemExit(f"GraphQL errors: {payload['errors']}")
    weeks = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [(date.fromisoformat(d["date"]), d["contributionCount"]) for w in weeks for d in w["contributionDays"]]


def day_label(day: date) -> str:
    return f"{day.day} {day.strftime('%b').upper()}"


# Text


def advances(font: str, s: str, tracking: float) -> list[float]:
    """Where each glyph starts, in font units, with the total width as the last item."""
    glyphs, kern = FONTS[font]["glyphs"], FONTS[font]["kern"]
    xs = [0.0]
    for i, ch in enumerate(s):
        xs.append(xs[-1] + glyphs[ch][0] + kern.get(s[i : i + 2], 0) + tracking * 1000)
    return xs


def width(font: str, s: str, size: float, tracking: float = 0) -> float:
    return (advances(font, s, tracking)[-1] - tracking * 1000) * size / 1000


def text(
    font: str,
    s: str,
    x: float,
    y: float,
    size: float,
    fill: str = PAPER,
    anchor: str = "start",
    tracking: float = 0,
    typed: float | None = None,
) -> str:
    """Text as outlines, with y on the baseline. `typed` makes each letter appear that many seconds after the last."""
    x -= {"start": 0, "middle": 0.5, "end": 1}[anchor] * width(font, s, size, tracking)
    k = size / 1000
    out = []
    for i, (ch, left) in enumerate(zip(s, advances(font, s, tracking))):
        outline = FONTS[font]["glyphs"][ch][1]
        if not outline:
            continue
        style = f' class="key" style="animation-delay:{i * typed:.2f}s"' if typed is not None else ""
        out.append(f'<path{style} transform="translate({left:.0f})" d="{outline}"/>')
    return f'<g fill="{fill}" transform="translate({x:.1f} {y:.1f}) scale({k:.4f} -{k:.4f})">{"".join(out)}</g>'


def wrap(font: str, s: str, size: float, tracking: float, limit: float) -> list[str]:
    lines = [""]
    for word in s.split():
        longer = f"{lines[-1]} {word}".strip()
        if lines[-1] and width(font, longer, size, tracking) > limit:
            lines.append(word)
        else:
            lines[-1] = longer
    return lines


def svg(height: int, label: str, body: str, css: str = "") -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" viewBox="0 0 {W} {height}" role="img" aria-label="{escape(label, {'"': "&quot;"})}">
<title>{escape(label)}</title>
<style>{css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<rect width="{W}" height="{height}" fill="{INK}"/>
{body}
</svg>
"""


# Images


def asterisk(days: list[Day]) -> str:
    """One arm per weekday for the last seven days. The arm grows with that day's contributions."""
    cx, cy, half = 710, 250, 11.5
    arms, labels = [], []
    for day, count in sorted(days[-7:], key=lambda d: d[0].weekday()):
        i = day.weekday()
        length = 48 + min(40, math.sqrt(count) * 9)
        degrees = -90 + i * 360 / 7
        arms.append(
            f'<g transform="translate({cx} {cy}) rotate({degrees:.2f})">'
            f'<rect class="arm" style="animation-delay:{i * 0.12:.2f}s" y="-{half}" width="{length:.1f}" height="{half * 2}"/></g>'
        )
        r = math.radians(degrees)
        labels.append(
            text("mono", "MTWTFSS"[i], cx + math.cos(r) * (length + 16), cy + 5 + math.sin(r) * (length + 16), 14, SOFT, "middle")
        )
    body = "\n".join(
        [
            text("black", "ADAM", 30, 148, 146, tracking=-0.05),
            text("mono", "AI / ML / SOFTWARE / DATA", 36, 222, 16),
            text("mono", "BRATISLAVA", 36, 246, 16, MUTED),
            text("mono", "LAST 7 DAYS", 36, 366, 16, MUTED),
            text("mono", f"{day_label(days[-7][0])} - {day_label(days[-1][0])}", 36, 390, 16),
            text("black", "BISA", 622, 390, 146, anchor="end", tracking=-0.05),
            f'<g fill="{ACCENT}">{"".join(arms)}</g>',
            *labels,
        ]
    )
    css = ".arm{animation:grow 7s cubic-bezier(.2,.8,.2,1) infinite}@keyframes grow{0%,100%{transform:scaleX(.45)}14%,86%{transform:scaleX(1)}}"
    return svg(420, "Adam Bisa. AI, ML, software and data, Bratislava", body, css)


def motion_capture() -> str:
    """A crossroads seen by a drone. Every box is a car the network found, on the path it tracked. See crossroads.json."""
    scene = json.loads((SCRIPTS / "crossroads.json").read_text())
    frames, seconds, rest, tail = 432, 18, 200, 48  # rest: the frame shown where animation is off
    k, height = 0.64, 420

    def at(x: float, y: float) -> tuple[float, float]:
        return x * k, (y - 10) * k

    def percent(frame: float) -> str:
        return f"{frame / frames * 100:.4g}%"

    shapes, css = [], []
    for car in scene["cars"]:
        path, name = car["path"], f"c{car['id']}"
        first, last = path[0][0], path[-1][0]
        points = [at(x, y) for _, x, y, _ in path]
        run = [0.0]
        for a, b in zip(points, points[1:]):
            run.append(run[-1] + math.dist(a, b))
        w, h = (v * k for v in car["size"])
        box = f'<rect x="{-w / 2:.1f}" y="{-h / 2:.1f}" width="{w:.1f}" height="{h:.1f}"'
        shown = int(first <= rest <= last)
        enter = f"0%,{percent(first)}{{opacity:0}}{percent(first + 4)}" if first > 8 else "0%"
        leave = f"{percent(last)}{{opacity:1}}{percent(last + 6)},100%{{opacity:0}}" if last < frames - 12 else "100%{opacity:1}"
        css.append(f"@keyframes {name}o{{{enter}{{opacity:1}}{leave}}}")
        fade = f"opacity:{shown};animation-name:{name}o"
        if run[-1] < 8:
            x, y = points[0]
            shapes.append(f'<g class="car" style="{fade}"><g transform="translate({x:.1f} {y:.1f})">{box} stroke="{MUTED}"/></g></g>')
            continue

        def distance(frame: float) -> float:
            for i in range(1, len(path)):
                if frame <= path[i][0]:
                    t = max(0, frame - path[i - 1][0]) / max(1, path[i][0] - path[i - 1][0])
                    return (run[i - 1] + (run[i] - run[i - 1]) * t) / run[-1] * 100
            return 100.0

        def state(frame: float, going: int) -> str:
            head = distance(frame)
            line = head - distance(frame - tail)
            return f"offset-distance:{head:.1f}%;stroke-dasharray:{line:.1f} 300;stroke-dashoffset:{line - head:.1f};color:{ACCENT if going else MUTED}"

        # The trail also changes speed when its far end passes a saved point.
        stops = {f: g for f, _, _, g in path}
        for f, _, _, _ in path:
            if f + tail < last:
                stops.setdefault(f + tail, [g for q, _, _, g in path if q <= f + tail][-1])
        keys = "".join(f"{percent(f)}{{{state(f, g)}}}" for f, g in sorted(stops.items()))
        css.append(f"@keyframes {name}{{{keys}}}")
        d = "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in points)
        still = state(min(max(rest, first), last), [g for f, _, _, g in path if f <= max(rest, first)][-1])
        move = f"offset-path:path('{d}');{still};animation-name:{name}"
        label = str(car["id"])
        step = width("mono", "0", 10)
        wide = step * len(label) + 5
        digits = "".join(f'<use href="#n{n}" x="{2.5 + i * step:.1f}" y="-2"/>' for i, n in enumerate(label))
        shapes.append(
            f'<g class="car" style="{fade}">'
            f'<path class="car" pathLength="100" d="{d}" style="{still};animation-name:{name}"/>'
            f'<g class="car on" style="{move}">{box} stroke-dasharray="none"/>'
            f'<g transform="translate({-w / 2 - 0.75:.1f} {-h / 2:.1f})"><rect y="-11" width="{wide:.1f}" height="11" fill="currentColor" stroke="none"/>'
            f'{digits}</g></g></g>'
        )

    def dashes(x0: float, y0: float, x1: float, y1: float, pattern: str, wide: float) -> str:
        (a, b), (c, d) = at(x0, y0), at(x1, y1)
        return f'<path d="M{a:.0f},{b:.0f}L{c:.0f},{d:.0f}" stroke="#3a3a38" stroke-width="{wide}" stroke-dasharray="{pattern}"/>'

    road = "M" + "L".join(f"{x:.0f},{y:.0f}" for x, y in (at(*p) for p in scene["road"])) + "Z"
    lines = [
        *(dashes(x, y0, x, y1, "9 9", 1) for x in (555, 612, 720, 765) for y0, y1 in ((-20, 100), (566, 700))),
        *(dashes(x0, y, x1, y, "9 9", 1) for y in (250, 290, 375, 420) for x0, x1 in ((-20, 390), (926, 1340))),
        *(dashes(490, y, 806, y, "3 4", 22) for y in (150, 518)),
        *(dashes(x, 212, x, 456, "3 4", 22) for x in (430, 880)),
    ]
    numbers = "".join(f'<g id="n{n}" stroke="none">{text("mono", n, 0, 0, 10, INK)}</g>' for n in "0123456789")
    copy = ["Finds cars from a drone and", "follows each one, with a small", "network I trained from scratch."]
    body = "\n".join(
        [
            f"<defs>{numbers}</defs>",
            f'<path d="{road}" fill="#1b1b1a"/>',
            *lines,
            f'<g class="scene" fill="none" stroke="currentColor" stroke-width="1.5">{"".join(shapes)}</g>',
            text("bold", "motion-capture", 24, 44, 24, tracking=-0.04),
            text("mono", "REAL TRACKS, ONE DRONE CLIP", 24, 70, 14, MUTED),
            *(text("mono", line, 24, 340 + i * 22, 15, SOFT) for i, line in enumerate(copy)),
            text("black", "97%", 816, 62, 58, anchor="end", tracking=-0.05),
            text("mono", "OF 9,100 VEHICLES FOUND", 816, 92, 14, SOFT, "end"),
            text("mono", "IN 180 TEST PHOTOS", 816, 112, 14, MUTED, "end"),
        ]
    )
    start = f"-{rest / frames * seconds:.2f}s"  # opens in the middle of the traffic, not on an empty street
    css += [
        f".car{{animation:{seconds}s linear {start} infinite}}.on{{offset-rotate:0deg}}",
        f".scene{{animation:scene {seconds}s linear {start} infinite}}@keyframes scene{{0%,100%{{opacity:0}}2%,98%{{opacity:1}}}}",
    ]
    label = "motion-capture: finds cars from a drone and follows each one, with a small network I trained from scratch. 97% of 9,100 vehicles found in 180 test photos"
    return svg(height, label, body, "".join(css))


def project(name: str, lines: list[str], result: str, unit: str, icon: str, css: str) -> str:
    body = "\n".join(
        [
            f'<g transform="translate(76 75)">{icon}</g>',
            text("bold", name, 146, 56, 20, tracking=-0.04),
            *(text("mono", line, 146, 86 + i * 22, 15, SOFT) for i, line in enumerate(lines)),
            text("black", result, 812, 80, 36, anchor="end", tracking=-0.05),
            text("mono", unit, 812, 108, 14, MUTED, "end"),
        ]
    )
    return svg(150, f"{name}: {' '.join(lines)} {result} {unit.lower()}", body, css)


def projects() -> dict[str, str]:
    hop = (
        f'<path d="M-42,-34H-10V8H-42ZM10,-8H42V34H10Z" fill="none" stroke="{PAPER}" stroke-width="4"/>'
        f'<circle class="hop" cx="26" cy="13" r="7" fill="{ACCENT}"/>'
    )
    hop_css = (
        ".hop{animation:hop 4.4s ease-in-out infinite}@keyframes hop{0%,15%,100%{transform:translate(-52px,-26px)}"
        "25%{transform:translate(-26px,-48px)}35%,75%{transform:translate(0,0)}88%{transform:translate(-26px,-48px)}}"
    )
    prompt = (
        f'<path d="M-36,-24L-10,0L-36,24" fill="none" stroke="{PAPER}" stroke-width="8"/>'
        f'<g transform="translate(0 18)"><rect class="key" width="36" height="8" fill="{ACCENT}"/></g>'
    )
    prompt_css = ".key{animation:key 1.6s steps(6) infinite}@keyframes key{0%{transform:scaleX(.16)}80%,100%{transform:scaleX(1)}}"
    return {
        "hotpotqa-rag": project(
            "hotpotqa-rag",
            ["Answers questions that need two Wikipedia", "pages, on a local 7B model."],
            "62.5",
            "F1, NO TRAINING",
            hop,
            hop_css,
        ),
        "natural-language-to-bash": project(
            "natural-language-to-bash",
            ["Plain English in, a bash command out.", "If it fails, it reads the error and retries."],
            "191/300",
            "TASKS SOLVED",
            prompt,
            prompt_css,
        ),
    }


def pulse(days: list[Day]) -> str:
    """A pulse trace where each day with contributions is a beat, and quiet days rest."""
    recent = days[-PULSE_DAYS:]
    base, left, step = 188, 24, 792 / PULSE_DAYS
    points: list[tuple[float, float]] = [(left, base)]
    for i, (_, count) in enumerate(recent):
        x = left + i * step
        if count:
            a = 18 + min(88, math.sqrt(count) * 14.5)
            points += [(x + 2, base), (x + 3.6, base + a * 0.14), (x + 5.4, base - a), (x + 7.6, base + a * 0.26), (x + 9.4, base)]
        points.append((x + step, base))
    trace = "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in points)
    beats = [d for d in days if d[1]]
    last = []
    if beats:
        day, count = beats[-1]
        edge = 816 - width("black", str(count), 34, -0.05) - 16
        last = [
            text("mono", f"LAST BEAT {day_label(day)}", edge, 46, 16, SOFT, "end"),
            text("black", str(count), 816, 52, 34, anchor="end", tracking=-0.05),
        ]
    body = "\n".join(
        [
            text("mono", "PULSE", 24, 38, 16),
            text("mono", "ONE BEAT PER DAY I SHIP", 24, 62, 16, MUTED),
            *last,
            f'<path d="{trace}" fill="none" stroke="#4a4a46" stroke-width="2" stroke-linejoin="round"/>',
            f'<path class="live" pathLength="100" d="{trace}" fill="none" stroke="{PAPER}" stroke-width="2.5" stroke-linejoin="round"/>',
            f'<circle class="head" r="6" fill="{ACCENT}"/>',
            text("mono", day_label(recent[0][0]), 24, 242, 14, MUTED),
            text("mono", day_label(recent[-1][0]), 816, 242, 14, MUTED, "end"),
        ]
    )
    css = (
        ".live{stroke-dasharray:100 100;animation:live 14s linear infinite}@keyframes live{0%{stroke-dashoffset:100}92%,100%{stroke-dashoffset:0}}"
        f'.head{{offset-path:path("{trace}");offset-rotate:0deg;offset-distance:100%;animation:head 14s linear infinite}}'
        "@keyframes head{0%{offset-distance:0%}92%,100%{offset-distance:100%}}"
    )
    return svg(260, f"Pulse: one beat per day I ship, over the last {PULSE_DAYS} days", body, css)


def command(today: date) -> str:
    """One of the model's real benchmark answers per day, right or wrong. See commands.json."""
    bank = json.loads((SCRIPTS / "commands.json").read_text())
    turn, index = divmod(today.toordinal(), len(bank))
    pick = random.Random(turn).sample(bank, len(bank))[index]
    if not pick["solved"]:
        verdict = "GOT THIS ONE WRONG"
    elif pick["retries"]:
        verdict = f"SOLVED AFTER {pick['retries']} {'RETRY' if pick['retries'] == 1 else 'RETRIES'}"
    else:
        verdict = "SOLVED FIRST TRY"
    size, tracking = 36, -0.04
    lines = wrap("black", pick["ask"], size, tracking, W - 64)
    if len(lines) > 2:
        size = 27
        lines = wrap("black", pick["ask"], size, tracking, W - 64)
    typed, letter, cycle = f"$ {pick['command']}", 0.05, 12
    font_size = min(21, 776 / (width("mono", typed + " ", 1)))
    advance = width("mono", "0", font_size)
    done = len(typed) * letter / cycle * 100
    body = "\n".join(
        [
            text("mono", "TODAY'S REQUEST", 32, 44, 16),
            text("mono", "ANSWERED BY A LOCAL 7B MODEL", 808, 44, 16, MUTED, "end"),
            *(text("black", line, 32, 104 + i * size * 1.2, size, tracking=tracking) for i, line in enumerate(lines)),
            f'<rect y="196" width="{W}" height="68" fill="{ACCENT}"/>',
            text("mono", typed, 32, 237, font_size, INK, typed=letter),
            f'<g transform="translate({32 + len(typed) * advance:.1f} 0)"><g class="move"><rect class="blink" x="2" y="219" width="{advance:.1f}" height="23" fill="{INK}"/></g></g>',
            text("mono", "191 OF 300 BENCHMARK TASKS SOLVED", 32, 307, 16, MUTED),
            text("mono", verdict, 808, 307, 16, PAPER, "end"),
        ]
    )
    css = (
        f".key{{animation:key {cycle}s infinite backwards}}@keyframes key{{0%{{opacity:0}}.1%,92%{{opacity:1}}92.1%,100%{{opacity:0}}}}"
        f".move{{animation:move {cycle}s infinite}}@keyframes move{{0%{{transform:translateX(-{len(typed) * advance:.1f}px);animation-timing-function:steps({len(typed)})}}{done:.2f}%,100%{{transform:none}}}}"
        ".blink{animation:blink 1s steps(1) infinite}@keyframes blink{0%{opacity:1}50%,100%{opacity:0}}"
    )
    return svg(340, f"Today's request: {pick['ask']}. The model's answer: {pick['command']}. {verdict.capitalize()}", body, css)


if __name__ == "__main__":
    token = os.environ.get("GH_TOKEN")
    if not token:
        raise SystemExit("set GH_TOKEN")
    days = fetch_days(token)
    images = {"asterisk": asterisk(days), "pulse": pulse(days), "command": command(days[-1][0]), "motion-capture": motion_capture(), **projects()}
    for name, image in images.items():
        (ASSETS / f"{name}.svg").write_text(image)
    print(f"wrote {', '.join(images)}")
