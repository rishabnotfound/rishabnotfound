#!/usr/bin/env python3
"""
Render the profile README's cards as animated SVGs into cards/.

Design: "Three Worlds" (Paper, Ink, and Three World colors: BUILD blue, BRAND red, LEARN yellow;
Instrument Serif, Geist, Geist Mono), matched to the original clean white/paper aesthetic.

Name, bio, website, social links, repos, stars and languages come from the GitHub API.
Everything else comes from config.json, where a blank value means "use GitHub's".

Every card is a standalone SVG displayed through <img>, utilizing inline CSS
animations, SMIL elements, and base64 embedded subset WOFF fonts.
Supports STATIC=1 mode for static screenshot rendering.
"""
import base64
import collections
import datetime
import json
import os
import re
from html import escape
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DATA = os.path.join(ROOT, "data", "contributions.json")
OUT = os.path.join(ROOT, "cards")
FONTS = os.path.join(ROOT, "fonts")

# ---- config.json ------------------------------------------------------------
CONFIG_PATH = os.path.join(ROOT, "config.json")
CONFIG = json.load(open(CONFIG_PATH, encoding="utf-8")) if os.path.exists(CONFIG_PATH) else {}
SECTIONS = CONFIG.get("sections") or ["heatmap", "activity", "tiles", "stack", "starred", "recent"]
TEXT = {
    "heatmap": "Every *day*",
    "starred": "Most *starred*",
    "recent": "Recently *updated*",
    "build_label": "Build",
    "build": "{top}, and more.",
    "stars_label": "Open source",
    "stars": "Across {repos} original repos, led by {top1}.",
    **{k: v for k, v in CONFIG.get("text", {}).items() if v},
}


def color(key, default):
    value = CONFIG.get("colors", {}).get(key) or default
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise SystemExit(f'config.json: colors.{key} must look like "#4c82ff", got "{value}"')
    return value


def mix(a, b, t):
    """Blend hex color a towards b by t (0..1)."""
    pairs = zip(bytes.fromhex(a[1:]), bytes.fromhex(b[1:]))
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in pairs)


def text_on(bg):
    r, g, b = bytes.fromhex(bg[1:])
    return "#111111" if 0.299 * r + 0.587 * g + 0.114 * b > 150 else "#ffffff"


# ---- brand tokens -----------------------------------------------------------
PAPER = color("background", "#0d1117")
INK = color("text", "#f0f6fc")
TECH = color("accent", "#4c82ff")
STUDIO = color("accent2", "#ff6a5a")
LEARN = color("accent3", "#ffc81a")
PAPER_DEEP = mix(PAPER, INK, 0.04)  # heatmap empty cell, pills
RULE = mix(PAPER, INK, 0.16)        # hairlines
MUTED = mix(PAPER, INK, 0.56)       # meta
INK_SOFT = mix(PAPER, INK, 0.83)    # body text
W = 880  # full card width, GitHub's README column at 100%

SERIF = "'Instrument Serif', Georgia, serif"
SANS = "Geist, system-ui, -apple-system, sans-serif"
MONO = "'Geist Mono', ui-monospace, SFMono-Regular, Menlo, monospace"

FONT_FILES = {
    "serif": ("Instrument Serif", "normal", 400, "serif-400.woff"),
    "serif-i": ("Instrument Serif", "italic", 400, "serif-italic.woff"),
    "sans": ("Geist", "normal", 400, "geist-400.woff"),
    "sans-b": ("Geist", "normal", 600, "geist-600.woff"),
    "mono": ("Geist Mono", "normal", 400, "geistmono-400.woff"),
}

BASE_CSS = """
@keyframes rise{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}
@keyframes pop{0%{opacity:0;transform:scale(.3)}70%{opacity:1;transform:scale(1.15)}100%{opacity:1;transform:none}}
@keyframes nudge{0%,100%{transform:none}50%{transform:translateX(4px)}}
@keyframes nudgeup{0%,100%{transform:none}50%{transform:translate(3px,-3px)}}
.r{opacity:0;animation:rise .8s cubic-bezier(.2,.7,.2,1) both;transform-box:fill-box}
.f{opacity:0;animation:fade .9s ease-out both}
.g{transform-box:fill-box;transform-origin:bottom;transform:scaleY(0);animation:grow .8s cubic-bezier(.2,.7,.2,1) both}
.p{opacity:0;transform-box:fill-box;transform-origin:center;animation:pop .4s ease-out both}
.n{transform-box:fill-box;animation:nudge 1.8s ease-in-out infinite}
.nu{transform-box:fill-box;animation:nudgeup 1.8s ease-in-out infinite}
@keyframes tilein{0%{opacity:0;transform:translateY(90px) scale(.6) rotate(-9deg)}55%{opacity:1;transform:translateY(-10px) scale(1.05) rotate(2deg)}75%{transform:translateY(3px) scale(.98) rotate(-.8deg)}90%{transform:translateY(-1px) scale(1.01) rotate(.2deg)}100%{opacity:1;transform:none}}
@keyframes slidein{from{opacity:0;transform:translateX(-26px)}to{opacity:1;transform:none}}
@keyframes arrowin{0%{opacity:0;transform:translateX(-30px)}60%{opacity:1;transform:translateX(6px)}100%{opacity:1;transform:none}}
@keyframes roll{from{transform:translateY(60px)}to{transform:none}}
@keyframes sheen{0%{transform:translateX(-260px) skewX(-20deg)}22%,100%{transform:translateX(420px) skewX(-20deg)}}
@keyframes ring{0%{opacity:.7;transform:scale(.2)}100%{opacity:0;transform:scale(2.4)}}
.ti{opacity:0;transform-box:fill-box;transform-origin:50% 60%;animation:tilein 1.1s cubic-bezier(.2,.8,.2,1) both}
.sl{opacity:0;transform-box:fill-box;animation:slidein .6s cubic-bezier(.2,.7,.2,1) both}
.ai{opacity:0;transform-box:fill-box;animation:arrowin .7s cubic-bezier(.2,.7,.2,1) both}
.ro{transform-box:fill-box;animation:roll .8s cubic-bezier(.15,.8,.2,1) both}
.sh{animation:sheen 5s ease-in-out infinite}
.rg{opacity:0;transform-box:fill-box;transform-origin:center;animation:ring 1s ease-out both}
@media (prefers-reduced-motion: reduce){
  .r,.f,.g,.p,.n,.nu,.ti,.sl,.ai,.ro,.rg{animation:none!important;opacity:1!important;transform:none!important}
  .sh,.rg{display:none}
}
"""


def font_face(keys):
    out = []
    for k in keys:
        fam, style, weight, fn = FONT_FILES[k]
        path = os.path.join(FONTS, fn)
        if os.path.exists(path):
            b64 = base64.b64encode(open(path, "rb").read()).decode()
            out.append(
                f"@font-face{{font-family:'{fam}';font-style:{style};font-weight:{weight};"
                f"src:url(data:font/woff;base64,{b64}) format('woff')}}"
            )
    return "".join(out)


BOTTOM = 12       # bottom padding per row


def svg(w, h, body, fonts, label, extra_css="", left=0, right=0, bottom=BOTTOM):
    """Card of w x h drawn at x=left inside a transparent canvas, padded so rows tile exactly."""
    if left:
        body = f'<g transform="translate({left:.3f} 0)">{body}</g>'
    w_total, h_total = w + left + right, h + bottom
    css = font_face(fonts) + BASE_CSS + extra_css
    if os.environ.get("STATIC") == "1":
        css += (
            ".r,.f,.g,.p,.n,.nu,.ti,.sl,.ai,.ro{animation:none!important;"
            "opacity:1!important;transform:none!important}.sh,.rg{display:none}"
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_total:.3f}" height="{h_total}" '
        f'viewBox="0 0 {w_total:.3f} {h_total}" role="img" aria-label="{escape(label)}">'
        f'<title>{escape(label)}</title>'
        f"<style>{css}</style>{body}</svg>"
    )


def write(name, content):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"wrote cards/{name} ({len(content) // 1024} KB)")


def d(s):  # animation delay attribute
    return f'style="animation-delay:{s:.2f}s"'


def wrap(text, n):
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > n:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + [line] if line else lines


def text_lines(x, y, lines, lh, attrs):
    return "".join(
        f'<text x="{x}" y="{y + i * lh}" {attrs}>{escape(l)}</text>' for i, l in enumerate(lines)
    )


def rich(text, fill=None):
    """Escape text and turn *word* into an italic span."""
    paint = f' fill="{fill}"' if fill else ""
    return re.sub(r"\*(.+?)\*", rf'<tspan font-style="italic"{paint}>\1</tspan>', escape(text))


# ---- 1 · HERO CARD ----------------------------------------------------------
def hero(who):
    # Tech stack pills, wrapping onto extra rows when the list is long
    skill_pills = []
    sx, sy = 48, 260
    for j, sk in enumerate(who["skills"]):
        pw = len(sk) * 8 + 18
        if sx > 48 and sx + pw > W - 48:
            sx, sy = 48, sy + 36
        skill_pills.append(
            f'<g class="f" {d(0.65 + j * 0.04)}>'
            f'<rect x="{sx}" y="{sy}" width="{pw}" height="28" rx="14" fill="{PAPER_DEEP}"/>'
            f'<text x="{sx + pw / 2}" y="{sy + 18}" font-family="{MONO}" font-size="11" fill="{INK_SOFT}" '
            f'text-anchor="middle">{escape(sk)}</text></g>'
        )
        sx += pw + 8

    h = sy + 100
    first, _, last = who["name"].rpartition(" ")
    if not first:
        first, last = last, ""
    name_size = min(94, 832 / (len(who["name"]) * 0.45))

    body = f"""
<defs>
  <linearGradient id="shine" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="700" y2="0">
    <stop offset="0" stop-color="{INK}"/><stop offset=".40" stop-color="{INK}"/>
    <stop offset=".50" stop-color="{TECH}"/><stop offset=".60" stop-color="{INK}"/>
    <stop offset="1" stop-color="{INK}"/>
    <animateTransform attributeName="gradientTransform" type="translate" values="-700 0;700 0;700 0"
      keyTimes="0;.5;1" dur="7s" begin="1.4s" repeatCount="indefinite"/>
  </linearGradient>
</defs>
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<g class="f" {d(0)}>
  <rect x="48" y="44" width="8" height="8" rx="2" fill="{TECH}"/>
  <rect x="60" y="44" width="8" height="8" rx="2" fill="{STUDIO}"/>
  <rect x="72" y="44" width="8" height="8" rx="2" fill="{LEARN}"/>
  <text x="92" y="52" font-family="{MONO}" font-size="12" letter-spacing="1.2" fill="{MUTED}">{escape(who["headline"].upper())}</text>
</g>
<text class="r" {d(0.15)} x="44" y="152" font-size="{name_size:.0f}" letter-spacing="-2.5" fill="url(#shine)"><tspan font-family="{SERIF}" font-style="normal" font-weight="400">{escape(first)}</tspan> <tspan font-family="{SERIF}" font-style="italic" font-weight="400">{escape(last)}</tspan></text>
<g class="r" {d(0.40)}>
  {text_lines(48, 204, who["bio"], 28, f'font-family="{SANS}" font-size="19" fill="{INK_SOFT}"')}
</g>
{''.join(skill_pills)}
<g class="f" {d(0.85)}>
  <text x="48" y="{h - 28}" font-family="{MONO}" font-size="13" fill="{INK}">{escape(who["site"])}</text>
  <text class="nu" x="{48 + len(who["site"]) * 7.8 + 8:.0f}" y="{h - 28}" font-family="{MONO}" font-size="13" fill="{TECH}">&#8599;</text>
</g>
"""
    write(
        "hero.svg",
        svg(
            W,
            h,
            body,
            ["serif", "serif-i", "sans", "mono"],
            who["alt"],
        ),
    )


# ---- 2 · TWO LINKED TILES (BUILD, LEARN/OSS) --------------------------------
TILE_W, TILE_H = 880 / 2 - 8, 210  # 432 px wide, tiles seamlessly at 50% width


def count_up(num, word, x, y, attrs, begin, dur=1.1, frames=18):
    """Number counts up with SMIL <set> frames, works inside <img>."""
    m = re.match(r"([\d.]+)(.*)", num)
    if not m:
        tail = f' <tspan font-style="italic">{escape(word)}</tspan>'
        return f'<text x="{x}" y="{y}" {attrs}>{escape(num)}{tail}</text>'

    val, suf = float(m.group(1)), m.group(2)
    dec = len(m.group(1).split(".")[1]) if "." in m.group(1) else 0
    tail = f' <tspan font-style="italic">{escape(word)}</tspan>'

    if os.environ.get("STATIC") == "1":
        return f'<text x="{x}" y="{y}" {attrs}>{escape(num)}{tail}</text>'

    out = []
    for i in range(frames + 1):
        e = 1 - (1 - i / frames) ** 3
        txt = num if i == frames else f"{val * e:.{dec}f}{suf}"
        on = begin + dur * i / frames
        off = "" if i == frames else f'<set attributeName="opacity" to="0" begin="{begin + dur * (i + 1) / frames:.3f}s"/>'
        out.append(
            f'<text x="{x}" y="{y}" {attrs} opacity="0">{escape(txt)}{tail}'
            f'<set attributeName="opacity" to="1" begin="{on:.3f}s"/>{off}</text>'
        )
    return "".join(out)


def tile(name, label, color, num, word, blurb, delay, pos):
    on = text_on(color)
    lines = wrap(blurb, 52)[:3]
    blurb_svg = "".join(
        f'<text class="r" {d(delay + 0.75 + i * 0.1)} x="24" y="{150 + i * 20}" font-family="{SANS}" '
        f'font-size="14" fill="{on}" opacity=".92">{escape(l)}</text>'
        for i, l in enumerate(lines)
    )
    total_len = len(f"{num} {word}")
    fs = 26 if total_len > 15 else 36 if total_len > 9 else 44
    body = f"""
<defs>
  <clipPath id="card"><rect width="{TILE_W}" height="{TILE_H}" rx="14"/></clipPath>
  <clipPath id="slot"><rect x="0" y="62" width="{TILE_W}" height="62"/></clipPath>
  <linearGradient id="gl" x1="0" x2="1">
    <stop offset="0" stop-color="#fff" stop-opacity="0"/>
    <stop offset=".5" stop-color="#fff" stop-opacity=".35"/>
    <stop offset="1" stop-color="#fff" stop-opacity="0"/>
  </linearGradient>
</defs>
<g class="ti" {d(delay)}>
  <g clip-path="url(#card)">
    <rect width="{TILE_W}" height="{TILE_H}" fill="{color}"/>
    <circle class="rg" {d(delay + 0.5)} cx="{TILE_W - 40}" cy="{TILE_H - 40}" r="60" fill="none" stroke="{on}" stroke-opacity=".5" stroke-width="2"/>
    <rect class="sh" style="animation-delay:{delay + 1.4:.2f}s" x="0" y="-20" width="90" height="{TILE_H + 40}" fill="url(#gl)" transform="translate(-260 0)"/>
  </g>
  <text class="sl" {d(delay + 0.35)} x="24" y="38" font-family="{MONO}" font-size="12" letter-spacing="1.2" fill="{on}">{escape(label)}</text>
  <g class="ai" {d(delay + 0.5)}><text class="n" style="animation-delay:{delay + 1.3:.2f}s" x="{TILE_W - 36}" y="38" font-family="{MONO}" font-size="14" fill="{on}">&#8594;</text></g>
  <g clip-path="url(#slot)"><g class="ro" {d(delay + 0.45)}>
    {count_up(num, word, 22, 112, f'font-family="{SERIF}" font-size="{fs}" fill="{on}"', delay + 0.45)}
  </g></g>
  {blurb_svg}
</g>
"""
    write(
        f"{name}.svg",
        svg(
            TILE_W,
            TILE_H,
            body,
            ["serif", "serif-i", "sans", "mono"],
            f"{label}: {num} {word}. {blurb}",
            left=8 * pos,
            right=8 - 8 * pos,
        ),
    )


# ---- 3 · ACTIVITY (MONTHLY BARS + STREAK STATS) -----------------------------
def activity(data):
    h = 340
    monthly = data.get("monthly", [])[-12:]
    best = max(monthly[:-1] or monthly, key=lambda m: m["total"])
    top = max(best["total"], 1)
    x0, x1, base, maxh, gap = 40, 600, 292, 140, 10
    bw = (x1 - x0 - gap * (len(monthly) - 1)) / len(monthly)
    bars = []
    for i, m in enumerate(monthly):
        partial = i == len(monthly) - 1
        is_best = m is best and m["total"] > 0
        bh = max(4, round(m["total"] / top * maxh))
        x = x0 + i * (bw + gap)
        fill = TECH if is_best else (INK_SOFT if partial else INK)
        label = datetime.date.fromisoformat(m["month"] + "-01").strftime("%b")
        bars.append(
            f'<rect class="g" style="animation-delay:{2.2 + i * 0.07:.2f}s" x="{x:.1f}" y="{base - bh}" '
            f'width="{bw:.1f}" height="{bh}" rx="4" fill="{fill}"><title>{label}: {m["total"]:,}</title></rect>'
            f'<text class="f" style="animation-delay:{2.2 + i * 0.07:.2f}s" x="{x + bw / 2:.1f}" y="{base + 22}" '
            f'text-anchor="middle" font-family="{MONO}" font-size="11" fill="{MUTED}">{label}</text>'
        )
        if is_best:
            bars.append(
                f'<text class="p" style="animation-delay:3.2s" x="{x + bw / 2:.1f}" y="{base - bh - 10}" '
                f'text-anchor="middle" font-family="{MONO}" font-size="11" fill="{TECH}">{m["total"]:,}</text>'
            )

    cs = data.get("current_streak", {}).get("length", 0)
    ls = data.get("longest_streak", {}).get("length", 0)
    streak_note = "current streak, and the longest" if cs >= ls and cs > 0 else f"current streak, longest {ls}"
    total_days = len(data.get("days", [])) or 365
    active_days = data.get("active_days", 0)
    best_day = data.get("best_day", {"count": 0})

    stats = [
        (f'{cs} <tspan font-style="italic">days</tspan>', streak_note),
        (f'{active_days}<tspan fill="{MUTED}"> / {total_days}</tspan>', "days with a commit"),
        (f'{best_day.get("count", 0)}', "on the busiest day"),
    ]
    side = []
    for i, (big, small) in enumerate(stats):
        y = 104 + i * 92
        side.append(
            f'<g class="r" {d(2.6 + i * 0.15)}>'
            f'<text x="650" y="{y}" font-family="{SERIF}" font-size="40" fill="{INK}">{big}</text>'
            f'<text x="650" y="{y + 24}" font-family="{SANS}" font-size="13" fill="{MUTED}">{small}</text></g>'
        )
        if i < 2:
            side.append(f'<rect class="f" {d(2.6)} x="650" y="{y + 44}" width="190" height="1" fill="{RULE}"/>')

    body = f"""
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<text class="f" {d(1.9)} x="40" y="58" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">THE LAST 12 MONTHS ON GITHUB</text>
<text class="r" {d(2.0)} x="38" y="114" font-family="{SERIF}" font-size="52" fill="{INK}">{data.get("total_contributions", 0):,} <tspan font-style="italic">contributions</tspan></text>
{''.join(bars)}
{''.join(side)}
"""
    write(
        "activity.svg",
        svg(
            W,
            h,
            body,
            ["serif", "serif-i", "sans", "mono"],
            f'{data.get("total_contributions", 0):,} contributions in the last year, {cs}-day streak',
        ),
    )


# ---- 4 · FEATURED REPO CARDS ------------------------------------------------
REPO_W, REPO_H = 880 / 3 - 8, 176


def pick_links(cfg, user, site_url, socials):
    """Footer links by label. config "links" adds to or replaces GitHub's, and a blank url hides one."""
    links = {urlparse(site_url).netloc.removeprefix("www."): site_url}
    for s in socials:
        host = (urlparse(s["url"]).hostname or "").removeprefix("www.")
        links[host.split(".")[0] if s["provider"] == "generic" else s["provider"]] = s["url"]
    links.pop("github.com", None)  # no website set, the github link below covers it
    links["github"] = f"https://github.com/{user}"
    links.update(cfg.get("links", {}))
    if cfg.get("email"):
        links[cfg["email"]] = f"mailto:{cfg['email']}"
    return {label: url for label, url in links.items() if label and url}


def fetch_profile(user):
    """Everything GitHub knows about the user. Raises on API failure so the last good cards stay up."""
    import requests

    session = requests.Session()
    if os.environ.get("GITHUB_TOKEN"):
        session.headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"

    def get(path, **params):
        r = session.get(f"https://api.github.com/users/{user}{path}", params=params, timeout=15)
        r.raise_for_status()
        return r.json()

    raw, page = [], 1
    while batch := get("/repos", per_page=100, page=page, type="owner"):
        raw += batch
        page += 1
    raw = [x for x in raw if not x["fork"]]
    raw.sort(key=lambda x: (-x["stargazers_count"], -x["size"]))
    langs = collections.Counter(x["language"] for x in raw if x["language"]).most_common()

    def pack(x):
        return (
            x["name"],
            (x["description"] or "").strip() or f"{x['name']} on GitHub.",
            x["language"] or "Code",
            GH_LANG_COLOR.get(x["language"], MUTED),
            x["stargazers_count"],
        )

    # the profile repo is pushed to daily by the workflow, so it would always look "recently updated"
    hidden = {n.lower() for n in [user, *CONFIG.get("hide_repos", [])]}
    shown = [x for x in raw if x["name"].lower() not in hidden]
    recent = sorted(shown, key=lambda x: x["pushed_at"] or "", reverse=True)

    info = get("")
    site_url = CONFIG.get("website") or info["blog"] or f"github.com/{user}"
    if "://" not in site_url:
        site_url = f"https://{site_url}"
    name = CONFIG.get("name") or info["name"] or user
    headline = CONFIG.get("headline") or f"@{user}"
    bio = (CONFIG.get("bio") or info["bio"] or "").strip()
    return {
        "user": user,
        "name": " ".join(name.split()),
        "headline": headline,
        "bio": [line for part in bio.split("\n") for line in wrap(part, 85)][:2],
        "skills": CONFIG.get("skills") or [n for n, _ in langs[:7]],
        "site_url": site_url,
        "site": site_url.split("://")[1].removeprefix("www.").rstrip("/"),
        "alt": " ".join(f"{name}. {headline}. {bio}".split()),
        "links": pick_links(CONFIG, user, site_url, get("/social_accounts")),
        "top": [pack(x) for x in shown[:3]],
        "recent": [pack(x) for x in recent[:3]],
        "total_stars": sum(x["stargazers_count"] for x in raw),
        "repo_count": len(raw),
        "langs": langs,
    }


def repo_card(i, name, desc, lang, color, stars, prefix="repo"):
    delay = 4.6 + i * 0.12
    meta = f"{lang}  ·  ★ {stars}"
    lines = wrap(desc, 34)
    if len(lines) > 3:
        lines = lines[:3]
        lines[-1] = lines[-1].rstrip(".,") + "..."
    body = f"""
<rect width="{REPO_W}" height="{REPO_H}" rx="14" fill="{PAPER}"/>
<g class="r" {d(delay)}>
  <rect x="24" y="30" width="8" height="8" rx="2" fill="{color}"/>
  <text x="40" y="39" font-family="{SANS}" font-weight="600" font-size="18" fill="{INK}">{escape(name)}</text>
  {text_lines(24, 72, lines, 21, f'font-family="{SANS}" font-size="14" fill="{INK_SOFT}"')}
  <text x="24" y="{REPO_H - 24}" font-family="{MONO}" font-size="12" fill="{MUTED}">{escape(meta)}</text>
</g>
"""
    write(
        f"{prefix}-{i + 1}.svg",
        svg(
            REPO_W,
            REPO_H,
            body,
            ["sans", "sans-b", "mono"],
            f"{name}: {desc}",
            left=4 * i,
            right=8 - 4 * i,
        ),
    )


# Linguist hues, brightened where the official color disappears on a dark card
GH_LANG_COLOR = {
    "TypeScript": "#4c82ff",
    "JavaScript": "#ffc81a",
    "Python": "#5aa9e6",
    "Go": "#00c8ea",
    "Rust": "#ff9d5c",
    "Java": "#e08a2e",
    "Kotlin": "#a97bff",
    "C++": "#ff5c93",
    "C": "#a3b1c2",
    "C#": "#3fc13f",
    "Shell": "#89e051",
    "Lua": "#7c8cff",
    "HTML": "#ff6a5a",
    "CSS": "#d46bff",
    "SCSS": "#ff7ab8",
    "Vue": "#41d892",
    "Svelte": "#ff5a26",
    "Dart": "#00d4c8",
    "Ruby": "#ff4d5e",
    "PHP": "#8f9bff",
    "Swift": "#ff7a4d",
}


def stack_card(langs):
    """Language card: segmented bar + legend, from primary-language repo counts."""
    total = sum(n for _, n in langs)
    x0, bar_y, bar_w, bar_h, gap = 40, 128, W - 80, 44, 4
    cols, cw, row_h = 5, (W - 80) / 5, 30
    legend_y = bar_y + bar_h + 38
    h = legend_y + (len(langs) - 1) // cols * row_h + 34

    segs, legend, x = [], [], x0
    usable = bar_w - gap * (len(langs) - 1)
    for i, (name, n) in enumerate(langs):
        color = GH_LANG_COLOR.get(name, MUTED)
        w = usable * n / total
        segs.append(
            f'<rect class="g" {d(3.9 + i * 0.07)} x="{x:.1f}" y="{bar_y}" width="{w:.1f}" height="{bar_h}" rx="6" '
            f'fill="{color}"/>'
        )
        x += w + gap
        row, col = divmod(i, cols)
        lx, ly = x0 + col * cw, legend_y + row * row_h
        legend.append(
            f'<g class="r" {d(4.2 + i * 0.05)}>'
            f'<rect x="{lx:.1f}" y="{ly - 10}" width="10" height="10" rx="3" fill="{color}"/>'
            f'<text x="{lx + 18:.1f}" y="{ly}" font-family="{SANS}" font-size="15" fill="{INK}">{escape(name)}'
            f'<tspan dx="8" font-family="{MONO}" font-size="12" fill="{MUTED}">{n / total:.0%}</tspan></text></g>'
        )

    body = f"""
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<text class="f" {d(3.6)} x="40" y="50" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">STACK</text>
<text class="r" {d(3.7)} x="38" y="98" font-family="{SERIF}" font-size="40" fill="{INK}">{len(langs)} language{"s" if len(langs) != 1 else ""}, <tspan font-style="italic" fill="{TECH}">{escape(langs[0][0])} first</tspan></text>
{''.join(segs)}
{''.join(legend)}
"""
    write(
        "stack.svg",
        svg(W, h, body, ["serif", "serif-i", "sans", "mono"], "Languages: " + ", ".join(n for n, _ in langs)),
    )


def section_title(slug):
    # drawn straight on the page, so these follow GitHub's theme and not the card colors
    for theme, fg in (("dark", "#f0f6fc"), ("light", "#111111")):
        body = (
            f'<text class="r" {d(4.4)} x="2" y="46" font-family="{SERIF}" font-size="34" fill="{fg}">'
            f"{rich(TEXT[slug])}</text>"
        )
        label = TEXT[slug].replace("*", "")
        write(f"title-{slug}-{theme}.svg", svg(W, 64, body, ["serif", "serif-i"], label, bottom=0))


# ---- 5 · CONTRIBUTION HEATMAP -----------------------------------------------
RAMP = [PAPER_DEEP, *(mix(PAPER, TECH, t) for t in (0.4, 0.62, 0.82)), *(mix(TECH, INK, t) for t in (0.2, 0.6))]


def level_for(c):
    return 0 if c == 0 else 1 if c <= 5 else 2 if c <= 15 else 3 if c <= 30 else 4 if c <= 50 else 5


def heatmap(data):
    days = data.get("days", [])
    if not days:
        return

    first = datetime.date.fromisoformat(days[0]["date"])
    lead = (first.weekday() + 1) % 7  # sunday = 0
    cell, step, gx, gy = 12, 15, 44, 96
    cells, months, seen = [], [], set()

    for i, day in enumerate(days):
        k = i + lead
        col, row = divmod(k, 7)
        date = datetime.date.fromisoformat(day["date"])
        if date.day <= 7 and (date.year, date.month) not in seen and row == 0:
            seen.add((date.year, date.month))
            months.append((col, date.strftime("%b")))
        c = day["count"]
        delay = 1.0 + col * 0.03 + row * 0.02
        cells.append(
            f'<rect class="p" style="animation-delay:{delay:.2f}s" x="{gx + col * step}" y="{gy + row * step}" '
            f'width="{cell}" height="{cell}" rx="3" fill="{RAMP[level_for(c)]}">'
            f'<title>{day["date"]}: {c} contribution{"s" if c != 1 else ""}</title></rect>'
        )

    ncols = (len(days) + lead + 6) // 7
    right = gx + ncols * step - 3
    labels = "".join(
        f'<text x="{gx + col * step}" y="{gy + 7 * step + 16}" font-family="{MONO}" font-size="11" fill="{MUTED}">{m}</text>'
        for col, m in months
        if col < ncols - 12
    )
    legend_x = right - len(RAMP) * 14
    legend = "".join(
        f'<rect x="{legend_x + i * 14}" y="{gy + 7 * step + 6}" width="11" height="11" rx="2.5" fill="{c}"/>'
        for i, c in enumerate(RAMP)
    )
    h = gy + 7 * step + 44

    body = f"""
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<text class="r" {d(0.8)} x="42" y="62" font-family="{SERIF}" font-size="34" fill="{INK}">{rich(TEXT["heatmap"], TECH)}</text>
{''.join(cells)}
<g class="f" {d(2.4)}>{labels}
<text x="{legend_x - 8}" y="{gy + 7 * step + 16}" text-anchor="end" font-family="{MONO}" font-size="11" fill="{MUTED}">less</text>
{legend}
<text x="{legend_x + len(RAMP) * 14 + 2}" y="{gy + 7 * step + 16}" font-family="{MONO}" font-size="11" fill="{MUTED}">more</text></g>
"""
    write(
        "heatmap.svg",
        svg(
            W,
            h,
            body,
            ["serif", "serif-i", "mono"],
            f'Contribution graph: {data.get("total_contributions", 0):,} contributions in the last year',
        ),
    )


# ---- 6 · README -------------------------------------------------------------
def readme_block(who):
    """The generated part of README.md. No blank lines or gaps between cards, spacing is baked into the SVGs."""
    repos_url = f"https://github.com/{who['user']}?tab=repositories"

    def img(card, alt, width="100%"):
        return f'<img src="./cards/{card}.svg" width="{width}" alt="{escape(alt)}" />'

    def link(url, inner):
        return f'<a href="{escape(url)}">{inner}</a>'

    def repo_row(slug, prefix, picks):
        if not picks:
            return []
        title = (
            f'<picture><source media="(prefers-color-scheme: dark)" srcset="./cards/title-{slug}-dark.svg" />'
            f'{img(f"title-{slug}-light", TEXT[slug].replace("*", ""))}</picture>'
        )
        return [title, "".join(
            link(f"https://github.com/{who['user']}/{name}", img(f"{prefix}-{i + 1}", name, "33.333%"))
            for i, (name, *_rest) in enumerate(picks)
        )]

    rows = {
        "heatmap": [img("heatmap", f"{who['name']}'s contribution graph")],
        "activity": [img("activity", "Contributions in the last 12 months, by month, with streak and busiest day")],
        "tiles": [
            link(who["site_url"], img("build", f"{TEXT['build_label']}: project count", "50%"))
            + link(repos_url, img("stars", f"{TEXT['stars_label']}: total stars", "50%"))
        ],
        "stack": [link(repos_url, img("stack", "Languages across my GitHub repos"))] if who["langs"] else [],
        "starred": repo_row("starred", "repo", who["top"]),
        "recent": repo_row("recent", "recent", who["recent"]),
    }
    if unknown := [s for s in SECTIONS if s not in rows]:
        raise SystemExit(f"config.json: unknown sections {unknown}, pick from {list(rows)}")
    lines = [link(who["site_url"], img("hero", who["alt"])), *(line for s in SECTIONS for line in rows[s])]
    footer = " &nbsp;/&nbsp; ".join(link(url, escape(label)) for label, url in who["links"].items())
    return '<div align="center">\n' + "<br>\n".join(lines) + f'\n</div>\n\n<p align="center">\n{footer}\n</p>'


def update_readme(who):
    path = os.path.join(ROOT, "README.md")
    start, end = "<!-- cards:start -->", "<!-- cards:end -->"
    src = open(path, encoding="utf-8").read()
    if start not in src or end not in src:
        raise SystemExit(f"README.md needs {start} and {end} around the part to generate")
    new = src[: src.index(start) + len(start)] + "\n" + readme_block(who) + "\n" + src[src.index(end):]
    if new != src:
        with open(path, "w", encoding="utf-8") as f:
            f.write(new)
        print("updated README.md")


if __name__ == "__main__":
    if not os.path.exists(DATA):
        print(f"Error: {DATA} not found. Run fetch_contributions.py first.")
        exit(1)

    data = json.load(open(DATA))
    who = fetch_profile(data["username"])

    def fill(text):
        names = [n for n, *_ in who["top"]] or ["projects on GitHub"]
        for key, value in {
            "{top}": ", ".join(names), "{top1}": names[0],
            "{repos}": str(who["repo_count"]), "{stars}": str(who["total_stars"]),
        }.items():
            text = text.replace(key, value)
        return text

    hero(who)
    heatmap(data)
    activity(data)
    tile("build", TEXT["build_label"].upper(), TECH, f"{who['repo_count']}+", "projects", fill(TEXT["build"]), 3.1, 0)
    tile("stars", TEXT["stars_label"].upper(), LEARN, f"{who['total_stars']}", "stars", fill(TEXT["stars"]), 3.35, 1)
    if who["langs"]:
        stack_card(who["langs"])
    for slug, prefix, picks in (("starred", "repo", who["top"]), ("recent", "recent", who["recent"])):
        section_title(slug)
        for i, pick in enumerate(picks):
            repo_card(i, *pick, prefix=prefix)
    update_readme(who)
