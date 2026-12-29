"""Turns my public repos into a race and writes the profile README.

    python scripts/race.py

Every repo is a car. Order is decided by the latest push, so pushing to a repo
sends it to the front, and a new repo joins the grid with no editing.
.github/workflows/race.yml runs this every 3 hours.

Titles, descriptions and the featured list live in scripts/cards.json. A repo
that is not listed there uses its GitHub description, then its README.
Standard library only.
"""
import datetime as dt
import json
import math
import os
import re
import urllib.request
import zlib
from html import escape
from pathlib import Path

USER = "Dhruv-coder-128"
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
NOTES = json.loads((ROOT / "scripts/cards.json").read_text(encoding="utf-8"))
TITLE = (ROOT / "scripts/title.txt").read_text().strip()
FONT = "'Segoe UI',-apple-system,BlinkMacSystemFont,Roboto,Helvetica,Arial,sans-serif"
ROWS = 22       # most cars on track; older repos wait in the garage
NEWEST = 3
FEATURED = 6

NIGHT = {"name": "dark", "bg": "#17171c", "panel": "#212128", "line": "#34343e", "ink": "#f6f3ec", "soft": "#b3b1ba",
         "road": "#3a3a44", "kerb": "#f6f3ec", "grass": "#17171c", "tyre": "#0c0c0f", "rim": "#5c5c68", "red": "#ff4b33",
         "lamp": "#2b2b33"}
DAY = {"name": "light", "bg": "#f1eee7", "panel": "#ffffff", "line": "#dcd7cb", "ink": "#1b1b20", "soft": "#5b5964",
       "road": "#55555f", "kerb": "#ffffff", "grass": "#f1eee7", "tyre": "#1b1b20", "rim": "#8d8b96", "red": "#d92f1a",
       "lamp": "#cfcabd"}
# livery, letter on the tyre, text colour on dark, text colour on light
TEAMS = {
    "TypeScript": ("#3d8bff", "TS", "#79b0ff", "#1c5fc4"), "JavaScript": ("#ffcf24", "JS", "#ffd84f", "#856200"),
    "Python": ("#1fc28b", "PY", "#4bdca9", "#0b7452"), "HTML": ("#ff7a2f", "HT", "#ff9a60", "#b34707"),
    "Java": ("#f0386b", "JA", "#ff7094", "#bb1e4c"), "CSS": ("#a267ff", "CS", "#bf98ff", "#7238cf"),
    "Kotlin": ("#e052d6", "KT", "#ee8be7", "#9d2595"), "C++": ("#19b8d4", "C+", "#5bd3e8", "#0b6d80"),
    "Jupyter Notebook": ("#1fc28b", "NB", "#4bdca9", "#0b7452"),
}
SPARE = ("#9b99a6", "", "#c5c3cd", "#5b5964")


def team(lang):
    if lang in TEAMS or not lang:
        return TEAMS.get(lang, SPARE)
    return (SPARE[0], lang[:2].upper(), *SPARE[2:])


# ---------------------------------------------------------------- data

def get(url):
    headers = {"User-Agent": "profile-race"}
    if os.environ.get("GITHUB_TOKEN") and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as res:
        return res.read().decode("utf-8", "replace")


def from_readme(name):
    """First plain sentence of a repo's README, or an empty string."""
    try:
        text = get(f"https://raw.githubusercontent.com/{USER}/{name}/HEAD/README.md")
    except OSError:
        return ""
    if text.lstrip().startswith("# React +"):  # untouched Vite template
        return ""
    text = re.sub(r"```.*?```|<[^>]+>", " ", text, flags=re.S)
    for block in re.split(r"\n\s*\n", text):
        block = " ".join(block.split())
        if re.match(r"[A-Za-z*_>]", block) and len(block) > 25:
            block = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", block)
            return re.split(r"(?<=[.!?])\s", re.sub(r"[*_`>]", "", block).strip())[0]
    return ""


def load_repos():
    # This repo is left out: the scheduled run pushes to it, so it would always lead.
    raw = [r for r in json.loads(get(f"https://api.github.com/users/{USER}/repos?per_page=100"))
           if not r["fork"] and r["name"] != USER and (r["size"] or r["language"])]
    day = lambda s: dt.date.fromisoformat(s[:10])
    repos = []
    for r in raw:
        note = NOTES["cards"].get(r["name"], {})
        repos.append({
            "name": r["name"], "url": r["html_url"], "lang": r["language"],
            "title": note.get("title") or re.sub(r"[-_]+", " ", r["name"]).strip(),
            "text": note.get("text") or r["description"] or "", "stamp": r["pushed_at"],
            "pushed": day(r["pushed_at"]), "born": day(r["created_at"]), "born_at": r["created_at"]})
    for number, r in enumerate(sorted(repos, key=lambda r: r["born_at"]), 1):
        r["number"] = number
    repos.sort(key=lambda r: r["stamp"], reverse=True)
    for r in repos:
        r["gap"] = (repos[0]["pushed"] - r["pushed"]).days
        r["rookie"] = (repos[0]["pushed"] - r["born"]).days <= 14
    return repos


# ---------------------------------------------------------------- drawing helpers

def width(text, size):
    """Rough width of bold sans text, on the generous side."""
    return size * sum(.32 if c in "iljtfrI.,:;'| -" else .92 if c in "mwMW@" else .72 if c.isupper() else .59 for c in text)


def fit(text, size, room):
    if width(text, size) <= room:
        return text
    while text and width(text + "…", size) > room:
        text = text[:-1]
    return text.rstrip() + "…"


def wrap(text, size, room, most=2):
    lines, words = [""], text.split()
    for w in words:
        trial = f"{lines[-1]} {w}".strip()
        if lines[-1] and width(trial, size) * .93 > room:
            if len(lines) == most:
                lines[-1] = fit(trial, size, room)
                if not lines[-1].endswith("…"):
                    lines[-1] += "…"
                return lines
            lines.append(w)
        else:
            lines[-1] = trial
    return [fit(line, size, room * 1.08) for line in lines]


def svg(w, h, label, body, style=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="{escape(label, quote=True)}" font-family="{FONT}">\n<style>{style}</style>\n{body}\n</svg>\n')


def tyre(x, y, r, lang, t, spin=False):
    col, letter = team(lang)[:2]
    mark = "" if not letter else (f'<text x="{x}" y="{y+r*.27:.1f}" text-anchor="middle" font-size="{r*.76:.1f}" '
                                  f'font-weight="800" fill="#fff">{letter}</text>')
    dash = math.tau * r * .76
    ring = (f'<circle cx="{x}" cy="{y}" r="{r*.76:.1f}" fill="none" stroke="{col}" stroke-width="{r*.17:.1f}" '
            f'stroke-dasharray="{dash*.36:.2f} {dash*.14:.2f}"{" class=" + chr(34) + "spin" + chr(34) if spin else ""}/>')
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="#0c0c0f"/>{ring}{mark}'


def paint(name):
    """A paint pattern and second colour picked from the repo's name, so it never changes."""
    seed = zlib.crc32(name.encode())
    second = ("#ffffff", "#101014", "#ff4b33", "#ffe14d", "#35d0ff", "#ff8ad4")[seed % 6]
    shapes = ('<path d="M24 47L26 34C60 30 130 27 224 45V47C130 33 70 36 36 49Z"/>',
              '<path d="M40 24L58 16L44 50H32ZM66 13L74 9L60 50H50Z"/>',
              '<path d="M160 29C186 34 206 40 224 46V50H150Z"/>',
              '<path d="M72 11L80 5C86 3 91 5 94 11L99 23H64Z"/><path d="M196 38L224 46V50H190Z"/>',
              '<path d="M134 25L142 25.5L156 50H146ZM150 27L158 28.5L172 50H162Z"/><path d="M26 32L34 30V50H24Z"/>')
    return f'<g fill="{second}">{shapes[seed // 6 % len(shapes)]}</g>'


def side_car(col, t, number="", pattern=""):
    """A single-seater seen from the side, nose to the right, about 236 x 58."""
    dark = "#101014"
    wheel = lambda x: (
        f'<g transform="translate({x} 42)"><circle r="15.5" fill="{t["tyre"]}"/><circle r="15" fill="none" stroke="{t["rim"]}" stroke-width=".8"/>'
        f'<circle r="8.6" fill="{t["rim"]}"/><g class="spin" stroke="{t["tyre"]}" stroke-width="1.7"><path d="M-8 0H8M-4 -7L4 7M4 -7L-4 7"/></g>'
        f'<circle r="2.6" fill="{t["tyre"]}"/></g>')
    num = f'<text x="86" y="44" font-size="15" font-weight="900" font-style="italic" text-anchor="middle" fill="{dark}">{number}</text>' if number else ""
    return (
        f'<path fill="{dark}" d="M14 53H214V49H60L20 45Z"/>'
        f'<path fill="{col}" d="M24 47L26 32C40 29 58 20 72 11L80 5C86 3 91 5 94 11L99 23H124C152 26 186 35 224 46V50H40Z"/>'
        f'{pattern}<path fill="{col}" d="M64 50C66 38 80 32 118 33L134 50Z"/>'
        f'<path fill="{dark}" opacity=".22" d="M64 50C66 38 80 32 118 33L134 50Z"/>'
        f'<path fill="none" stroke="{dark}" stroke-width="1.2" stroke-linejoin="round" d="M24 47L26 32C40 29 58 20 72 11L80 5C86 3 91 5 94 11L99 23H124C152 26 186 35 224 46V50H40Z"/>'
        f'<path fill="{dark}" d="M98 23C101 28 122 29 128 24L122 22H100Z"/>'
        f'<circle cx="109" cy="18" r="6.2" fill="#fff"/><path d="M109 15.5H115.4V20H110Z" fill="{dark}"/>'
        f'<path d="M96 14C106 7 118 10 129 24" fill="none" stroke="{dark}" stroke-width="2.6" stroke-linecap="round"/>'
        f'<path fill="{dark}" d="M4 7H27V11H4ZM8 11H24L30 34H22Z"/><path fill="{col}" d="M3 3H9V27H5Z"/>'
        f'<path fill="{dark}" d="M206 51H236V54H206Z"/><path fill="{col}" d="M226 42H236V54H232Z"/>'
        f'{num}{wheel(48)}{wheel(188)}')


SPIN = (".spin{transform-box:fill-box;transform-origin:center}"
        "@media (prefers-reduced-motion:no-preference){.spin{animation:spin %s linear infinite}%s}"
        "@keyframes spin{to{transform:rotate(360deg)}}")


# ---------------------------------------------------------------- pictures

def banner(t):
    lights = "".join(
        f'<g transform="translate({598+i*46} 66)"><rect x="-19" y="-24" width="38" height="66" rx="6" fill="#101014"/>'
        f'<circle r="12" cy="-6" fill="#3a1410"/><circle r="12" cy="22" fill="#3a1410"/>'
        f'<g class="light" style="animation-name:l{i}" fill="#ff3a22"><circle r="12" cy="-6"/><circle r="12" cy="22"/></g></g>'
        for i in range(5))
    # 10 s loop: lights 1-5 s, out at 5.6 s, launch, then roll back onto the grid
    keys = "".join(f"@keyframes l{i}{{0%,{8+i*9}%{{opacity:0}}{8.5+i*9}%,56%{{opacity:1}}56.5%,100%{{opacity:0}}}}" for i in range(5))
    style = (
        SPIN % ("10s", ".spin{animation:wheel 10s infinite}.light{animation:10s infinite}.car{animation:go 10s infinite}"
                ".wind{animation:wind 10s infinite}.shake{animation:shake .09s linear infinite}") + keys +
        "@keyframes wheel{0%,57%{transform:rotate(0);animation-timing-function:cubic-bezier(.5,0,.9,.6)}70%{transform:rotate(2400deg)}"
        "80%{transform:rotate(2400deg);animation-timing-function:cubic-bezier(.1,.5,.3,1)}96%,100%{transform:rotate(4320deg)}}"
        "@keyframes go{0%,57%{transform:translateX(0);animation-timing-function:cubic-bezier(.55,0,.9,.5)}70%{transform:translateX(900px)}"
        "70.01%,80%{transform:translateX(-420px);animation-timing-function:cubic-bezier(.1,.6,.3,1)}96%,100%{transform:translateX(0)}}"
        "@keyframes wind{0%,58%,71%,100%{opacity:0}63%,68%{opacity:.8}}"
        "@keyframes shake{50%{transform:translateY(.7px)}}.wind{opacity:0}")
    checker = "".join(f'<rect x="{x*12}" y="{190+y*12}" width="12" height="12"/>' for x in range(70) for y in range(2) if (x + y) % 2)
    slots = "".join(f'<path d="M{x} 236H{x+16}V296H{x}" fill="none" stroke="#fff" stroke-width="3" opacity=".75"/>' for x in (300, 566, 832))
    wind = "".join(f'<path d="M{x} {y}h{n}"/>' for x, y, n in ((-190, 14, 150), (-260, 26, 210), (-160, 38, 130), (-300, 48, 250)))
    body = f'''<defs><clipPath id="f"><rect width="840" height="320" rx="12"/></clipPath></defs>
<g clip-path="url(#f)"><rect width="840" height="320" fill="{t["bg"]}"/>
<path d="M572 34H812" stroke="#101014" stroke-width="7"/><path d="M572 0V36M812 0V36" stroke="#101014" stroke-width="5"/>
{lights}
<path transform="translate(22 116) skewX(-10) scale(.7)" fill="{t["ink"]}" d="{TITLE}"/>
<text x="29" y="158" font-size="23" font-weight="600" fill="{t["soft"]}">Full-stack developer. Every repo is a race car.</text>
<rect y="190" width="840" height="130" fill="{t["road"]}"/><rect y="190" width="840" height="24" fill="#fff"/><g fill="#101014">{checker}</g>
{slots}
<g transform="translate(66 236)"><g class="car"><g class="wind" stroke="#fff" stroke-width="3" stroke-linecap="round">{wind}</g><g class="shake">{side_car("#ff3a22", t, "1")}</g></g></g>
</g>'''
    return svg(840, 320, "Dhruv Shah, full-stack developer. A race car waits for five red lights to go out, then launches.", body, style)


# control points of the circuit in a 480 x 420 box, driven in this order
CIRCUIT = [(150, 392), (60, 380), (34, 318), (84, 268), (150, 246), (138, 194), (62, 172), (32, 108), (76, 42), (160, 32),
           (214, 78), (232, 146), (286, 160), (318, 104), (352, 40), (422, 44), (450, 112), (404, 176), (344, 218), (356, 276),
           (430, 296), (448, 352), (396, 390), (280, 392)]


def circuit(h):
    """Path data plus key times and points for a lap that slows down in corners."""
    dy = (h - 420) / 2 + 12
    pts = [(x + 14, y + dy) for x, y in CIRCUIT]
    n, d, samples = len(pts), f"M{pts[0][0]:.1f} {pts[0][1]:.1f}", []
    for i in range(n):
        p0, p1, p2, p3 = (pts[(i + k) % n] for k in (-1, 0, 1, 2))
        c1 = tuple(p1[a] + (p2[a] - p0[a]) / 6 for a in (0, 1))
        c2 = tuple(p2[a] - (p3[a] - p1[a]) / 6 for a in (0, 1))
        d += f"C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}"
        for s in range(30):
            u = s / 30
            samples.append(tuple((1-u)**3*p1[a] + 3*(1-u)**2*u*c1[a] + 3*(1-u)*u*u*c2[a] + u**3*p2[a] for a in (0, 1)))
    m = len(samples)
    seg = [math.dist(samples[i], samples[(i + 1) % m]) for i in range(m)]
    turn = []
    for i in range(m):
        a, b, c = samples[i - 6], samples[i], samples[(i + 6) % m]
        ang = abs((math.atan2(c[1]-b[1], c[0]-b[0]) - math.atan2(b[1]-a[1], b[0]-a[0]) + math.pi) % math.tau - math.pi)
        turn.append(ang / (math.dist(a, b) + math.dist(b, c)))
    smooth = [sum(turn[(i + k) % m] for k in range(-14, 15)) / 29 for i in range(m)]
    cost = [s * (1 + 75 * c) for s, c in zip(seg, smooth)]
    total, clock = sum(seg), sum(cost)
    times, points, run, tick = ["0"], ["0"], 0, 0
    for i in range(m):
        run, tick = run + seg[i], tick + cost[i]
        if (i + 1) % 12 == 0 and i + 1 < m:
            times.append(f"{tick/clock:.4f}")
            points.append(f"{run/total:.4f}")
    return d + "Z", ";".join(times + ["1"]), ";".join(points + ["1"])


def track(repos, t, h):
    d, times, points = circuit(h)
    lap, cars, still = 26.0, repos[:ROWS], []
    # Gaps follow the real gaps between pushes, squeezed so the field fits on one lap.
    gaps, at = [0.0], 0.0
    for i, (a, b) in enumerate(zip(cars, cars[1:])):
        at += (1.7 if i < 3 else .62) + min(2.2, (b["gap"] - a["gap"]) * .11)
        gaps.append(at)
    squeeze = min(1, lap * .8 / (gaps[-1] or 1))
    moving, tags = [], []
    for i in reversed(range(len(cars))):
        r, col = cars[i], team(cars[i]["lang"])[0]
        motion = lambda rot: (f'<animateMotion dur="{lap}s" begin="{gaps[i]*squeeze-lap:.2f}s" repeatCount="indefinite" calcMode="linear" '
                              f'keyTimes="{times}" keyPoints="{points}"{rot}><mpath href="#lap"/></animateMotion>')
        shape = (f'<g><path fill="#0b0b0e" d="M-9 -6.5h5v3h-5zM-9 3.5h5v3h-5zM4 -6h4.5v3H4zM4 3h4.5v3H4z"/>'
                 f'<path fill="{col}" stroke="#0b0b0e" stroke-width=".6" d="M-11 -4.5h2.6v2L1 -3L12 -1.2V1.2L1 3L-8.4 2.5v2H-11z"/>'
                 f'<circle r="1.7" fill="#0b0b0e"/>{motion(" rotate=" + chr(34) + "auto" + chr(34))}</g>')
        if i < 3:
            tag = fit(r["title"], 11.5, 110)
            w = width(tag, 11.5) + 24
            drop, tail = (14, "M0 0L-3 -5L7 0") if i == 1 else (-31, "M0 17L-3 22L7 17")
            tags.append(f'<g><g transform="translate(9 {drop})"><path d="M0 0H{w:.0f}V17H0Z{tail}Z" fill="#101014"/><rect width="4" height="17" fill="{col}"/>'
                      f'<text x="9" y="12.5" font-size="11.5" font-weight="700" fill="#fff"><tspan fill="{col}">{i+1}</tspan> {escape(tag)}</text></g>{motion("")}</g>')
        moving.append(shape)
    x, y = CIRCUIT[-1][0] + 14, CIRCUIT[-1][1] + (h - 420) / 2 + 12
    flag = "".join(f'<rect x="{x-30+a*5:.0f}" y="{y-12.5+b*5:.1f}" width="5" height="5" fill="{"#fff" if (a+b)%2 else "#101014"}"/>' for a in range(2) for b in range(5))
    lead, mid = cars[0], (h - 420) / 2
    infield = (f'<g transform="translate(168 {mid+306:.0f})"><text font-size="13" font-weight="700" fill="{t["soft"]}">In the lead</text>'
               f'<text y="29" font-size="25" font-weight="900" font-style="italic" fill="{t["ink"]}">{escape(fit(lead["title"], 25, 176))}</text>'
               f'<text y="50" font-size="13" fill="{t["soft"]}">pushed {lead["pushed"].day} {lead["pushed"]:%b %Y}</text></g>')
    body = f'''<defs><path id="lap" d="{d}"/></defs>
<rect x=".5" y=".5" width="507" height="{h-1}" rx="12" fill="{t["grass"]}" stroke="{t["line"]}"/>
<g fill="none" stroke-linejoin="round"><use href="#lap" stroke="{t["red"]}" stroke-width="34"/><use href="#lap" stroke="{t["kerb"]}" stroke-width="34" stroke-dasharray="11 11"/>
<use href="#lap" stroke="{t["road"]}" stroke-width="27"/></g>
{flag}
{infield}
{"".join(moving)}{"".join(tags)}'''
    names = ", ".join(r["title"] for r in cars[:3])
    return svg(508, h, f"{len(cars)} repos racing around a circuit. Leading: {names}.", body)


def ago(days):
    return "same day" if days == 0 else f"+{days} day{'s' if days > 1 else ''}"


def tower(repos, t, h):
    cars, rows = repos[:ROWS], []
    for i, r in enumerate(cars):
        y, col = 44 + i * 22, team(r["lang"])[0]
        name = fit(r["title"], 13, 122 if r["rookie"] else 152)
        new = (f'<rect x="{62+width(name,13):.0f}" y="{y+4}" width="31" height="14" rx="3" fill="{t["red"]}"/><text x="{77.5+width(name,13):.1f}" y="{y+14.8}" '
               f'text-anchor="middle" font-size="10" font-weight="800" fill="{"#fff" if t is DAY else "#17171c"}">NEW</text>') if r["rookie"] else ""
        gap = "Leader" if i == 0 else ago(r["gap"])
        rows.append(
            f'<g class="row" style="animation-delay:{i*.06:.2f}s">'
            + (f'<rect x="6" y="{y}" width="296" height="21" rx="4" fill="{t["line"]}"/>' if i == 0 else "")
            + f'<text x="28" y="{y+15.5}" text-anchor="end" font-size="13" font-weight="800" fill="{t["ink"]}">{i+1}</text>'
            f'<rect x="36" y="{y+3}" width="4" height="15" rx="1" fill="{col}"/>'
            f'<text x="50" y="{y+15.5}" font-size="13" font-weight="700" fill="{t["ink"]}">{escape(name)}</text>{new}'
            f'<text x="294" y="{y+15.5}" text-anchor="end" font-size="12" fill="{t["soft"]}">{gap}</text></g>')
    more = len(repos) - len(cars)
    if more:
        rows.append(f'<text x="50" y="{h-10}" font-size="12" fill="{t["soft"]}">and {more} more in the garage</text>')
    body = (f'<rect x=".5" y=".5" width="307" height="{h-1}" rx="12" fill="{t["panel"]}" stroke="{t["line"]}"/>'
            f'<text x="14" y="29" font-size="17" font-weight="900" font-style="italic" fill="{t["red"]}">RACE ORDER</text>'
            f'<text x="294" y="29" text-anchor="end" font-size="12" fill="{t["soft"]}">by latest push</text>{"".join(rows)}')
    style = ("@media (prefers-reduced-motion:no-preference){.row{animation:in .5s ease-out backwards}}"
             "@keyframes in{from{opacity:0;transform:translateX(26px)}}")
    return svg(308, h, "Race order by latest push: " + ", ".join(f"{i} {r['title']}" for i, r in enumerate(cars, 1)), body, style)


def tyres(repos, t):
    count = {}
    for r in repos:
        if r["lang"]:
            count[r["lang"]] = count.get(r["lang"], 0) + 1
    items = sorted(count.items(), key=lambda kv: (-kv[1], kv[0]))[:7]
    slot, body = 820 / max(1, len(items)), [f'<rect x=".5" y=".5" width="819" height="159" rx="12" fill="{t["panel"]}" stroke="{t["line"]}"/>']
    for i, (lang, n) in enumerate(items):
        x = round(slot * (i + .5), 1)
        body.append(tyre(x, 66, round(26 + 20 * n / items[0][1], 1), lang, t, True)
                    + f'<text x="{x}" y="134" text-anchor="middle" font-size="15" font-weight="700" fill="{t["ink"]}">{escape(lang)}</text>'
                      f'<text x="{x}" y="151" text-anchor="middle" font-size="13" fill="{t["soft"]}">{n} car{"s" if n > 1 else ""}</text>')
    return svg(820, 160, "Tyres by language: " + ", ".join(f"{l} {n}" for l, n in items), "".join(body), SPIN % ("5s", ""))


def garage(r, t):
    col, _, dark, light = team(r["lang"])
    text = "".join(f'<text x="16" y="{151+18*i}" font-size="13.5" fill="{t["soft"]}">{escape(s)}</text>' for i, s in enumerate(wrap(r["text"], 13.5, 240)))
    dashes = f'<path class="road" d="M-840 90H320" stroke="#fff" stroke-width="2.5" stroke-dasharray="22 18" opacity=".7"/>'
    # Drives into view for a few seconds, then parks. Endless motion on every card made the page slow.
    style = ("@media (prefers-reduced-motion:no-preference){.spin{transform-box:fill-box;transform-origin:center;animation:spin 5s cubic-bezier(.2,.6,.3,1)}"
             ".road{animation:road 5s cubic-bezier(.2,.6,.3,1)}.drive{animation:drive 1.6s cubic-bezier(.2,.8,.3,1)}}"
             "@keyframes spin{from{transform:rotate(-2880deg)}}@keyframes road{from{transform:translateX(800px)}}"
             "@keyframes drive{from{transform:translateX(-270px)}}")
    lang = f'<text x="16" y="194" font-size="13" font-weight="700" fill="{dark if t is NIGHT else light}">{escape(r["lang"])}</text>' if r["lang"] else ""
    body = f'''<defs><clipPath id="c"><rect x="1" y="1" width="268" height="206" rx="10"/></clipPath></defs>
<rect x=".5" y=".5" width="269" height="207" rx="10" fill="{t["panel"]}" stroke="{t["line"]}"/>
<g clip-path="url(#c)"><rect y="70" width="270" height="34" fill="{t["road"]}"/>{dashes}<g transform="translate(17 26)"><g class="drive">{side_car(col, t, r["number"], paint(r["name"]))}</g></g></g>
<text x="16" y="129" font-size="19" font-weight="800" font-style="italic" fill="{t["ink"]}">{escape(fit(r["title"], 19, 238))}</text>
{text}{lang}<text x="254" y="194" text-anchor="end" font-size="12.5" fill="{t["soft"]}">{r["born"]:%b %Y}</text>'''
    return svg(270, 208, f'{r["title"]}. {r["text"]}', body, style)


def trophy(big, small, t):
    lines = "".join(f'<text x="112" y="{76+17*i}" font-size="13.5" fill="{t["soft"]}">{escape(s)}</text>' for i, s in enumerate(small))
    body = f'''<rect x=".5" y=".5" width="269" height="117" rx="10" fill="{t["panel"]}" stroke="{t["line"]}"/>
<g transform="translate(56 24)"><path d="M-20 0H20C20 26 12 38 4 41V52H14V60H-14V52H-4V41C-12 38 -20 26 -20 0Z" fill="#ffc233"/>
<path d="M-20 6H-30C-30 20 -24 27 -15 28M20 6H30C30 20 24 27 15 28" fill="none" stroke="#ffc233" stroke-width="4.5"/>
<path class="shine" d="M-11 5C-11 20 -8 30 -4 34" fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round"/><rect x="-22" y="60" width="44" height="10" rx="2" fill="{t["ink"]}"/></g>
<text x="112" y="54" font-size="29" font-weight="900" font-style="italic" fill="{t["ink"]}">{escape(big)}</text>{lines}'''
    return svg(270, 118, f'{big} {" ".join(small)}', body, "@media (prefers-reduced-motion:no-preference){.shine{animation:s 3s infinite}}@keyframes s{0%,60%,100%{opacity:.25}78%{opacity:1}}")


def button(text, t):
    body = f'''<path d="M12 .5H269.5L257.5 51.5H.5Z" fill="{t["red"]}"/>
<text x="24" y="33" font-size="19" font-weight="800" font-style="italic" fill="{"#fff" if t is DAY else "#17171c"}">{text}</text>
<g class="go" fill="none" stroke="{"#fff" if t is DAY else "#17171c"}" stroke-width="4"><path d="M212 16l10 10l-10 10M226 16l10 10l-10 10"/></g>'''
    return svg(270, 52, text, body, "@media (prefers-reduced-motion:no-preference){.go{animation:g 1.4s ease-in-out infinite}}@keyframes g{50%{transform:translateX(7px)}}")


# ---------------------------------------------------------------- page

def picture(name, alt, w):
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="./assets/{name}-dark.svg">'
            f'<img src="./assets/{name}-light.svg" width="{w}" alt="{escape(alt, quote=True)}"></picture>')


def row(items):
    return '<p align="center">\n' + "\n".join(items) + "\n</p>\n"


def main():
    repos = load_repos()
    if not repos:
        raise SystemExit("GitHub returned no repos; leaving the page as it is.")
    coded = [r for r in repos if r["lang"]]
    newest = sorted(coded, key=lambda r: r["born_at"], reverse=True)[:NEWEST]
    by_name = {r["name"]: r for r in repos}
    featured = [by_name[n] for n in NOTES["featured"] if n in by_name and by_name[n] not in newest][:FEATURED]
    rest = [r for r in repos if r not in newest and r not in featured]
    for r in repos:
        r["text"] = r["text"] or from_readme(r["name"]) or f"Joined the grid in {r['born']:%B %Y}."

    h = 44 + 22 * min(len(repos), ROWS) + (26 if len(repos) > ROWS else 12)
    h = max(h, 460)
    prizes = [("trophy-rank", "P1", ["of 450+ students,", "first semester"]),
              ("trophy-cgpa", "8.27", ["CGPA, BCA at", "Noble University"]),
              ("trophy-ibm", "2 of 2", ["IBM SkillBuild passes:", "AI and web basics"])]
    links = [("portfolio", "Portfolio", "https://shah-dhruv-resume.vercel.app"),
             ("linkedin", "LinkedIn", "https://www.linkedin.com/in/shah-dhruv-38337736a/"),
             ("email", "Email me", "mailto:dushah2007@gmail.com")]

    files = {}
    for t in (NIGHT, DAY):
        art = {"start": banner(t), "track": track(repos, t, h), "order": tower(repos, t, h), "tyres": tyres(repos, t)}
        art.update({f"link-{k}": button(label, t) for k, label, _ in links})
        art.update({k: trophy(big, small, t) for k, big, small in prizes})
        art.update({f"car-{r['name'].lower()}": garage(r, t) for r in repos})
        files.update({f"{k}-{t['name']}.svg": v for k, v in art.items()})
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.svg"):
        if old.name not in files:
            old.unlink()
    for name, text in files.items():
        (OUT / name).write_text(text, encoding="utf-8", newline="\n")

    card = lambda r: f'<a href="{r["url"]}">{picture("car-" + r["name"].lower(), r["title"] + ": " + r["text"], 270)}</a>'
    page = [
        "<!-- Written by scripts/race.py. Edit that file or scripts/cards.json, not this one. -->",
        picture("start", "Dhruv Shah, full-stack developer. Every repo is a race car.", "100%") + "\n",
        row(f'<a href="{url}">{picture("link-" + k, label, 270)}</a>' for k, label, url in links),
        "I'm a BCA student building web apps, AI tools and the odd thing that controls my PC. Open to full-stack internships.\n",
        "## The race is live\n",
        "Each car is one of my public repos. Whichever I pushed to last is leading, so writing code is how a car overtakes. New repos join the grid by themselves within a few hours.\n",
        row([picture("track", f"{min(len(repos), ROWS)} repos racing around a circuit", 508),
             picture("order", "Race order: " + ", ".join(r["title"] for r in repos[:ROWS]), 308)]),
        "Paint colour is the language:\n",
        row([picture("tyres", "Languages, by number of repos", 820)]),
        "## Just joined the grid\n", row(map(card, newest)),
    ]
    if featured:
        page += ["## Race winners\n", row(map(card, featured))]
    if rest:
        page += [f"<details>\n<summary><b>Open the garage: {len(rest)} more cars</b></summary>\n<br>\n", row(map(card, rest)), "</details>\n"]
    page += ["## Trophy shelf\n", row(picture(k, f'{big} {" ".join(small)}', 270) for k, big, small in prizes)]
    (ROOT / "README.md").write_text("\n".join(page), encoding="utf-8", newline="\n")
    print(f"{len(repos)} cars on the grid, {repos[0]['title']} leads.")


if __name__ == "__main__":
    main()
