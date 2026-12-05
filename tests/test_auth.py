from urllib.parse import parse_qs, urlsplit

from helpers import last_code, login, post, register, request_code, verify


def test_signup_and_login(client):
    r = register(client, "산타Fan", "2020100001")
    assert r.status_code == 302 and r.headers["Location"] == "/"
    # 로그아웃 후 로그인 (닉네임 대소문자 무시)
    post(client, "/logout")
    assert login(client, "산타fan").status_code == 302
    assert login(client, "산타Fan", "wrongpw").status_code == 200


def test_duplicate_nickname_and_student_id(client, app):
    register(client, "Rudolph", "2020100001")
    c2 = app.test_client()
    assert "이미 사용 중인 닉네임" in register(c2, "rudolph", "2020100002").get_data(as_text=True)
    assert "이미 가입된 학번" in register(c2, "other", "2020100001").get_data(as_text=True)
    assert register(c2, "other", "2020100002").status_code == 302


def test_signup_validation(client):
    bad = [
        dict(nick="a"), dict(nick="x" * 13), dict(nick="bad nick!"),
        dict(sid="1234567"), dict(sid="12345678901"), dict(sid="abcdefgh"), dict(pw="12345"),
    ]
    for i, b in enumerate(bad):
        r = register(client, b.get("nick", f"nick{i}"), b.get("sid", f"2021{i:06d}"), pw=b.get("pw", "secret1"))
        assert r.status_code == 200, b
    # 동의 없이 가입 불가
    verify(client)
    r = post(client, "/signup", {"nickname": "noconsent", "real_name": "a", "student_id": "20209999", "password": "secret1",
                                "phone": "01012345678"})
    assert r.status_code == 200 and "동의" in r.get_data(as_text=True)


def test_invalid_token_is_404(client, user, tokens):
    assert client.get("/g/1").status_code == 404
    assert client.get("/g/1?k=wrong").status_code == 404
    assert client.get(f"/g/9?k={tokens[1]}").status_code == 404
    assert client.get(f"/g/0?k={tokens[1]}").status_code == 404
    assert client.get(f"/g/2?k={tokens[1]}").status_code == 404  # 다른 QR 토큰
    assert client.get(f"/g/1?k={tokens[1]}").status_code == 200


def test_scan_signup_return_flow(client, tokens):
    url = f"/g/7?k={tokens[7]}"
    r = client.get(url)
    assert r.status_code == 302
    loc = urlsplit(r.headers["Location"])
    assert loc.path == "/signup" and parse_qs(loc.query)["next"] == [url]
    r = client.get(r.headers["Location"])  # 미인증이면 메일 인증부터
    assert urlsplit(r.headers["Location"]).path == "/signup/email"
    page = client.get(r.headers["Location"]).get_data(as_text=True)
    assert f'value="{url}"' in page  # next 가 폼에 유지됨
    r = verify(client, nxt=url)
    assert parse_qs(urlsplit(r.headers["Location"]).query)["next"] == [url]
    assert f'value="{url}"' in client.get(r.headers["Location"]).get_data(as_text=True)
    r = register(client, nxt=url)
    assert r.status_code == 302 and r.headers["Location"] == url
    page = client.get(url).get_data(as_text=True)
    assert 'data-stage="intro"' in page and "CASE NO. 07" in page


def test_login_returns_to_gift(client, app, tokens):
    c0 = app.test_client()
    register(c0, "olduser", "2020100005")
    url = f"/g/3?k={tokens[3]}"
    r = post(client, "/login", {"nickname": "olduser", "password": "secret1", "next": url})
    assert r.headers["Location"] == url


def test_unsafe_next_is_ignored(client, tokens):
    for nxt in ["https://evil.com", "//evil.com", "/admin", "/g/1", "/g/1?k=", "/g/1?k=abc&x=1", "javascript:alert(1)", "/g/1?k=<script>"]:
        c = client.application.test_client()
        r = register(c, f"nick{abs(hash(nxt)) % 10**6}", f"2022{abs(hash(nxt)) % 10**6:06d}", nxt=nxt)
        assert r.status_code == 302 and r.headers["Location"] == "/", nxt
    r = post(client, "/login", {"nickname": "nobody", "password": "x", "next": "https://evil.com"})
    assert r.status_code == 200


def test_session_cookie_flags(client):
    r = register(client)
    cookie = r.headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie and "Expires=" in cookie  # 45일 영구 쿠키


def test_secure_cookie_when_https(tmp_path, clock):
    from conftest import make_app
    app = make_app(tmp_path, clock, BASE_URL="https://siso.apps.khu-return.com")
    r = register(app.test_client())
    assert "Secure" in r.headers["Set-Cookie"]


def test_csrf_required(client, app):
    assert client.post("/signup", data={"nickname": "x"}).status_code == 400
    assert client.post("/login", data={"nickname": "x"}).status_code == 400
    assert client.post("/logout").status_code == 400
    assert client.post("/g/1/solve?k=x", json={"answer": "9"}).status_code == 400
    assert client.post("/g/1/claim?k=x").status_code == 400
    # 잘못된 토큰
    client.get("/login")
    assert client.post("/login", data={"nickname": "x", "csrf_token": "bad"}).status_code == 400


def test_login_rate_limit(tmp_path, clock):
    from conftest import make_app
    app = make_app(tmp_path, clock, RATE_LIMITS={"signup": (100, 60), "login": (3, 600), "admin": (3, 600), "solve": (100, 60),
                                                "mail_ip": (100, 60), "mail_addr": (100, 60),
                                                "leaderboard": (100, 60)})
    c = app.test_client()
    for _ in range(3):
        assert "맞지 않아요" in login(c, "nobody").get_data(as_text=True)
    assert "시도 횟수" in login(c, "nobody").get_data(as_text=True)
    clock.advance(minutes=11)  # 윈도우가 지나면 다시 허용
    assert "맞지 않아요" in login(c, "nobody").get_data(as_text=True)
