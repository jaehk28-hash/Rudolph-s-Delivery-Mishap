"""전화번호·복수전공·추가 혜택·행사 기간."""
import logging

import pytest

import db as dbm
from config import parse_when
from helpers import login, post, register, solve_and_claim, verify
from test_admin_cli import admin_client

FULL = ("01098765432", "010-9876-5432")


def row(app, nick="tester"):
    conn = dbm.connect(app.config["DB_PATH"])
    r = conn.execute("SELECT * FROM users WHERE nickname=?", (nick,)).fetchone()
    conn.close()
    return r


def clear_phones(app):
    dbm.connect(app.config["DB_PATH"]).execute("UPDATE users SET phone=''")


@pytest.mark.parametrize("raw,saved", [
    ("010-9876-5432", "01098765432"), (" 010 9876 5432 ", "01098765432"), ("0101234567", "0101234567"),
])
def test_phone_is_normalized(client, app, raw, saved):
    assert register(client, phone=raw).status_code == 302
    assert row(app)["phone"] == saved


@pytest.mark.parametrize("bad", [
    "", "01112345678", "0212345678", "010123456", "010123456789", "010-abcd-5678",
    "010.1234.5678", "+821012345678", "010\uff11\uff12\uff13\uff14\uff15\uff16\uff17\uff18",
])
def test_phone_is_required_and_validated(client, app, bad):
    r = register(client, phone=bad)
    assert r.status_code == 200 and "010으로 시작하는" in r.get_data(as_text=True)
    assert row(app) is None


def test_signup_form_texts(client):
    verify(client)
    page = client.get("/signup").get_data(as_text=True)
    assert 'name="phone"' in page and "상품 수령을 위해 정확히 기입해주세요." in page
    assert "경품 전달 목적으로만 사용하며 이벤트 종료 후 삭제됩니다." in page
    assert "컴퓨터공학과 복수전공이면 체크해주세요" in page
    assert 'name="double_major">' in page  # 기본 해제


def test_double_major_is_optional(app, make_user):
    make_user("single")
    assert row(app, "single")["double_major"] == 0
    register(app.test_client(), "double", "2020999999", double_major="on")
    assert row(app, "double")["double_major"] == 1


def test_phone_never_public_and_masked_for_admin(app, tokens, caplog):
    caplog.set_level(logging.DEBUG)
    u = app.test_client()
    register(u, "winner", phone=FULL[1], double_major="on")
    for n in (1, 2, 3):
        solve_and_claim(u, n, tokens[n])
    other = app.test_client()
    for path in ("/", "/leaderboard", "/api/leaderboard", "/bundle", f"/g/4?k={tokens[4]}"):
        for c in (u, other):
            body = c.get(path).get_data(as_text=True)
            assert not any(v in body for v in FULL + ("5432",)), path
    a = admin_client(app)
    page = a.get("/admin").get_data(as_text=True)
    csv = a.get("/admin/export.csv").data.decode("utf-8-sig")
    for body in (page, csv):
        assert "010-****-5432" in body and not any(v in body for v in FULL) and "복수전공" in body
    assert ",010-****-5432,O,3," in csv and "배달의민족 상품권 30,000원권" in csv
    contacts = a.get("/admin/contacts")
    assert "010-9876-5432" in contacts.get_data(as_text=True) and contacts.headers["Cache-Control"] == "no-store"
    for c in (u, other):
        assert c.get("/admin/contacts").headers["Location"] == "/admin"
    assert not any(v in caplog.text for v in FULL)


def test_monster_count_and_over_limit(app, tokens, make_user):
    app.config["MONSTER_LIMIT"] = 1
    two, three, four = make_user("TwoGifts"), make_user("ThreeGifts"), make_user("FourGifts")
    for c, k in ((two, 2), (three, 3)):
        for n in range(1, k + 1):
            solve_and_claim(c, n, tokens[n])
    a = admin_client(app)
    section = lambda: a.get("/admin").get_data(as_text=True).split('id="monster"')[1].split("</section>")[0]
    assert "<b>1명</b>" in section() and "ThreeGifts" in section() and "TwoGifts" not in section()
    assert "초과" not in section()
    for n in range(1, 5):
        r = solve_and_claim(four, n, tokens[n])
    assert r.status_code == 303  # 한도를 넘어도 차단하지 않음
    assert "<b>2명</b>" in section() and "1명 초과" in section()


def test_existing_user_is_asked_for_phone(app, tokens, make_user, clock):
    u = make_user("older")
    clear_phones(app)
    url = f"/g/1?k={tokens[1]}"
    assert "전화번호 입력하기" in u.get("/").get_data(as_text=True)
    assert u.get(url).status_code == 200  # 안내만 하고 막지는 않음
    r = login(app.test_client(), "older")
    assert r.headers["Location"] == "/phone"
    assert "010으로 시작하는" in post(u, "/phone", {"phone": "123", "consent": "on"}).get_data(as_text=True)
    assert "동의해 주세요" in post(u, "/phone", {"phone": FULL[0]}).get_data(as_text=True)
    r = post(u, "/phone", {"phone": FULL[1], "consent": "on", "next": url})
    assert r.headers["Location"] == url and row(app, "older")["phone"] == FULL[0]
    assert "전화번호 입력하기" not in u.get("/").get_data(as_text=True)
    # 이미 있으면 덮어쓰지 않음
    post(u, "/phone", {"phone": "01011112222", "consent": "on"})
    assert row(app, "older")["phone"] == FULL[0]
    # 행사가 끝나면 (삭제 후에도) 다시 묻지 않음
    clear_phones(app)
    clock.set(2026, 12, 10, 16, 30)
    assert "전화번호 입력하기" not in u.get("/").get_data(as_text=True)


def test_purge_phones_only(app, tokens, make_user):
    solve_and_claim(make_user("keep"), 1, tokens[1])
    runner = app.test_cli_runner()
    assert runner.invoke(args=["purge-phones"], input="n\n").exit_code != 0
    assert row(app, "keep")["phone"]
    r = runner.invoke(args=["purge-phones", "--yes"])
    assert r.exit_code == 0 and "1건" in r.output
    kept = row(app, "keep")
    assert kept["phone"] == "" and kept["real_name"] and kept["student_id"] and kept["email"]
    conn = dbm.connect(app.config["DB_PATH"])
    assert conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 1
    assert {x["id"]: x["token"] for x in conn.execute("SELECT id, token FROM gifts")} == tokens


def test_migration_keeps_data_and_tokens(tmp_path, clock):
    from conftest import make_app
    path = str(tmp_path / "test.db")
    old_schema = dbm.SCHEMA.replace(",\n    phone TEXT NOT NULL DEFAULT '',\n    double_major INTEGER NOT NULL DEFAULT 0", "")
    assert old_schema != dbm.SCHEMA
    conn = dbm.connect(path)
    conn.executescript(old_schema)
    conn.execute("INSERT INTO gifts(id, token, location) VALUES (1, 'printed-token', '1층')")
    conn.execute("INSERT INTO users(nickname, nickname_lower, pw_hash, created_ms) VALUES ('old', 'old', 'x', 1)")
    conn.execute("INSERT INTO claims(user_id, gift_id, claimed_ms) VALUES (1, 1, 1)")
    from app import create_app
    create_app({"DB_PATH": path, "SECRET_KEY": "s", "PUZZLE_MAP_PATH": str(tmp_path / "m.json")})  # 재시작만으로 마이그레이션
    u = conn.execute("SELECT * FROM users").fetchone()
    assert (u["nickname"], u["phone"], u["double_major"]) == ("old", "", 0)
    make_app(tmp_path, clock)  # init-db 를 다시 해도 안전
    g = conn.execute("SELECT * FROM gifts WHERE id=1").fetchone()
    assert (g["token"], g["location"]) == ("printed-token", "1층")
    assert conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 1


def test_period_and_prize_texts(client, user, tokens, clock):
    home = client.get("/").get_data(as_text=True)
    assert "2026년 12월 07일(월) 10:30 - 12월 10일(목) 16:30" in home
    assert "시상 · 배달의 민족 상품권" in home and "배달의민족 상품권 30,000원권" in home
    assert home.index("참가 혜택") < home.index("추가 혜택")
    assert "선물 QR 3개 이상 회수 시 몬스터 에너지 울트라 1캔 (총 70개)" in home
    assert "배달의민족 상품권 30,000원권" in client.get("/leaderboard").get_data(as_text=True)
    assert "진행 2일차 / 4일" in home
    clock.set(2026, 12, 7, 9, 0)
    assert "D-DAY · 10:30 시작" in client.get("/").get_data(as_text=True)
    assert "2026년 12월 07일(월) 10:30에 시작" in user.get(f"/g/1?k={tokens[1]}").get_data(as_text=True)
    clock.set(2026, 12, 10, 16, 30)
    assert ">종료</p>" in client.get("/").get_data(as_text=True)


def test_parse_when():
    assert parse_when("2026-12-10T16:30:00+09:00", end=True).isoformat() == "2026-12-10T16:30:00+09:00"
    assert parse_when("2026-12-07T10:30").isoformat() == "2026-12-07T10:30:00+09:00"
    assert parse_when("2026-12-07T01:30:00+00:00").isoformat() == "2026-12-07T10:30:00+09:00"
    assert parse_when("2026-12-10", end=True).isoformat() == "2026-12-11T00:00:00+09:00"
