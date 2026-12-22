"""Draw the profile banner and stat cards from GitHub's contribution calendar.

Standard library only. Needs GITHUB_TOKEN. Text is drawn as outlines because
images in a README cannot load web fonts.
"""
import json
import math
import os
import pathlib
import urllib.request

LOGIN = "luimnae"
ROOT = pathlib.Path(__file__).resolve().parent.parent
FONTS = json.loads((ROOT / "scripts/glyphs.json").read_text(encoding="utf-8"))
WINE, DEEP, IVORY, GOLD, PALE = "#5e1f26", "#45151b", "#f2ede3", "#b08d57", "#d7bf8c"

QUERY = """query($login:String!){user(login:$login){contributionsCollection{
contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        {"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": "profile-readme"},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        body = json.load(res)
    if body.get("errors"):
        raise SystemExit(body["errors"])
    cal = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return cal["totalContributions"], [d["contributionCount"] for w in cal["weeks"] for d in w["contributionDays"]]


def text(s, x, y, size, fill, font="display", track=0):
    f = FONTS[font]
    k = size / f["upm"]
    parts, cx = [], 0
    for ch in s:
        adv, d = f["glyphs"][ch]
        if d:
            parts.append(f'<path transform="translate({cx:.0f})" d="{d}"/>')
        cx += adv + track / k
    return f'<g fill="{fill}" transform="translate({x} {y}) scale({k:.5f} {-k:.5f})">{"".join(parts)}</g>'


def smooth(values, sigma):
    r = int(sigma * 3) + 1
    kernel = [math.exp(-(i * i) / (2 * sigma * sigma)) for i in range(-r, r + 1)]
    out = []
    for i in range(len(values)):
        pairs = [(values[i + j], kernel[j + r]) for j in range(-r, r + 1) if 0 <= i + j < len(values)]
        out.append(sum(v * w for v, w in pairs) / sum(w for _, w in pairs))
    return out


def banner(days):
    w, h, layers = 1280, 440, 13
    body = [f'<rect width="{w}" height="{h}" rx="14" fill="url(#g)"/>',
            text("Luimnae", 62, 142, 124, IVORY),
            text("For the love of the game", 68, 194, 29, PALE, "body")]
    # Back ridges are the same year, smoothed harder; the front one is closest to the raw days.
    for n in range(layers):
        t = n / (layers - 1)
        line = smooth(days, 13 - 10.6 * t)
        peak = max(line) or 1
        base, height = 312 + 112 * t, 98 + 24 * t
        pts = " ".join(f"{i * w / (len(line) - 1):.1f},{base - v / peak * height:.1f}" for i, v in enumerate(line))
        body.append(f'<polygon points="0,{h} {pts} {w},{h}" fill="{DEEP}" fill-opacity="{0.25 + 0.6 * t:.2f}"/>'
                    f'<polyline points="{pts}" fill="none" stroke="{PALE if n == layers - 1 else GOLD}" '
                    f'stroke-width="{1 + 1.4 * t:.2f}" stroke-opacity="{0.3 + 0.7 * t:.2f}" stroke-linejoin="round"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="Luimnae">'
            f'<defs><linearGradient id="g" x2="0" y2="1"><stop stop-color="{WINE}"/><stop offset="1" stop-color="{DEEP}"/>'
            f'</linearGradient><clipPath id="c"><rect width="{w}" height="{h}" rx="14"/></clipPath></defs>'
            f'<g clip-path="url(#c)">{"".join(body)}</g></svg>\n')


def card(value, label):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="268" height="124" viewBox="0 0 268 124" role="img" '
            f'aria-label="{value} {label}"><rect width="268" height="124" rx="10" fill="{WINE}"/>'
            f'{text(value, 21, 68, 46, IVORY, "body")}{text(label, 23, 99, 14.5, PALE, "body")}</svg>\n')


def main():
    total, days = fetch()
    active = sum(1 for d in days if d)
    best = run = 0
    for d in days:
        run = run + 1 if d else 0
        best = max(best, run)
    out = ROOT / "assets"
    out.mkdir(exist_ok=True)
    files = {
        "banner.svg": banner(days),
        "contributions.svg": card(f"{total:,}", "contributions this past year"),
        "active-days.svg": card(str(active), "active days this past year"),
        "streak.svg": card(str(best), "days in a row, best run"),
    }
    for name, svg in files.items():
        (out / name).write_text(svg, encoding="utf-8", newline="\n")
    print(f"{total} contributions, {active} active days, best run {best}")


if __name__ == "__main__":
    main()
