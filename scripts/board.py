#!/usr/bin/env python3
"""Build the profile: a bento board of colour tiles (assets/tiles/*.svg) and
the README.md that lays them out. Live numbers (stars, repos, what's new this
year, the top repo, the latest release, languages, active months) come from
the GitHub API, public data only.

Each tile is its own SVG so it can link somewhere. Tiles in a row share one
height and their widths add up to the board's width, so on GitHub they line
up as a grid; every tile carries a transparent margin that forms the gutters.

Run by .github/workflows/board.yml every day; locally:
    GITHUB_TOKEN=$(gh auth token) python3 scripts/board.py
"""
import base64
import datetime as dt
import html
import json
import os
import urllib.request

USER = "sudarshanmg"
NAME = "Sudarshan MG"
YEAR = dt.date.today().year
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
TILES = os.path.join(ROOT, "assets", "tiles")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

PORTFOLIO = "https://sudarshanmg.vercel.app"
LINKEDIN = "https://www.linkedin.com/in/sudarshan-mallibhat-ab8b39209"
COFFEE = "https://www.buymeacoffee.com/sudarshanmg"

# One-line blurbs for the top-repo and latest-release tiles; other repos
# fall back to their GitHub description.
BLURBS = {"liquid-glass": "A Hyprland desktop with true liquid glass: real refraction, one light.",
          "gpuwho": "A top for your GPU: usage per process and per engine.",
          "flex-ai": "An AI recruiter you talk to in plain English.",
          "oneliner": "Real-time collaborative fiction, one sentence an hour."}

# Screenshots for repos that have one (shown on the top-repo / latest tiles).
THUMBS = {"liquid-glass": "liquid-glass.jpg", "gpuwho": "gpuwho.jpg",
          "focuskitty": "focuskitty.jpg", "flex-ai": "flex-ai.jpg"}

BLUE, PINK, CREAM, LILAC, ORANGE, INK, WHITE = (
    "#2f3bff", "#ff5fb2", "#f4efe3", "#c9b8ff", "#ff7a1a", "#0b0b0e", "#ffffff")
LANG_COLORS = [PINK, BLUE, LILAC, ORANGE, "#7ea2ff"]

BOARD_W = 1000   # every row's tile widths add up to this
GUT = 8          # half the gutter: transparent margin on each side of a tile
e = html.escape


# ── data ─────────────────────────────────────────────────────────────
def get(path):
    req = urllib.request.Request("https://api.github.com/" + path.lstrip("/"))
    req.add_header("Accept", "application/vnd.github+json")
    if TOKEN:
        req.add_header("Authorization", "Bearer " + TOKEN)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


user = get(f"users/{USER}")
repos, page = [], 1
while True:
    batch = get(f"users/{USER}/repos?per_page=100&type=owner&page={page}")
    repos += batch
    if len(batch) < 100:
        break
    page += 1
own = [r for r in repos if not r["fork"] and r["name"] != USER]
stars = sum(r["stargazers_count"] for r in own)
top = max(own, key=lambda r: (r["stargazers_count"], r["pushed_at"]))
shipped = [r for r in own if r["created_at"][:4] == str(YEAR)]

langs = {}
for r in own:
    for name, n in get(f"repos/{USER}/{r['name']}/languages").items():
        langs[name] = langs.get(name, 0) + n
total = sum(langs.values()) or 1
top_langs = [(n, b / total) for n, b in sorted(langs.items(), key=lambda kv: -kv[1])[:5]]

latest = None
for r in own:
    try:
        rel = get(f"repos/{USER}/{r['name']}/releases/latest")
    except Exception:
        continue
    if latest is None or rel["published_at"] > latest[1]["published_at"]:
        latest = (r, rel)

months = [0] * 12
for r in own:
    for stamp in {r["created_at"], r["pushed_at"]}:
        if stamp[:4] == str(YEAR):
            months[int(stamp[5:7]) - 1] += 1

power = ("Liquid Mode" if stars >= 200 else "Glass Mode" if stars >= 40
         else "Warming up" if stars >= 10 else "Just getting started")

with urllib.request.urlopen(user["avatar_url"] + "&s=240", timeout=30) as r:
    avatar = "data:%s;base64,%s" % (r.headers.get_content_type(), base64.b64encode(r.read()).decode())
with open(os.path.join(HERE, "geist-subset.woff2"), "rb") as fh:
    FONT = base64.b64encode(fh.read()).decode()


def thumb(name):
    f = THUMBS.get(name)
    if not f or not os.path.exists(os.path.join(ROOT, "assets", f)):
        return None
    with open(os.path.join(ROOT, "assets", f), "rb") as fh:
        return "data:image/jpeg;base64," + base64.b64encode(fh.read()).decode()


# ── drawing helpers ──────────────────────────────────────────────────
class Tile:
    """One tile: w x h board units, plus the transparent gutter margin."""

    def __init__(self, name, w, h, fill, link, alt):
        self.name, self.w, self.h, self.fill, self.link, self.alt = name, w, h, fill, link, alt
        self.iw, self.ih = w - 2 * GUT, h - 2 * GUT   # the coloured area
        self.parts = []

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, color, size, weight=500, anchor="start", track=0, opacity=1):
        self.add(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" '
                 f'text-anchor="{anchor}" letter-spacing="{track}" fill-opacity="{opacity}">{e(s)}</text>')

    def label(self, x, y, s, color):
        self.text(x, y, s.upper(), color, 15, 650, track=1.2)

    def big(self, x, y, s, color, size):
        self.text(x, y, s, color, size, 800, track=-size * 0.04)

    def wrap(self, x, y, s, color, size, width, lh=1.3, weight=450, max_lines=4):
        words, line, lines = s.split(), "", []
        for wd in words:
            cand = (line + " " + wd).strip()
            if len(cand) * size * 0.5 > width and line:
                lines.append(line)
                line = wd
            else:
                line = cand
        if line:
            lines.append(line)
        if len(lines) > max_lines:
            lines = lines[:max_lines]
            lines[-1] = lines[-1].rstrip(",.;:") + "…"
        for i, ln in enumerate(lines):
            self.text(x, y + i * size * lh, ln, color, size, weight)
        return y + len(lines[:max_lines]) * size * lh

    def image(self, href, x, y, w, h, r=14):
        cid = f"c{len(self.parts)}"
        self.add(f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/></clipPath>')
        self.add(f'<image href="{href}" x="{x}" y="{y}" width="{w}" height="{h}" '
                 f'preserveAspectRatio="xMidYMin slice" clip-path="url(#{cid})"/>')

    def svg(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{e(self.alt)}">'
                f'<title>{e(self.alt)}</title><style>'
                f'@font-face{{font-family:"Geist";src:url(data:font/woff2;base64,{FONT}) format("woff2");font-weight:100 900;}}'
                f'text{{font-family:"Geist","Segoe UI",Helvetica,Arial,sans-serif;}}</style>'
                f'<g transform="translate({GUT},{GUT})">'
                f'<rect width="{self.iw}" height="{self.ih}" rx="26" fill="{self.fill}"/>'
                + "".join(self.parts) + "</g></svg>")


def fit(s, size, width, k=0.62):
    est = len(s) * size * k
    return size if est <= width else max(20, int(size * width / est))


rows = []   # list of lists of Tile


# ── row 1: who, stars ────────────────────────────────────────────────
who = Tile("who", 640, 300, BLUE, PORTFOLIO, f"{NAME}, software engineer in Bengaluru")
who.add(f'<clipPath id="av"><rect x="32" y="32" width="112" height="112" rx="28"/></clipPath>')
who.add(f'<rect x="28" y="28" width="120" height="120" rx="32" fill="{CREAM}"/>')
who.add(f'<image href="{avatar}" x="32" y="32" width="112" height="112" clip-path="url(#av)"/>')
who.big(32, 214, NAME, WHITE, 66)
who.text(34, 252, "Software engineer · Qt/QML, systems and the web", WHITE, 21, 450, opacity=0.85)
chips = [("Bengaluru", WHITE, INK), ("Toshiba Software India", PINK, INK)]
cx = 176
for t, bg, fg in chips:
    w = 28 + len(t) * 10.2
    who.add(f'<rect x="{cx}" y="58" width="{w:.0f}" height="36" rx="18" fill="{bg}" fill-opacity="{0.18 if bg == WHITE else 1}"/>')
    who.text(cx + w / 2, 82, t, WHITE if bg == WHITE else fg, 17, 600, "middle")
    cx += w + 10
who.text(178, 126, f"@{USER}", WHITE, 19, 500, opacity=0.7)

st = Tile("stars", 360, 300, PINK, f"https://github.com/{USER}?tab=repositories&sort=stargazers",
          f"{stars} stars on GitHub")
st.label(28, 46, "Stars", INK)
st.add(f'<text x="{st.iw - 30}" y="52" fill="{INK}" font-size="30" text-anchor="end">✦</text>')
st.big(26, 196, str(stars), INK, 150)
st.text(30, 246, f"{top['stargazers_count']} on {top['name']}", INK, 20, 550)
rows.append([who, st])

# ── row 2: about, repos, new this year ───────────────────────────────
ab = Tile("about", 520, 230, CREAM, PORTFOLIO, "About me")
ab.label(28, 46, "About", INK)
ab.wrap(28, 92, "I build things that have to feel right. By day, app-core: the Qt/QML "
        "framework behind 7+ Toshiba printer displays. By night, desktops, products "
        "and tools I'd want to use myself.", INK, 20, ab.iw - 56, lh=1.3, weight=500, max_lines=5)

rp = Tile("repos", 240, 230, LILAC, f"https://github.com/{USER}?tab=repositories", f"{len(own)} open-source repos")
rp.label(26, 46, "Repos", INK)
rp.big(24, 158, str(len(own)), INK, 104)
rp.text(28, 196, "open source", INK, 18, 550)

nw = Tile("new", 240, 230, ORANGE, f"https://github.com/{USER}?tab=repositories", f"{len(shipped)} new repos in {YEAR}")
nw.label(26, 46, f"New in {YEAR}", INK)
nw.big(24, 158, str(len(shipped)), INK, 104)
nw.text(28, 196, "shipped", INK, 18, 550)
rows.append([ab, rp, nw])

# ── row 3: top repo, latest release ──────────────────────────────────
def repo_tile(name, fill, fg, sub, r, kind, extra):
    t = Tile(name, 500, 360, fill, r["html_url"], f"{kind}: {r['name']}")
    t.label(28, 46, kind, fg if fill != INK else "#8d8d87")
    img = thumb(r["name"])
    if img:
        t.image(img, 28, 66, t.iw - 56, 148)
        y = 262
    else:
        y = 150
    t.big(28, y, r["name"], fg, fit(r["name"], 44, t.iw - 200))
    t.text(t.iw - 28, y, extra, PINK if fill == INK else INK, 26, 750, "end")
    t.wrap(28, y + 32, sub, fg, 17, t.iw - 56, lh=1.3, max_lines=2)
    return t


def blurb(r):
    return BLURBS.get(r["name"]) or (r.get("description") or "")


topt = repo_tile("top", INK, WHITE, blurb(top), top, "Top repo", f"★ {top['stargazers_count']}")
if latest:
    lr, rel = latest
    latt = repo_tile("latest", WHITE, INK, blurb(lr), lr, "Latest release", rel["tag_name"])
    latt.link = rel["html_url"]
else:
    latt = Tile("latest", 500, 360, WHITE, f"https://github.com/{USER}", "Latest release")
    latt.label(28, 46, "Latest release", INK)
    latt.big(28, 200, "soon", INK, 60)
rows.append([topt, latt])

# ── row 4: products ──────────────────────────────────────────────────
def product(name, w, fill, title, blurb, link, img, tag):
    t = Tile(name, w, 340, fill, link, f"{title}: {blurb}")
    t.label(24, 44, tag, INK)
    if img:
        t.image(img, 24, 62, t.iw - 48, 132, 12)
        y = 240
    else:
        y = 150
    t.big(24, y, title, INK, fit(title, 38, t.iw - 48))
    t.wrap(24, y + 32, blurb, INK, 16, t.iw - 48, lh=1.3, max_lines=3)
    return t


fk = product("focuskitty", 334, CREAM, "FocusKitty", "An aesthetic Pomodoro timer with a cat who cheers you on. Live, with a mobile app in testing.",
             "https://focuskitty.app", thumb("focuskitty"), "Live product")
fx = product("flex-ai", 333, LILAC, "flex-ai", "An AI recruiter you talk to in plain English. It refines its search from your feedback.",
             "https://github.com/sudarshanmg/flex-ai", thumb("flex-ai"), "AI · Gemini")
ol = Tile("oneliner", 333, 340, PINK, "https://oneliner-steel.vercel.app",
          "oneliner: real-time collaborative fiction, one sentence an hour")
ol.label(24, 44, "Live · realtime", INK)
ol.text(20, 132, "“", INK, 110, 800)
ol.wrap(26, 150, "Once upon a time, everyone wrote one sentence an hour.", INK, 25, ol.iw - 52, lh=1.2, weight=700, max_lines=3)
ol.big(24, 278, "oneliner", INK, 38)
ol.wrap(24, 302, "Stories that branch forever.", INK, 16, ol.iw - 48, lh=1.3, max_lines=1)
rows.append([fk, fx, ol])

# ── row 5: languages, power level ────────────────────────────────────
lg = Tile("languages", 620, 220, WHITE, f"https://github.com/{USER}?tab=repositories", "Languages across my repos")
lg.label(28, 46, "Languages", INK)
if top_langs:
    lg.text(lg.iw - 28, 50, top_langs[0][0], INK, 28, 800, "end", track=-1)
bx, bw = 28, lg.iw - 56
lg.add(f'<clipPath id="bar"><rect x="28" y="76" width="{bw}" height="28" rx="14"/></clipPath><g clip-path="url(#bar)">')
x = bx
for i, (n, p) in enumerate(top_langs):
    lg.add(f'<rect x="{x:.1f}" y="76" width="{bw * p + 0.6:.1f}" height="28" fill="{LANG_COLORS[i]}"/>')
    x += bw * p
lg.add(f'<rect x="{x:.1f}" y="76" width="{bx + bw - x + 1:.1f}" height="28" fill="#d7d7d2"/></g>')
lx, ly = 28, 144
for i, (n, p) in enumerate(top_langs):
    s = f"{n} {round(p * 100)}%"
    w = 40 + len(s) * 10.4
    if lx + w > lg.iw - 20:
        lx, ly = 28, ly + 34
    lg.add(f'<rect x="{lx}" y="{ly - 15}" width="16" height="16" rx="4" fill="{LANG_COLORS[i]}"/>')
    lg.text(lx + 24, ly, s, INK, 18, 550)
    lx += w

pw = Tile("power", 380, 220, INK, f"https://github.com/{USER}", f"Power level: {power}")
pw.label(28, 46, "Power level", "#8d8d87")
pw.text(pw.iw - 28, 50, power, WHITE, 24, 800, "end", track=-0.5)
cw, gap = 20, 7
for m in range(12):
    lit = min(4, months[m])
    for row in range(4):
        on = (3 - row) < lit
        pw.add(f'<rect x="{28 + m * (cw + gap)}" y="{80 + row * 22}" width="{cw}" height="15" rx="4" '
               f'fill="{PINK if on else WHITE}" fill-opacity="{1 if on else 0.1}"/>')
    pw.text(28 + m * (cw + gap) + cw / 2, 190, "JFMAMJJASOND"[m], "#8d8d87", 13, 600, "middle")
rows.append([lg, pw])

# ── row 6: links ─────────────────────────────────────────────────────
def link_tile(name, w, fill, fg, kind, title, url, alt):
    t = Tile(name, w, 130, fill, url, alt)
    t.label(26, 44, kind, fg)
    t.big(26, 92, title, fg, 32)
    t.text(t.iw - 26, 92, "↗", fg, 30, 700, "end")
    return t


rows.append([
    link_tile("portfolio", 334, BLUE, WHITE, "Portfolio", "sudarshanmg.vercel.app"[:22], PORTFOLIO, "Portfolio"),
    link_tile("linkedin", 333, CREAM, INK, "LinkedIn", "Let's connect", LINKEDIN, "LinkedIn"),
    link_tile("coffee", 333, ORANGE, INK, "Support", "Buy me a coffee", COFFEE, "Buy me a coffee"),
])
# the portfolio URL is long for a 32px title: shrink it to fit
rows[-1][0].parts = []
rows[-1][0].label(26, 44, "Portfolio", WHITE)
rows[-1][0].big(26, 92, "sudarshanmg.vercel.app", WHITE, fit("sudarshanmg.vercel.app", 32, rows[-1][0].iw - 90))
rows[-1][0].text(rows[-1][0].iw - 26, 92, "↗", WHITE, 30, 700, "end")

# ── write ────────────────────────────────────────────────────────────
os.makedirs(TILES, exist_ok=True)
for f in os.listdir(TILES):
    if f.endswith(".svg"):
        os.remove(os.path.join(TILES, f))
lines = ['<!-- Generated by scripts/board.py; edit that, not this file. -->', '<p align="center">']
for row in rows:
    assert sum(t.w for t in row) == BOARD_W, [t.name for t in row]
    cells = []
    for t in row:
        with open(os.path.join(TILES, t.name + ".svg"), "w", encoding="utf-8") as fh:
            fh.write(t.svg())
        pct = round(t.w / BOARD_W * 100, 2)
        cells.append(f'<a href="{t.link}"><img src="assets/tiles/{t.name}.svg" width="{pct}%" alt="{e(t.alt)}"></a>')
    # No whitespace between a row's images: a space would push the last one
    # onto the next line.
    lines.append("".join(cells) + "<br>")
lines.append("</p>")
with open(os.path.join(ROOT, "README.md"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines) + "\n")

print(f"board: {stars} stars, {len(own)} repos, {len(shipped)} new in {YEAR}, top {top['name']}, "
      f"latest {latest[0]['name'] + ' ' + latest[1]['tag_name'] if latest else '-'}, "
      f"{sum(len(r) for r in rows)} tiles")
