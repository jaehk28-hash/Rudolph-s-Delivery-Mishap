import db as dbm
from helpers import last_code, post, register, request_code, verify

EMAIL = "rudolph@khu.ac.kr"


def enter(client, code):
    return post(client, "/signup/email/code", {"code": code})


def wrong(code):
    return f"{(int(code) + 1) % 10 ** 6:06d}"


def test_signup_blocked_without_verification(client, app):
    assert client.get("/signup").headers["Location"] == "/signup/email"
    r = post(client, "/signup", {"nickname": "skip", "real_name": "a", "student_id": "20200001",
                                 "password": "secret1", "consent": "on", "phone": "01012345678"})
    assert r.headers["Location"] == "/signup/email"
    assert dbm.connect(app.config["DB_PATH"]).execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0


def test_only_khu_addresses(client, app):
    for bad in ["a@gmail.com", "a@khu.ac.kr.evil.com", "a@sub.khu.ac.kr", "a+1@khu.ac.kr", "@khu.ac.kr",
                "a@khu.ac.kr\nBcc: x@y.com"]:
        assert request_code(client, bad).status_code == 200, bad
    assert app.outbox == []
    assert request_code(client, "  Rudolph@KHU.ac.kr ").status_code == 303
    assert app.outbox[0][0] == EMAIL


def test_code_not_exposed_and_wrong_code_limit(client, app):
    request_code(client, EMAIL)
    code = last_code(app)
    assert code not in client.get("/signup/email").get_data(as_text=True)
    with client.session_transaction() as s:
        assert code not in str(dict(s))
    for _ in range(5):
        assert "맞지 않아요" in enter(client, wrong(code)).get_data(as_text=True)
    assert "다시 받아" in enter(client, code).get_data(as_text=True)  # 5회 초과 후에는 정답도 거부


def test_code_expires_and_resend_cooldown(client, app, clock):
    request_code(client, EMAIL)
    old = last_code(app)
    assert "방금 보냈어요" in request_code(client, EMAIL).get_data(as_text=True)
    assert len(app.outbox) == 1
    clock.advance(minutes=11)
    assert "만료" in enter(client, old).get_data(as_text=True)
    request_code(client, EMAIL)
    assert enter(client, last_code(app)).status_code == 303


def test_verification_expires(client, clock):
    verify(client, EMAIL)
    assert client.get("/signup").status_code == 200
    clock.advance(minutes=31)
    assert client.get("/signup").headers["Location"] == "/signup/email"


def test_one_account_per_email(client, app):
    other = app.test_client()
    verify(other, EMAIL)  # 같은 메일로 두 브라우저가 인증해도
    assert register(client, "first", "2020100001", email=EMAIL).status_code == 302
    r = post(other, "/signup", {"nickname": "second", "real_name": "a", "student_id": "2020100002",
                                "password": "secret1", "consent": "on", "phone": "01012345678"})
    assert "이미 가입된 메일" in r.get_data(as_text=True)
    assert "이미 가입된 메일" in request_code(app.test_client(), EMAIL).get_data(as_text=True)


def test_address_rate_limit(client, app, clock):
    app.config["RATE_LIMITS"]["mail_addr"] = (2, 3600)
    for _ in range(2):
        assert request_code(client, EMAIL).status_code == 303
        clock.advance(minutes=2)
    assert "시도 횟수" in request_code(client, EMAIL).get_data(as_text=True)
    assert len(app.outbox) == 2


def test_send_failure_allows_retry(client, app):
    def boom(*a):
        raise OSError("smtp down")
    ok = app.config["MAIL_SEND"]
    app.config["MAIL_SEND"] = boom
    assert "보내지 못했어요" in request_code(client, EMAIL).get_data(as_text=True)
    app.config["MAIL_SEND"] = ok
    assert request_code(client, EMAIL).status_code == 303  # 대기 없이 재시도


def test_init_db_migrates_old_users_table(tmp_path):
    conn = dbm.connect(str(tmp_path / "old.db"))
    conn.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, nickname TEXT)")
    dbm.init_db(conn, 1)
    dbm.init_db(conn, 1)
    assert "email" in {r["name"] for r in conn.execute("PRAGMA table_info(users)")}
