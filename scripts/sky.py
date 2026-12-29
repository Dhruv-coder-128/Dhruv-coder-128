"""Draws the profile sky from public GitHub data.

    python scripts/sky.py

Reads the repo list from the GitHub API and rewrites every SVG in assets/.
Standard library only. Lettering is stored as outlines in lettering.json, so
no fonts are needed. .github/workflows/sky.yml runs this every day.
"""
import datetime as dt
import json
import math
import os
import random
import urllib.request
from pathlib import Path

USER = "Dhruv-coder-128"
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
LETTERS = json.loads((ROOT / "scripts/lettering.json").read_text(encoding="utf-8"))
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"

NIGHT = {
    "name": "night",
    "sky": [(0, "#090c2b"), (0.38, "#262a6b"), (0.6, "#5d3f86"), (0.8, "#c0627a")],
    "far": "#4a3570", "mid": "#17132f", "near": "#0b0c20",
    "title": "#fff3dc", "text": "#c5c8e6", "pole": "#fff6d8", "halo": "#fff6d8", "lamp": "#ffd27a",
    "card": ["#0d1130", "#1a1c48"], "edge": "#2b2f63", "star": "#f4f1ff", "body": "#b9bddd",
    "lang": {"TypeScript": "#7db6ff", "JavaScript": "#ffd45e", "Python": "#6fe0b1", "HTML": "#ff9e6b",
             "Java": "#ff7f96", "CSS": "#c7a2ff", None: "#b4bad6"},
}
DAWN = {
    "name": "dawn",
    "sky": [(0, "#bcd6f2"), (0.45, "#e3e6f1"), (0.68, "#fbdcc0"), (0.86, "#ffb984")],
    "far": "#8f9fbf", "mid": "#55698f", "near": "#1d2f52",
    "title": "#fff3dc", "text": "#d3dcef", "pole": "#14264a", "halo": "#ffffff", "lamp": "#fff0c2",
    "card": ["#dfeaf7", "#fbeee2"], "edge": "#c9d5e6", "star": "#1d2f52", "body": "#43506d",
    "lang": {"TypeScript": "#1f5fbf", "JavaScript": "#946400", "Python": "#127553", "HTML": "#c04a12",
             "Java": "#b52a48", "CSS": "#7040b5", None: "#5d6784"},
}


def fetch_repos():
    headers = {"User-Agent": "profile-sky", "Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    req = urllib.request.Request(f"https://api.github.com/users/{USER}/repos?per_page=100", headers=headers)
    with urllib.request.urlopen(req, timeout=30) as res:
        # This repo is left out: the daily redraw pushes to it, so its own arc would never stop growing.
        repos = [r for r in json.load(res) if not r["fork"] and r["name"] != USER]
    day = lambda s: dt.date.fromisoformat(s[:10])
    for r in repos:
        r["days"] = max(0, (day(r["pushed_at"]) - day(r["created_at"])).days)
    return sorted(repos, key=lambda r: r["created_at"])


def letter(text, x, y, fill, anchor="start"):
    glyph = LETTERS[text]
    x -= {"start": 0, "middle": glyph["w"] / 2, "end": glyph["w"]}[anchor]
    return f'<path transform="translate({x:.1f} {y})" fill="{fill}" d="{glyph["d"]}"/>'


def gradient(ident, stops):
    inner = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops)
    return f'<linearGradient id="{ident}" x1="0" y1="0" x2="0" y2="1">{inner}</linearGradient>'


def glint(x, y, r, fill, cls=""):
    k = r * 0.13
    return (f'<path class="{cls}" fill="{fill}" d="M{x} {y-r}Q{x+k} {y-k} {x+r} {y}Q{x+k} {y+k} {x} {y+r}'
            f'Q{x-k} {y+k} {x-r} {y}Q{x-k} {y-k} {x} {y-r}Z"/>')


def polar(cx, cy, r, deg):
    a = math.radians(deg)
    return cx + r * math.cos(a), cy + r * math.sin(a)


# ---------------------------------------------------------------- hero

FAR = "M0 372L60 352L118 362L190 330L250 346L318 318L372 334L430 300L492 322L560 290L640 316L716 288L790 312L840 298V500H0Z"
GIRNAR = ("M150 420L236 392L300 378L352 350L392 338L428 306L452 298L478 270L498 262L522 226L536 214L550 208L566 214"
          "L584 238L606 250L628 238L646 220L658 216L672 226L690 254L716 272L742 300L776 318L806 346L840 356V500H150Z")
NEAR = "M0 368C90 352 170 372 270 380S450 404 560 394S740 366 840 384V500H0Z"
STEPS = [(716, 384), (690, 368), (712, 350), (676, 334), (694, 316), (650, 302), (662, 284), (622, 274), (600, 262),
         (584, 252), (568, 236), (556, 222), (550, 212)]


def temple(x, y, s, fill):
    """A small shikhara with a flag."""
    return (f'<g transform="translate({x} {y}) scale({s})" fill="{fill}"><path d="M-13 3V-7H-9C-8 -18 -4 -24 0 -30'
            f'C4 -24 8 -18 9 -7H13V3Z"/><path d="M-.6 -28V-42H.6V-28Z"/><path d="M.6 -42L10 -38.5L.6 -35Z"/></g>')


def hero(repos, t):
    rnd = random.Random(21)
    cx, cy = 550, 128
    longest = max(r["days"] for r in repos) or 1
    step = min(15, 340 / len(repos))
    trails, orbits = [], ""
    for i, r in enumerate(repos):
        rad = 34 + i * step
        sweep = 16 + 144 * r["days"] / longest
        head = -200 + (i * 137.5) % 170
        x1, y1 = polar(cx, cy, rad, head + sweep)
        x2, y2 = polar(cx, cy, rad, head)
        col = t["lang"].get(r["language"], t["lang"][None])
        orbits += f'<circle cx="{cx}" cy="{cy}" r="{rad:.1f}"/>'
        trails.append(
            f'<path class="trail" style="animation-delay:{i*.09:.2f}s" pathLength="1" stroke="{col}" '
            f'd="M{x1:.1f} {y1:.1f}A{rad:.1f} {rad:.1f} 0 0 0 {x2:.1f} {y2:.1f}"/>'
            f'<circle cx="{x2:.1f}" cy="{y2:.1f}" r="3.4" fill="{col}"/>')
    faint = ""
    if t is NIGHT:
        faint = "".join(
            f'<circle cx="{rnd.uniform(0,840):.0f}" cy="{rnd.uniform(0,330):.0f}" r="{rnd.choice([.6,.8,1.1])}"/>'
            for _ in range(110))
        faint = f'<g fill="#dfe3ff" opacity=".5">{faint}</g>'
    sun = "" if t is NIGHT else (
        '<circle cx="318" cy="352" r="120" fill="url(#glow)"/><circle class="sun" cx="318" cy="350" r="44" fill="#fff4da"/>')
    lamps = []
    for (x1, y1), (x2, y2) in zip(STEPS, STEPS[1:]):
        n = max(2, round(math.dist((x1, y1), (x2, y2)) / 8))
        lamps += [(x1 + (x2 - x1) * k / n, y1 + (y2 - y1) * k / n) for k in range(n)]
    lamps = "".join(f'<circle class="lamp" style="animation-delay:{-i*.11:.2f}s" cx="{x:.1f}" cy="{y:.1f}" r="1.5"/>'
                    for i, (x, y) in enumerate(reversed(lamps)))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 500" role="img" aria-label="Dhruv Shah. Star trails, one for each repository, circling the pole star above mount Girnar.">
<defs>{gradient("sky", t["sky"])}
<radialGradient id="glow"><stop offset="0" stop-color="#fff1cf" stop-opacity=".95"/><stop offset="1" stop-color="#ffd9a0" stop-opacity="0"/></radialGradient>
<radialGradient id="halo"><stop offset="0" stop-color="{t["halo"]}" stop-opacity=".6"/><stop offset="1" stop-color="{t["halo"]}" stop-opacity="0"/></radialGradient>
<clipPath id="frame"><rect width="840" height="500" rx="12"/></clipPath></defs>
<style>
.trail{{fill:none;stroke-width:2.6;stroke-linecap:round;stroke-dasharray:1 1.2;opacity:.9}}
@media (prefers-reduced-motion:no-preference){{
.turn{{transform-origin:{cx}px {cy}px;animation:turn 420s linear infinite}}
.trail{{animation:expose 4.5s cubic-bezier(.3,.1,.2,1) backwards}}
.lamp{{animation:flicker 4.6s ease-in-out infinite}}
.pole{{transform-origin:{cx}px {cy}px;animation:pole 5s ease-in-out infinite}}
.sun{{animation:rise 5s cubic-bezier(.2,.7,.2,1) backwards}}
}}
@keyframes turn{{to{{transform:rotate(-360deg)}}}}
@keyframes expose{{from{{stroke-dashoffset:1}}}}
@keyframes flicker{{0%,70%,100%{{opacity:.75}}82%{{opacity:1}}90%{{opacity:.35}}}}
@keyframes pole{{50%{{transform:scale(1.18)}}}}
@keyframes rise{{from{{transform:translateY(70px)}}}}
</style>
<g clip-path="url(#frame)">
<rect width="840" height="500" fill="url(#sky)"/>
{faint}
<g fill="none" stroke="{t["halo"]}" stroke-width=".8" opacity="{.13 if t is NIGHT else .5}">{orbits}</g>
<g class="turn">{"".join(trails)}</g>
<circle cx="{cx}" cy="{cy}" r="40" fill="url(#halo)"/>
{glint(cx, cy, 21, t["pole"], "pole")}
{sun}
<path fill="{t["far"]}" d="{FAR}"/>
<path fill="{t["mid"]}" d="{GIRNAR}"/>
{temple(550, 209, .82, t["mid"])}{temple(659, 217, .55, t["mid"])}{temple(488, 266, .5, t["mid"])}
<g fill="{t["lamp"]}">{lamps}</g>
<path fill="{t["near"]}" d="{NEAR}"/>
{letter("Dhruv Shah", 34, 448, t["title"])}
{letter("ધ્રુવ", 806, 452, t["lamp"], "end")}
<text x="38" y="481" font-family="{SANS}" font-size="21" fill="{t["text"]}">Full-stack developer in Junagadh, Gujarat</text>
</g></svg>'''


def legend(repos, t):
    count = {}
    for r in repos:
        key = r["language"] if r["language"] in t["lang"] else None
        count[key] = count.get(key, 0) + 1
    items = sorted(count.items(), key=lambda kv: (kv[0] is None, -kv[1]))
    out = []
    for i, (lang, n) in enumerate(items):
        x, y = 10 + (i % 4) * 118, 18 + (i // 4) * 26
        out.append(f'<path d="M{x} {y+3}q10 -12 22 -7" fill="none" stroke="{t["lang"][lang]}" stroke-width="2.6" stroke-linecap="round"/>'
                   f'<text x="{x+30}" y="{y+4}">{lang or "Other"} {n}</text>')
    summary = ", ".join(f"{lang or 'Other'} {n}" for lang, n in items)
    h = 34 + 26 * ((len(items) - 1) // 4)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="480" height="{h}" viewBox="0 0 480 {h}" role="img" '
            f'aria-label="Repositories by language: {summary}">'
            f'<g font-family="{SANS}" font-size="13.5" fill="{"#c5c8e6" if t is NIGHT else "#43506d"}">{"".join(out)}</g></svg>')


# ------------------------------------------------------- constellations
# points, then strokes as chains of point numbers; the first point listed in
# "bright" gets the glint.

def ring(cx, cy, r, n, start=0):
    return [(cx + r * math.cos(math.tau * k / n + start), cy + r * math.sin(math.tau * k / n + start)) for k in range(n)]


CARDS = [
    dict(repo="f1-2026-grid", file="f1", title="F1 2026 Grid", stack="React, TypeScript, Supabase",
         lines=["Drivers, teams, the full calendar and", "a countdown to the next race."],
         pts=[(30, 52), (62, 52), (54, 92), (98, 60), (132, 56), (158, 82), (232, 100), (244, 112), (212, 112), (99, 118), (169, 118)]
         + ring(76, 110, 18, 8, .2) + ring(192, 111, 18, 8, .2),
         chains=[[0, 1, 2], [1, 3, 4, 5, 6, 7, 8], [9, 10], [2, 3], [11, 12, 13, 14, 15, 16, 17, 18, 11], [19, 20, 21, 22, 23, 24, 25, 26, 19]],
         bright=[4, 7, 0]),
    dict(repo="simba-astra", file="astra", title="Simba Astra", stack="React, WebLLM, PDF.js",
         lines=["An AI workspace whose language", "model can run inside the browser."],
         pts=[(135, 14), (164, 22), (188, 42), (196, 70), (186, 98), (162, 120), (135, 130), (108, 120), (84, 98), (74, 70),
              (82, 42), (106, 22), (113, 62), (157, 62), (124, 84), (146, 84), (135, 94), (135, 106), (118, 112), (152, 112),
              (102, 50), (168, 50)],
         chains=[[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 0], [20, 12, 14, 16, 15, 13, 21], [14, 15], [16, 17, 18], [17, 19]],
         bright=[12, 13, 0]),
    dict(repo="Simba_Intel", file="intel", title="Simba Intel", stack="Python, Django, Groq",
         lines=["A chat assistant with swappable AI", "models, file reading and images."],
         pts=[(42, 62), (54, 42), (80, 24), (108, 38), (112, 70), (88, 88), (60, 80), (160, 46), (198, 50), (208, 74), (228, 42),
              (246, 54), (243, 74), (86, 110), (76, 130), (118, 98), (120, 130), (170, 86), (186, 106), (174, 130), (218, 104), (210, 130), (70, 56)],
         chains=[[0, 1, 2, 3, 4, 5, 6, 0], [3, 7, 8, 9], [8, 10, 11, 12], [5, 13, 14], [4, 15, 16], [15, 17, 18, 19], [17, 9, 20, 21]],
         bright=[22, 12, 2]),
    dict(repo="MyVault", file="vault", title="MyVault", stack="Next.js, Supabase, Telegram API",
         lines=["Search my Telegram Saved Messages", "from the web or an Android app."],
         pts=[(92, 66), (135, 63), (178, 66), (178, 128), (135, 131), (92, 128), (106, 66), (106, 40), (120, 20), (150, 20), (164, 40),
              (164, 66), (135, 88), (135, 110)],
         chains=[[0, 1, 2, 3, 4, 5, 0], [6, 7, 8, 9, 10, 11], [12, 13]], bright=[12, 3, 8]),
    dict(repo="deskos", file="deskos", title="DeskOS", stack="Kotlin, Python, JavaScript",
         lines=["An Android control panel for my PC,", "paired with a Python agent on it."],
         pts=[(40, 26), (162, 26), (162, 98), (40, 98), (101, 98), (101, 120), (74, 126), (128, 126), (200, 50), (236, 50), (236, 122),
              (200, 122), (218, 110), (181, 72), (64, 74), (84, 52), (106, 68), (136, 44)],
         chains=[[0, 1, 2, 4, 3, 0], [4, 5], [6, 5, 7], [8, 9, 10, 11, 8], [2, 13, 8], [14, 15, 16, 17]], bright=[13, 17, 12]),
    dict(repo="cyber-puzzle-ai", file="puzzle", title="Cyber Puzzle", stack="JavaScript, MediaPipe, Canvas",
         lines=["A sliding puzzle you play by pinching", "the air in front of a webcam."],
         pts=[(158, 134), (128, 122), (106, 102), (92, 82), (82, 62), (132, 84), (118, 56), (100, 42), (82, 50), (152, 78), (152, 48),
              (153, 30), (154, 14), (171, 82), (178, 54), (182, 38), (185, 23), (188, 92), (201, 71), (208, 59), (214, 47)],
         chains=[[0, 1, 2, 3, 4], [0, 5, 6, 7, 8], [5, 9, 13, 17, 0], [9, 10, 11, 12], [13, 14, 15, 16], [17, 18, 19, 20]],
         bright=[4, 8, 12]),
    dict(repo="attendence-management-system", file="sms", title="SMS", stack="React, Supabase, Tauri, Capacitor",
         lines=["Student management for coaching", "classes: web, Android and desktop."],
         pts=[(135, 24), (222, 58), (135, 92), (48, 58), (86, 76), (86, 108), (135, 126), (184, 108), (184, 76), (135, 58), (222, 98),
              (214, 116), (230, 116)],
         chains=[[0, 1, 2, 3, 0], [4, 5, 6, 7, 8], [9, 1, 10, 11], [10, 12]], bright=[0, 10, 6]),
    dict(repo="gujarat-stay-finder", file="stay", title="Gujarat Stay Finder", stack="Next.js, TypeScript, Tailwind",
         lines=["Havelis, safari lodges and desert", "tents, from Gir to the Rann."],
         pts=[(135, 14), (135, 28), (100, 52), (62, 82), (98, 86), (135, 88), (172, 86), (208, 82), (170, 52), (80, 84), (80, 128),
              (190, 128), (190, 84), (120, 128), (120, 104), (135, 97), (150, 104), (150, 128)],
         chains=[[0, 1, 2, 3, 4, 5, 6, 7, 8, 1], [9, 10, 13, 17, 11, 12], [13, 14, 15, 16, 17]], bright=[0, 7, 3]),
    dict(repo="automation-AI", file="studio", title="Video Studio", stack="Python, three.js, FFmpeg",
         lines=["Give it a topic and it makes the", "whole narrated video by itself."],
         pts=[(66, 62), (204, 62), (204, 130), (66, 130), (66, 50), (196, 14), (200, 30), (98, 40), (104, 54), (131, 31), (137, 46),
              (164, 22), (170, 38), (120, 80), (120, 114), (152, 97)],
         chains=[[0, 1, 2, 3, 0], [0, 4, 7, 9, 11, 5, 6, 12, 10, 8, 0], [7, 8], [9, 10], [11, 12], [13, 14, 15, 13]], bright=[15, 5, 3]),
]


def card(c, lang, t):
    rnd = random.Random(c["file"])
    col = t["lang"].get(lang, t["lang"][None])
    dust = "".join(f'<circle cx="{rnd.uniform(8,262):.0f}" cy="{rnd.uniform(8,140):.0f}" r="{rnd.choice([.6,.8,1])}"/>' for _ in range(34))
    lines = "".join(
        f'<path class="ln" style="animation-delay:{.3+i*.35:.2f}s" pathLength="1" d="M'
        + "L".join(f"{c['pts'][p][0]:.1f} {c['pts'][p][1]:.1f}" for p in chain) + '"/>' for i, chain in enumerate(c["chains"]))
    stars = ""
    for i, (x, y) in enumerate(c["pts"]):
        if i in c["bright"]:
            stars += glint(round(x, 1), round(y, 1), 9 if i == c["bright"][0] else 7, t["star"], f"tw d{c['bright'].index(i)}")
        else:
            stars += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rnd.choice([1.7, 2.1, 2.6])}" fill="{t["star"]}"/>'
    body = "".join(f'<text x="16" y="{194+17*i}" font-size="13" fill="{t["body"]}">{s}</text>' for i, s in enumerate(c["lines"]))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="270" height="246" viewBox="0 0 270 246" role="img" aria-label="{c["title"]}">
<defs>{gradient("bg", list(zip((0, 1), t["card"])))}</defs>
<style>
.ln{{fill:none;stroke:{col};stroke-width:1.5;stroke-linejoin:round;stroke-linecap:round;stroke-dasharray:1 1.2;opacity:.85}}
.tw{{transform-box:fill-box;transform-origin:center}}
@media (prefers-reduced-motion:no-preference){{
.ln{{animation:draw 2.2s ease-out backwards}}
.tw{{animation:tw 4.5s ease-in-out infinite}}.d1{{animation-delay:-1.6s}}.d2{{animation-delay:-3.1s}}
}}
@keyframes draw{{from{{stroke-dashoffset:1}}}}
@keyframes tw{{50%{{transform:scale(.6)}}}}
</style>
<rect x=".5" y=".5" width="269" height="245" rx="10" fill="url(#bg)" stroke="{t["edge"]}"/>
<g fill="{t["star"]}" opacity=".35">{dust}</g>
{lines}{stars}
{letter(c["title"], 16, 171, t["title"] if t is NIGHT else t["near"])}
<g font-family="{SANS}">{body}<text x="16" y="233" font-size="12.5" font-weight="600" fill="{col}">{c["stack"]}</text></g>
</svg>'''


def main():
    repos = fetch_repos()
    lang = {r["name"]: r["language"] for r in repos}
    OUT.mkdir(exist_ok=True)
    for t in (NIGHT, DAWN):
        files = {"sky": hero(repos, t), "legend": legend(repos, t)}
        files.update({c["file"]: card(c, lang.get(c["repo"]), t) for c in CARDS})
        for name, svg in files.items():
            (OUT / f"{name}-{t['name']}.svg").write_text(svg + "\n", encoding="utf-8", newline="\n")
    print(f"Drew {len(repos)} star trails and {len(CARDS)} constellations.")


if __name__ == "__main__":
    main()
