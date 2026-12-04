#!/usr/bin/env python3
"""Build assets/wrapped.svg: a year-in-review card for the GitHub profile.

Shows what was shipped, not how many commits it took: stars, repos, the
year's new repos, the top repo, the latest release, languages, and which
months saw work. Public data only. Run by .github/workflows/wrapped.yml
every day; locally:  GITHUB_TOKEN=$(gh auth token) python3 scripts/wrapped.py
"""
import base64
import datetime as dt
import html
import json
import os
import urllib.request

USER = os.environ.get("WRAPPED_USER", "sudarshanmg")
YEAR = int(os.environ.get("WRAPPED_YEAR", dt.date.today().year))
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "assets", "wrapped.svg")
SKIP = {USER}  # the profile repo itself

TOKEN = os.environ.get("GITHUB_TOKEN", "")


def get(path):
    req = urllib.request.Request("https://api.github.com/" + path.lstrip("/"))
    req.add_header("Accept", "application/vnd.github+json")
    if TOKEN:
        req.add_header("Authorization", "Bearer " + TOKEN)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fetch_bytes(url):
    with urllib.request.urlopen(url, timeout=30) as r:
        return r.read(), r.headers.get_content_type()


# ── data ─────────────────────────────────────────────────────────────
user = get(f"users/{USER}")
repos, page = [], 1
while True:
    batch = get(f"users/{USER}/repos?per_page=100&type=owner&page={page}")
    repos += batch
    if len(batch) < 100:
        break
    page += 1
own = [r for r in repos if not r["fork"] and r["name"] not in SKIP]

stars = sum(r["stargazers_count"] for r in own)
top = max(own, key=lambda r: (r["stargazers_count"], r["pushed_at"]))
shipped = [r for r in own if r["created_at"][:4] == str(YEAR)]

# Languages by bytes across your own repos.
langs = {}
for r in own:
    for name, n in get(f"repos/{USER}/{r['name']}/languages").items():
        langs[name] = langs.get(name, 0) + n
total = sum(langs.values()) or 1
ranked = sorted(langs.items(), key=lambda kv: -kv[1])
top_langs = [(n, b / total) for n, b in ranked[:5]]
other = 1 - sum(p for _, p in top_langs)

# Latest release across your repos.
latest = None
for r in own:
    try:
        rel = get(f"repos/{USER}/{r['name']}/releases/latest")
    except Exception:
        continue
    if latest is None or rel["published_at"] > latest[1]["published_at"]:
        latest = (r["name"], rel)

# Months of the year with work on a repo (created or pushed that month).
months = [0] * 12
for r in own:
    for stamp in {r["created_at"], r["pushed_at"]}:
        if stamp[:4] == str(YEAR):
            months[int(stamp[5:7]) - 1] += 1

if stars >= 200:
    power = "Liquid Mode"
elif stars >= 40:
    power = "Glass Mode"
elif stars >= 10:
    power = "Warming up"
else:
    power = "Just getting started"

avatar, avatar_type = fetch_bytes(user["avatar_url"] + "&s=200")
with open(os.path.join(HERE, "Geist-Variable.ttf"), "rb") as fh:
    font = base64.b64encode(fh.read()).decode()

# ── drawing ──────────────────────────────────────────────────────────
W, H = 540, 860
BLUE, PINK, CREAM, LILAC, ORANGE, INK = "#2f3bff", "#ff5fb2", "#f4efe3", "#c9b8ff", "#ff7a1a", "#0b0b0e"
LANG_COLORS = ["#ff5fb2", "#f4efe3", "#c9b8ff", "#ff7a1a", "#7ea2ff"]

e = html.escape
parts = []
add = parts.append


def tile(x, y, w, h, fill, label, label_color):
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="22" fill="{fill}"/>')
    add(f'<text x="{x + 20}" y="{y + 34}" class="label" fill="{label_color}">{e(label)}</text>')


def big(x, y, text, color, size):
    add(f'<text x="{x}" y="{y}" class="big" fill="{color}" font-size="{size}">{e(text)}</text>')


def small(x, y, text, color, size=15, anchor="start", cls="small"):
    add(f'<text x="{x}" y="{y}" class="{cls}" fill="{color}" font-size="{size}" text-anchor="{anchor}">{e(text)}</text>')


def heading(x, y, text, color, size, width):
    """A tile heading: shrinks to fit, or breaks at a hyphen onto two lines
    when shrinking would make it too small."""
    s1 = fit(text, size, width)
    if s1 < 24 and "-" in text:
        a, b = text.split("-", 1)
        s2 = min(fit(a + "-", size, width), fit(b, size, width))
        big(x, y - s2 * 0.9, a + "-", color, s2)
        big(x, y, b, color, s2)
    else:
        big(x, y, text, color, s1)


def fit(text, size, width):
    """Shrink a heading so it fits a tile (rough Geist bold metrics)."""
    est = len(text) * size * 0.62
    return size if est <= width else max(18, int(size * width / est))


# background, with the year in giant outline type behind everything
add(f'<rect width="{W}" height="{H}" rx="40" fill="{BLUE}"/>')
add(f'<text x="{W/2}" y="560" text-anchor="middle" class="ghost">{YEAR}</text>')

# header: avatar, title, handle
add('<clipPath id="av"><circle cx="78" cy="88" r="46"/></clipPath>')
add(f'<rect x="28" y="38" width="100" height="100" rx="24" fill="{CREAM}"/>')
add(f'<image href="data:{avatar_type};base64,{base64.b64encode(avatar).decode()}" x="32" y="42" width="92" height="92" clip-path="url(#av)"/>')
big(148, 98, f"My {YEAR}", "#ffffff", 50)
pill_w = 28 + len(USER) * 10.4
add(f'<rect x="150" y="114" width="{pill_w:.0f}" height="28" rx="14" fill="#ffffff" fill-opacity="0.16"/>')
small(164, 133, "@" + USER, "#ffffff", 15)
chip_x = 150 + pill_w + 10
add(f'<rect x="{chip_x:.0f}" y="114" width="118" height="28" rx="14" fill="{PINK}"/>')
small(chip_x + 59, 133, f"★ {stars} stars", INK, 15, "middle", "bold")

# row 1: stars, repos
tile(28, 168, 300, 170, PINK, "STARS", INK)
big(48, 278, str(stars), INK, 92)
small(48, 314, f"{top['stargazers_count']} on {top['name']}", INK, 16)
tile(340, 168, 172, 170, CREAM, "REPOS", INK)
big(360, 278, str(len(own)), INK, 92)
small(360, 314, "open source", INK, 16)

# row 2: shipped this year, top repo, latest release
tile(28, 350, 150, 150, LILAC, f"NEW IN {YEAR}", INK)
big(48, 450, str(len(shipped)), INK, 76)
small(48, 482, "repos shipped", INK, 14)
tile(190, 350, 160, 150, ORANGE, "TOP REPO", INK)
heading(210, 448, top["name"], INK, 30, 125)
small(210, 482, f"★ {top['stargazers_count']}", INK, 18, cls="bold")
tile(362, 350, 150, 150, INK, "LATEST", "#8d8d87")
if latest:
    heading(382, 448, latest[0], "#ffffff", 30, 108)
    small(382, 482, latest[1]["tag_name"], "#9db4ff", 16, cls="bold")
else:
    big(382, 440, "soon", "#ffffff", 30)
add('<text x="490" y="378" fill="#ffffff" font-size="22" text-anchor="middle">✦</text>')

# languages
tile(28, 512, 484, 150, "#ffffff", "LANGUAGES", INK)
if top_langs:
    small(492, 546, top_langs[0][0], INK, 22, "end", "bold")
x, bar_w = 48, 444
add('<clipPath id="bar"><rect x="48" y="566" width="444" height="22" rx="11"/></clipPath><g clip-path="url(#bar)">')
for i, (name, p) in enumerate(top_langs):
    w = bar_w * p
    add(f'<rect x="{x:.1f}" y="566" width="{w + 0.5:.1f}" height="22" fill="{LANG_COLORS[i]}" stroke="{INK}" stroke-width="0.5"/>')
    x += w
if other > 0:
    add(f'<rect x="{x:.1f}" y="566" width="{bar_w * other + 1:.1f}" height="22" fill="#d7d7d2"/>')
add('</g>')
lx, ly = 48, 616
for i, (name, p) in enumerate(top_langs):
    label = f"{name} {round(p * 100)}%"
    wlabel = 30 + len(label) * 8.2
    if lx + wlabel > 500:
        lx, ly = 48, ly + 26
    add(f'<rect x="{lx}" y="{ly - 12}" width="12" height="12" rx="3" fill="{LANG_COLORS[i]}" stroke="{INK}" stroke-width="0.75"/>')
    small(lx + 18, ly, label, INK, 14)
    lx += wlabel

# power level: which months had work
tile(28, 674, 484, 132, INK, "POWER LEVEL", "#8d8d87")
small(492, 708, power, "#ffffff", 22, "end", "bold")
cell, gap = 30, 7
for m in range(12):
    lit = min(4, months[m])
    for row in range(4):
        on = (3 - row) < lit
        cx = 48 + m * (cell + gap)
        cy = 724 + row * 15
        fill = PINK if on else "#ffffff"
        op = 1 if on else 0.1
        add(f'<rect x="{cx}" y="{cy}" width="{cell}" height="10" rx="3" fill="{fill}" fill-opacity="{op}"/>')
    small(48 + m * (cell + gap) + cell / 2, 798, "JFMAMJJASOND"[m], "#8d8d87", 11, "middle")

# footer
add(f'<rect x="32" y="824" width="12" height="12" rx="3" fill="#ffffff"/>')
small(52, 835, f"github.com/{USER}", "#ffffff", 14)
small(508, 835, f"WRAPPED {YEAR}", "#ffffff", 14, "end", "label")

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{e(USER)}'s {YEAR} on GitHub: {stars} stars, {len(own)} repos, top repo {e(top['name'])}">
<title>{e(USER)}'s {YEAR} on GitHub</title>
<style>
@font-face {{ font-family: "Geist"; src: url(data:font/ttf;base64,{font}) format("truetype"); font-weight: 100 900; }}
text {{ font-family: "Geist", "Segoe UI", Helvetica, Arial, sans-serif; }}
.big {{ font-weight: 800; letter-spacing: -0.04em; }}
.label {{ font-size: 13px; font-weight: 600; letter-spacing: 0.08em; }}
.small {{ font-weight: 500; }}
.bold {{ font-weight: 700; }}
.ghost {{ font-size: 230px; font-weight: 800; fill: none; stroke: #ffffff; stroke-opacity: 0.12; stroke-width: 2; letter-spacing: -0.05em; }}
</style>
{"".join(parts)}
</svg>
'''
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as fh:
    fh.write(svg)
print(f"wrote {OUT}: {stars} stars, {len(own)} repos, {len(shipped)} new in {YEAR}, "
      f"top {top['name']}, latest {latest[0] + ' ' + latest[1]['tag_name'] if latest else '-'}, "
      f"langs {[(n, round(p * 100)) for n, p in top_langs]}, months {months}")
