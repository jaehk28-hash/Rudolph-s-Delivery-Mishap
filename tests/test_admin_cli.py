import os

import db as dbm
from helpers import post, register, solve_and_claim


def admin_client(app):
    c = app.test_client()
    r = post(c, "/admin/login", {"password": "adminpw"})
    assert r.status_code == 302
    return c


def test_admin_disabled_without_password(tmp_path, clock):
    from conftest import make_app
    app = make_app(tmp_path, clock, ADMIN_PASSWORD="")
    c = app.test_client()
    assert c.get("/admin").status_code == 404
    assert post(c, "/admin/login", {"password": ""}).status_code == 404


def test_admin_requires_login(app, client):
    assert "관리자 비밀번호" in client.get("/admin").get_data(as_text=True)
    assert post(client, "/admin/login", {"password": "nope"}).status_code == 403
    assert client.get("/admin/export.csv").status_code == 403
    assert post(client, "/admin/gift/1/location", {"location": "x"}).status_code == 403
    assert post(client, "/admin/user/1/voucher").status_code == 403


def test_admin_dashboard_and_actions(app, tokens, make_user):
    u = make_user("adm")
    solve_and_claim(u, 1, tokens[1])
    a = admin_client(app)
    page = a.get("/admin").get_data(as_text=True)
    assert "총 참가자" in page and "퍼즐별 오답률" in page and "이름1" in page and "20201" in page
    post(a, "/admin/gift/1/location", {"location": "1층 로비"})
    post(a, "/admin/gift/1/check")
    page = a.get("/admin").get_data(as_text=True)
    assert "1층 로비" in page
    conn = dbm.connect(app.config["DB_PATH"])
    assert conn.execute("SELECT last_checked_ms FROM gifts WHERE id=1").fetchone()[0] is not None
    post(a, "/admin/user/1/voucher")
    assert conn.execute("SELECT pc_voucher FROM users WHERE id=1").fetchone()[0] == 1
    post(a, "/admin/user/1/voucher")
    assert conn.execute("SELECT pc_voucher FROM users WHERE id=1").fetchone()[0] == 0
    conn.close()


def test_admin_csv_has_bom_and_escapes_formulas(app, tokens):
    c = app.test_client()
    register(c, "csvuser", "2020100001", name="=SUM(1)")
    solve_and_claim(c, 1, tokens[1])
    a = admin_client(app)
    r = a.get("/admin/export.csv")
    assert r.status_code == 200 and r.data.startswith(b"\xef\xbb\xbf")
    text = r.data.decode("utf-8-sig")
    assert "csvuser" in text and "@khu.ac.kr" in text and "'=SUM(1)" in text and "2020100001" in text


def test_puzzle_wrong_rate_in_admin(app, tokens, user):
    from helpers import solve
    solve(user, 1, tokens[1], {"answer": "0"})
    solve(user, 1, tokens[1], {"answer": "9"})
    page = admin_client(app).get("/admin").get_data(as_text=True)
    assert "50.0%" in page


def test_cli_init_make_qr_reset_purge(app, tokens, tmp_path):
    runner = app.test_cli_runner()
    r = runner.invoke(args=["init-db"])
    assert r.exit_code == 0
    conn = dbm.connect(app.config["DB_PATH"])
    assert {x["id"]: x["token"] for x in conn.execute("SELECT id, token FROM gifts")} == tokens  # 재실행해도 토큰 유지
    out = tmp_path / "qr"
    r = runner.invoke(args=["make-qr", "--out", str(out)])
    assert r.exit_code == 0, r.output
    assert len([f for f in os.listdir(out) if f.endswith(".svg")]) == 8
    sheet = (out / "sheet.html").read_text(encoding="utf-8")
    assert sheet.count('class="page"') == 2 and sheet.count('class="card"') == 8 and "선물 #08" in sheet

    c = app.test_client()
    register(c, "tmpuser", "2020100001")
    solve_and_claim(c, 1, tokens[1])
    dbm.connect(app.config["DB_PATH"]).execute("UPDATE gifts SET location='3층' WHERE id=1")
    r = runner.invoke(args=["purge-personal", "--yes"])
    assert r.exit_code == 0
    row = conn.execute("SELECT real_name, student_id, email, nickname FROM users").fetchone()
    assert row["real_name"] == "" and row["student_id"] is None and row["email"] is None and row["nickname"] == "tmpuser"
    r = runner.invoke(args=["reset-data", "--yes"])
    assert r.exit_code == 0
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 0
    assert {x["id"]: x["token"] for x in conn.execute("SELECT id, token FROM gifts")} == tokens
    assert conn.execute("SELECT location FROM gifts WHERE id=1").fetchone()[0] == "3층"
    conn.close()


def test_security_headers_and_pages(client):
    r = client.get("/")
    assert "script-src 'self'" in r.headers["Content-Security-Policy"] and r.headers["X-Content-Type-Options"] == "nosniff"
    body = r.get_data(as_text=True)
    assert "[긴급]" in body and "전정대 일대 선물 8개 분실" in body and "루돌프의 배송 완료를 도와주세요!" in body
    assert "합계" not in body and "100,000원" not in body and "배달의민족 상품권 30,000원권" in body and "아센 이용권 30분" in body and "1시간" not in body and "khu_computer@khu.ac.kr" in body
    assert "<script>alert" not in body


def test_init_db_asks_before_deleting_extra_gifts(app, tokens, user):
    from helpers import solve
    conn = dbm.connect(app.config["DB_PATH"])
    for n in (9, 10, 11):
        conn.execute("INSERT INTO gifts(id, token) VALUES (?, ?)", (n, f"old{n}"))
    conn.execute("INSERT INTO claims(user_id, gift_id, claimed_ms) VALUES (1, 9, 1)")
    conn.execute("INSERT INTO attempts(user_id, gift_id, ts, ok) VALUES (1, 10, 1, 0)")
    ids = lambda: [r["id"] for r in conn.execute("SELECT id FROM gifts ORDER BY id")]
    runner = app.test_cli_runner()

    for answer in ("n\n", "\n", ""):  # 거절, 그냥 엔터, 입력 없음: 모두 유지
        r = runner.invoke(args=["init-db"], input=answer)
        assert r.exit_code == 0 and "경고" in r.output and "지우지 않았습니다" in r.output, r.output
        assert ids() == list(range(1, 12))

    r = runner.invoke(args=["init-db"], input="y\n")
    assert r.exit_code == 0 and "2개 삭제" in r.output, r.output
    assert ids() == list(range(1, 10))  # 회수 기록이 있는 9번은 남음
    assert conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 1
    assert {n: t for n, t in ((r["id"], r["token"]) for r in conn.execute("SELECT id, token FROM gifts")) if n <= 8} == tokens
    conn.close()


def test_init_db_without_extra_gifts_is_quiet(app):
    r = app.test_cli_runner().invoke(args=["init-db"])
    assert r.exit_code == 0 and "경고" not in r.output
