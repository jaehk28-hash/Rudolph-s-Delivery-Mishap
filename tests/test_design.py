"""사진 배경과 색 변수."""
import os
import re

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


def test_photos(client, user):
    for name in ("bg-desktop", "bg-mobile", "santa"):
        for ext in ("webp", "jpg"):
            assert os.path.getsize(os.path.join(ROOT, "static", "img", f"{name}.{ext}")) <= 300 * 1024
            assert client.get(f"/static/img/{name}.{ext}").status_code == 200
    home = client.get("/").get_data(as_text=True)
    assert 'alt="선글라스를 낀 산타"' in home and 'class="bg-photo"' in home
    for path in ("/login", "/signup/email", "/bundle", "/leaderboard"):
        assert "img/santa" not in user.get(path, follow_redirects=True).get_data(as_text=True), path
