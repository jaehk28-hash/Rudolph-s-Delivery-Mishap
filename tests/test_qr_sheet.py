import re

import segno

import db as dbm
from helpers import post

SVG = re.compile(r'<article class="sticker" data-gift="(\d+)">.*?(<svg.*?</svg>).*?<span class="no">#(\d+)</span>', re.S)


def admin(app):
    c = app.test_client()
    post(c, "/admin/login", {"password": "adminpw"})
    return c


def expected_svg(app, n, token):
    url = f"{app.config['BASE_URL'].rstrip('/')}/g/{n}?k={token}"
    return segno.make(url, error="q", boost_error=False).svg_inline(border=2, omitsize=True)


def test_requires_admin_login(client, user):
    for c in (client, user):  # 비로그인, 일반 참가자
        r = c.get("/admin/qr-sheet")
        assert r.status_code == 302 and r.headers["Location"] == "/admin"


def test_disabled_without_admin_password(tmp_path, clock):
    from conftest import make_app
    app = make_app(tmp_path, clock, ADMIN_PASSWORD="")
    assert app.test_client().get("/admin/qr-sheet").status_code == 404


def test_each_number_has_its_own_token(app, tokens):
    r = admin(app).get("/admin/qr-sheet")
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store"
    page = r.get_data(as_text=True)
    cards = SVG.findall(page)
    assert [(int(a), int(b)) for a, _svg, b in cards] == [(n, n) for n in range(1, 9)]
    for n, svg, _label in cards:
        assert svg.strip() == expected_svg(app, int(n), tokens[int(n)]).strip(), n
        assert 'viewBox="' in svg and " width=" not in svg.split(">")[0]  # 크기 조절 시 잘리지 않게
    assert page.count('<section class="sheet">') == 2
    assert segno.make("x", error="q", boost_error=False).error == "Q"


def test_ignores_gifts_above_total(app, tokens):
    dbm.connect(app.config["DB_PATH"]).execute("INSERT INTO gifts(id, token) VALUES (9, 'old')")
    assert len(SVG.findall(admin(app).get("/admin/qr-sheet").get_data(as_text=True))) == 8


def test_cli_sheet_svg_is_scalable(app, tmp_path):
    out = tmp_path / "qr"
    assert app.test_cli_runner().invoke(args=["make-qr", "--out", str(out)]).exit_code == 0
    sheet = (out / "sheet.html").read_text(encoding="utf-8")
    assert sheet.count('<svg viewBox="') == 8
