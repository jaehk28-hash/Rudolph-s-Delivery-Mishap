import threading

import db as dbm
from conftest import count_claims
from helpers import claim, login, post, register, solve, solve_and_claim


def gift_url(tokens, n):
    return f"/g/{n}?k={tokens[n]}"


def test_claim_success_flow(user, tokens, app):
    r = solve_and_claim(user, 1, tokens[1])
    assert r.status_code == 303 and r.headers["Location"].startswith("/g/1/done?k=")
    page = user.get(r.headers["Location"]).get_data(as_text=True)
    assert "선물 #01 회수 완료!" in page and "루돌프의 배송을 도와주셔서 감사합니다." in page
    assert "나의 선물 보따리: 1개 / 8개" in page
    assert count_claims(app) == 1


def test_claim_without_solving_is_rejected(user, tokens, app):
    r = claim(user, 1, tokens[1])
    assert r.status_code == 403 and count_claims(app) == 0
    # 다른 QR 의 unlock 으로는 회수 불가
    assert solve(user, 2, tokens[2]).get_json()["ok"]
    assert claim(user, 1, tokens[1]).status_code == 403
    assert count_claims(app) == 0


def test_unlock_expires_after_30_min(user, tokens, app, clock):
    assert solve(user, 1, tokens[1]).get_json()["ok"]
    clock.advance(minutes=31)
    assert claim(user, 1, tokens[1]).status_code == 403
    assert count_claims(app) == 0


def test_unlock_is_single_use(user, tokens, app):
    solve_and_claim(user, 1, tokens[1])
    assert claim(user, 1, tokens[1]).status_code == 303  # 이미 회수 -> 안내 화면으로
    assert count_claims(app) == 1


def test_claim_requires_login_and_token(client, tokens, app):
    r = claim(client, 1, tokens[1])
    assert r.status_code == 302 and "/signup" in r.headers["Location"]
    assert post(client, "/g/1/claim?k=bad").status_code == 404


def test_duplicate_claim_shows_already_screen(user, tokens, app):
    solve_and_claim(user, 1, tokens[1])
    page = user.get(gift_url(tokens, 1)).get_data(as_text=True)
    assert "내가 이미 회수한 선물이에요." in page and "추가 점수는 지급되지 않습니다." in page
    assert "나의 선물 보따리 보기" in page and 'data-stage="puzzle"' not in page
    assert solve(user, 1, tokens[1]).status_code == 409
    assert count_claims(app) == 1


def test_no_daily_limit_and_completion_message(user, tokens, app):
    for n in range(1, 9):
        r = solve_and_claim(user, n, tokens[n])
    assert count_claims(app) == 8
    page = user.get(r.headers["Location"]).get_data(as_text=True)
    assert "8개 / 8개" in page and "1번째로 완주" in page


def test_event_window(user, tokens, app, clock):
    clock.set(2026, 11, 29, 23, 59, 59)
    page = user.get(gift_url(tokens, 1)).get_data(as_text=True)
    assert "아직 시작 전" in page and 'data-stage="puzzle"' not in page
    assert solve(user, 1, tokens[1]).status_code == 409
    clock.set(2026, 11, 30, 0, 0, 0)
    assert 'data-stage="puzzle"' in user.get(gift_url(tokens, 1)).get_data(as_text=True)
    clock.set(2026, 12, 11, 23, 59, 59)
    solve_and_claim(user, 1, tokens[1])
    assert count_claims(app) == 1
    # 풀어 두고 행사 종료 후 회수 시도
    clock.set(2026, 12, 11, 23, 59, 58)
    assert solve(user, 2, tokens[2]).get_json()["ok"]
    clock.set(2026, 12, 12, 0, 0, 0)
    assert claim(user, 2, tokens[2]).status_code == 303
    assert count_claims(app) == 1
    page = user.get(gift_url(tokens, 3)).get_data(as_text=True)
    assert "배송 완료!" in page and "여러분 덕분에 종강 선물이 무사히 도착했습니다." in page
    assert solve(user, 3, tokens[3]).status_code == 409


def test_ranking_is_first_to_complete(app, tokens, make_user):
    a, b, c = make_user("Aaa"), make_user("Bbb"), make_user("Ccc")
    for n in range(1, 8):  # a 가 먼저 7개
        solve_and_claim(a, n, tokens[n])
    for n in range(1, 9):  # b 가 먼저 완주 (같은 시각이어도 순서가 갈림)
        solve_and_claim(b, n, tokens[n])
    page = c.get("/leaderboard").get_data(as_text=True)
    assert page.count("30,000원") == 1 + 1 and page.count('class=" winner"') == 1  # 미완주자는 상금 없음 (+1 은 하단 안내)
    solve_and_claim(a, 8, tokens[8])
    page = a.get("/leaderboard").get_data(as_text=True)
    assert page.index("Bbb") < page.index("Aaa") and "Ccc" not in page
    assert page.count('winner"') == 2 and 'class="me' in page


def test_incomplete_user_has_no_rank(user, tokens):
    solve_and_claim(user, 1, tokens[1])
    assert "아직 완주한 대원이 없어요" in user.get("/").get_data(as_text=True)


def test_leaderboard_hides_personal_info(make_user, tokens, client):
    u = make_user("PublicNick")
    solve_and_claim(u, 1, tokens[1])
    for path in ("/leaderboard", "/", "/bundle"):
        body = u.get(path).get_data(as_text=True)
        assert "이름1" not in body and "20201" not in body, path
    body = client.get("/leaderboard").get_data(as_text=True)
    assert "PublicNick" in body and "이름1" not in body and "2020100001" not in body


def test_bundle_page(user, tokens):
    solve_and_claim(user, 1, tokens[1])
    page = user.get("/bundle").get_data(as_text=True)
    assert page.count('class="slot got"') == 1 and page.count('class="slot lock"') == 7
    assert page.count("art-computer") == 1 and 'aria-label="선물 1개 회수, 8개 중"' in page
    assert 'class="stats"' not in page and "progressbar" not in page


def test_exclusive_claim_mode(tmp_path, clock):
    from conftest import make_app
    app = make_app(tmp_path, clock, EXCLUSIVE_CLAIM=True)
    conn = dbm.connect(app.config["DB_PATH"])
    tokens = {r["id"]: r["token"] for r in conn.execute("SELECT id, token FROM gifts")}
    conn.close()
    a, b = app.test_client(), app.test_client()
    register(a, "first", "2020000001"); register(b, "second", "2020000002")
    assert solve(b, 1, tokens[1]).get_json()["ok"]   # b 는 먼저 풀어 둠
    solve_and_claim(a, 1, tokens[1])
    page = b.get(f"/g/1?k={tokens[1]}").get_data(as_text=True)
    assert "한발 늦었어요!" in page and "이 선물은 다른 대원이 이미 회수했습니다." in page and "다른 선물을 찾아주세요!" in page
    assert claim(b, 1, tokens[1]).status_code == 303
    assert count_claims(app, "second") == 0 and count_claims(app, "first") == 1
    assert solve(b, 1, tokens[1]).status_code == 409


def test_default_mode_allows_multiple_users_per_gift(app, tokens, make_user):
    a, b = make_user(), make_user()
    solve_and_claim(a, 1, tokens[1]); solve_and_claim(b, 1, tokens[1])
    assert count_claims(app) == 2


def _threaded(fn, args_list):
    errors = []

    def run(args):
        try:
            fn(*args)
        except Exception as e:  # pragma: no cover
            errors.append(e)
    ts = [threading.Thread(target=run, args=(a,)) for a in args_list]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not errors, errors


def test_concurrent_duplicate_claims(app, tokens, make_user):
    u = make_user("dup")
    assert solve(u, 1, tokens[1]).get_json()["ok"]
    from helpers import csrf
    clients = []
    for _ in range(8):
        c = app.test_client()
        login(c, "dup")
        clients.append((c, csrf(c)))
    barrier = threading.Barrier(8)

    def go(i):
        c, t = clients[i]
        barrier.wait()
        c.post(f"/g/1/claim?k={tokens[1]}", data={"csrf_token": t})
    _threaded(go, [(i,) for i in range(8)])
    assert count_claims(app, "dup") == 1


def test_concurrent_exclusive(tmp_path, clock):
    from conftest import make_app
    from helpers import csrf
    app = make_app(tmp_path, clock, EXCLUSIVE_CLAIM=True)
    conn = dbm.connect(app.config["DB_PATH"])
    token = conn.execute("SELECT token FROM gifts WHERE id=1").fetchone()[0]
    conn.close()
    users = []
    for i in range(6):
        c = app.test_client()
        register(c, f"ex{i}", f"2020000{i:03d}")
        assert solve(c, 1, token)["ok"] if False else solve(c, 1, token).get_json()["ok"]
        users.append((c, csrf(c)))
    barrier = threading.Barrier(6)

    def go(i):
        c, t = users[i]
        barrier.wait()
        c.post(f"/g/1/claim?k={token}", data={"csrf_token": t})
    _threaded(go, [(i,) for i in range(6)])
    assert count_claims(app) == 1
