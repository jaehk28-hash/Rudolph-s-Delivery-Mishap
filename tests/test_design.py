"""일러스트 배경과 색 변수."""
import os
import re

import scenery
from helpers import ROOT

CSS = open(os.path.join(ROOT, "static", "css", "style.css"), encoding="utf-8").read()
VARS = dict(re.findall(r"(--[\w-]+):\s*(#[0-9a-f]{6}|#[0-9a-f]{3})\b", CSS))


def luminance(name):
    h = VARS[name][1:]
    h = h if len(h) == 6 else "".join(c * 2 for c in h)
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    r, g, b = [c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4 for c in rgb]
    return .2126 * r + .7152 * g + .0722 * b


def test_text_contrast():
    pairs = [(t, bg) for t in ("--text", "--text-muted", "--accent", "--success")
             for bg in ("--card-top", "--card", "--card-bottom", "--field")]
    pairs += [("--btn-text", "--btn-bg"), ("--danger-text", "--danger-bg"), ("--text", "--danger"),
              ("--on-success", "--success"), ("--accent-ink", "--accent")]
    for fg, bg in pairs:
        hi, lo = sorted((luminance(fg), luminance(bg)), reverse=True)
        assert (hi + .05) / (lo + .05) >= 4.5, (fg, bg)


def test_colors_only_in_root():
    body = CSS[CSS.index("}", CSS.index(":root {")) + 1:]
    assert re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", body) == []
    assert set(re.findall(r"var\((--[\w-]+)", CSS)) <= set(re.findall(r"(--[\w-]+):", CSS))


def test_background_is_drawn_not_photo(client, user):
    assert not os.path.exists(os.path.join(ROOT, "static", "img"))
    assert not re.search(r"url\(|image-set", CSS)
    for path in ("/", "/login", "/bundle", "/leaderboard"):
        page = user.get(path, follow_redirects=True).get_data(as_text=True)
        assert 'class="bg-scene"' in page and "village-wide" in page and "village-narrow" in page, path
        assert "<img" not in page and "<picture" not in page and 'rel="preload"' not in page, path


def test_village_svg_is_light_and_themed():
    svg = str(scenery.village())
    assert len(svg.encode()) < 45 * 1024
    assert not re.search(r"#[0-9a-fA-F]{3}|fill=|stroke=|<image|href", svg)  # 색은 CSS 변수로만
    used = {c for cls in re.findall(r'class="([^"]+)"', svg) for c in cls.split() if c.startswith("sc-")}
    assert all(f".{c}" in CSS for c in used)
    narrow = svg.split('village-narrow')[1]
    assert narrow.count('class="sc-wall"') < svg.split('village-narrow')[0].count('class="sc-wall"')
