import re
from datetime import datetime, timezone

from helpers import solve_and_claim


def api(client):
    return client.get("/api/leaderboard").get_json()["rows"]


def order(client):
    return [(r["rank"], r["nickname"], r["count"]) for r in api(client)]


def take(client, tokens, clock, *gifts):
    for n in gifts:
        clock.advance(seconds=10)
        r = solve_and_claim(client, n, tokens[n])
    return r


def test_rank_changes_with_every_claim(tokens, clock, make_user, client):
    a, b = make_user("Aaa"), make_user("Bbb")
    make_user("Zero")
    assert order(client) == []
    take(a, tokens, clock, 1)
    assert order(client) == [(1, "Aaa", 1)]
    take(b, tokens, clock, 1)  # 같은 개수: 먼저 도달한 a 가 위
    assert order(client) == [(1, "Aaa", 1), (2, "Bbb", 1)]
    take(b, tokens, clock, 2)  # 개수가 많으면 위
    assert order(client) == [(1, "Bbb", 2), (2, "Aaa", 1)]
    take(a, tokens, clock, 2)  # 2개에는 b 가 먼저 도달
    assert order(client) == [(1, "Bbb", 2), (2, "Aaa", 2)]
    take(a, tokens, clock, 3)
    assert order(client) == [(1, "Aaa", 3), (2, "Bbb", 2)]  # 0개인 Zero 는 없음


def test_full_collectors_ordered_by_eighth_claim(tokens, clock, make_user, client):
    a, b = make_user("Aaa"), make_user("Bbb")
    take(a, tokens, clock, *range(1, 8))
    take(b, tokens, clock, *range(1, 8))
    done_b = take(b, tokens, clock, 8)
    done_a = take(a, tokens, clock, 8)
    assert order(client) == [(1, "Bbb", 8), (2, "Aaa", 8)]
    assert "1번째로 완주" in b.get(done_b.headers["Location"]).get_data(as_text=True)
    assert "2번째로 완주" in a.get(done_a.headers["Location"]).get_data(as_text=True)


def test_same_time_falls_back_to_claim_id(tokens, make_user, client):
    a, b = make_user("Aaa"), make_user("Bbb")
    solve_and_claim(b, 1, tokens[1])  # 시계를 멈춘 채 회수
    solve_and_claim(a, 1, tokens[1])
    assert [r["nickname"] for r in api(client)] == ["Bbb", "Aaa"]


def test_no_completion_message_before_full(user, tokens):
    r = solve_and_claim(user, 1, tokens[1])
    assert "번째로 완주" not in user.get(r.headers["Location"]).get_data(as_text=True)


def test_api_has_only_public_fields(tokens, make_user, client):
    u = make_user("PublicNick")
    solve_and_claim(u, 1, tokens[1])
    r = client.get("/api/leaderboard")
    body = r.get_data(as_text=True)
    assert r.get_json() == {"rows": [{"rank": 1, "nickname": "PublicNick", "count": 1, "time": "달성 12/01 12:00:00"}]}
    assert "이름1" not in body and "20201" not in body and "khu.ac.kr" not in body
    assert r.headers["Cache-Control"] == "no-store"


def test_pages_show_slots_and_my_row(app, tokens, make_user, client):
    u = make_user("Mine")
    solve_and_claim(u, 1, tokens[1])
    for path, empty in (("/", 2), ("/leaderboard", 5)):
        page = u.get(path).get_data(as_text=True)
        assert page.count("아직 없음") == empty and "1 / 8" in page, path
        assert 'class="winner me"' in page and "js/leaderboard.js" in page, path
        assert 'class="winner me"' not in client.get(path).get_data(as_text=True)
    assert "상위 6명 시상 · 많이 모은 순, 같으면 먼저 모은 순" in client.get("/leaderboard").get_data(as_text=True)


def test_only_top_six_are_highlighted(app, tokens, make_user, client):
    for _ in range(7):
        solve_and_claim(make_user(), 1, tokens[1])
    page = client.get("/leaderboard").get_data(as_text=True)
    assert page.count('<li class="winner') == 6 and page.count("<li class=") >= 7 and "아직 없음" not in page


def test_api_rate_limit(app, client):
    app.config["RATE_LIMITS"]["leaderboard"] = (2, 60)
    assert [client.get("/api/leaderboard").status_code for _ in range(3)] == [200, 200, 429]


def test_home_preview_shows_top_three_only(tokens, make_user, client):
    assert client.get("/").get_data(as_text=True).count("아직 없음") == 3
    for i in range(4):
        solve_and_claim(make_user(f"agent{i}"), 1, tokens[1])
    home = client.get("/").get_data(as_text=True)
    assert "우수 회수 대원 TOP 3" in home and 'data-limit="3"' in home and "전체 순위 보기" in home
    assert "agent2" in home and "agent3" not in home
    assert "agent3" in client.get("/leaderboard").get_data(as_text=True)


def utc(*args):
    return datetime(*args, tzinfo=timezone.utc)


def page_times(page):
    return re.findall(r'<span class="when">([^<]*)</span>', page)


def test_times_are_shown_in_korea_time(tokens, clock, make_user, client):
    a, b = make_user("Aaa"), make_user("Bbb")
    clock.dt = utc(2026, 11, 30, 0, 0, 5)  # UTC 자정 직후 = 한국 09:00
    solve_and_claim(a, 1, tokens[1])
    clock.dt = utc(2026, 11, 30, 15, 0, 1)  # 한국은 다음 날 00:00
    solve_and_claim(b, 1, tokens[1])
    expected = ["달성 11/30 09:00:05", "달성 12/01 00:00:01"]
    assert [r["time"] for r in api(client)] == expected
    assert page_times(client.get("/leaderboard").get_data(as_text=True)) == expected


def test_complete_label_and_tie_order_match_times(tokens, clock, make_user, client):
    a, b, c = make_user("Aaa"), make_user("Bbb"), make_user("Ccc")
    take(c, tokens, clock, *range(1, 9))  # 8/8
    take(b, tokens, clock, 1, 2)          # 같은 2개: b 가 먼저
    take(a, tokens, clock, 1, 2)
    rows = api(client)
    assert [r["nickname"] for r in rows] == ["Ccc", "Bbb", "Aaa"]
    assert [r["time"] for r in rows] == ["완료 12/01 12:01:20", "달성 12/01 12:01:40", "달성 12/01 12:02:00"]
    assert page_times(client.get("/leaderboard").get_data(as_text=True)) == [r["time"] for r in rows]


def test_times_only_on_leaderboard_and_no_private_data(tokens, make_user, client):
    u = make_user("PublicNick")
    solve_and_claim(u, 1, tokens[1])
    home = client.get("/").get_data(as_text=True)
    assert 'class="when"' not in home and "data-show-time" not in home and "달성" not in home
    for viewer in (client, u):
        for path in ("/leaderboard", "/api/leaderboard"):
            body = viewer.get(path).get_data(as_text=True)
            assert "이름1" not in body and "2020100001" not in body and "student" not in body, path
    page = client.get("/leaderboard").get_data(as_text=True)
    assert page.count('class="when"') == 1  # 빈 자리에는 시각 없음
