"""객관식 오답 제한, 참여 대상·스팸메일함 안내."""
import threading

import pytest

import db as dbm
from helpers import claim, csrf, login, register, request_code, solve, verify

WARNING = "⚠️ 객관식 퀴즈는 2번 틀리면 그날은 더 도전할 수 없어요. 다음 날 0시부터 다시 시도할 수 있으니 신중하게 풀어주세요."
ONE_LEFT = "틀렸어요. 기회가 1번 남았어요."
LOCKED_NOW = "오늘은 더 도전할 수 없어요. 내일 0시부터 다시 시도할 수 있어요."
LOCKED_AGAIN = "내일 0시부터 다시 시도할 수 있어요"
ELIGIBILITY = "행사 참여 대상: 컴퓨터공학부 학생만 참여할 수 있어요."
SPAM = "인증 메일이 오지 않는다면 스팸메일함을 확인해주세요."
BAD = {3: {"answer": "산"}, 4: {"answer": "광호"}, 5: {"answers": ["월요일"]}, 8: {"answer": "광호"}}


def wrong(c, tokens, n):
    return solve(c, n, tokens[n], BAD[n])


def attempts(app, n):
    conn = dbm.connect(app.config["DB_PATH"])
    r = conn.execute("SELECT COUNT(*) FROM attempts WHERE gift_id=? AND ok=0", (n,)).fetchone()[0]
    conn.close()
    return r


def page(c, tokens, n):
    return c.get(f"/g/{n}?k={tokens[n]}").get_data(as_text=True)


@pytest.mark.parametrize("n", sorted(BAD))
def test_two_wrong_locks_until_midnight(user, tokens, app, clock, n):
    assert WARNING in page(user, tokens, n)
    d = wrong(user, tokens, n).get_json()
    assert d["message"] == ONE_LEFT and d["remaining"] == 1 and "day_locked" not in d
    assert 'data-day-locked="0"' in page(user, tokens, n)
    clock.set(2026, 12, 8, 16, 48)
    d = wrong(user, tokens, n).get_json()
    assert d["day_locked"] and d["message"] == LOCKED_NOW and d["remain"] == "7시간 12분"
    # 정답도 거부, 회수 불가, 대기 시간이 지나도 그대로
    for clock_args in ((2026, 12, 8, 17, 0), (2026, 12, 8, 23, 59, 59)):
        clock.set(*clock_args)
        r = solve(user, n, tokens[n])
        assert r.status_code == 403 and r.get_json()["day_locked"] and r.get_json()["ok"] is False
        assert wrong(user, tokens, n).status_code == 403
    assert claim(user, n, tokens[n]).status_code == 403 and attempts(app, n) == 2
    html = page(user, tokens, n)
    assert 'data-day-locked="1"' in html and LOCKED_AGAIN in html and WARNING in html
    assert 'id="day-lock-remain">1분<' in html
    assert 'type="submit" disabled>' in html and html.count(" disabled>") >= 3
    clock.set(2026, 12, 9, 0, 0)  # KST 0시
    assert 'data-day-locked="0"' in page(user, tokens, n)
    assert wrong(user, tokens, n).get_json()["message"] == ONE_LEFT  # 횟수도 0부터
    assert solve(user, n, tokens[n]).get_json()["ok"]
    assert claim(user, n, tokens[n]).status_code == 303


def test_one_wrong_then_correct(user, tokens):
    wrong(user, tokens, 3)
    assert solve(user, 3, tokens[3]).get_json()["ok"]
    assert claim(user, 3, tokens[3]).status_code == 303


def test_lock_is_per_quiz_and_per_user(user, tokens, app):
    other = app.test_client()
    register(other, "other", "2020200002")
    wrong(user, tokens, 3), wrong(user, tokens, 3)
    assert solve(user, 3, tokens[3]).status_code == 403
    assert solve(user, 4, tokens[4]).get_json()["ok"]
    assert solve(user, 1, tokens[1]).get_json()["ok"]
    assert solve(other, 3, tokens[3]).get_json()["ok"]


def test_lock_follows_account_not_browser(user, app, tokens):
    wrong(user, tokens, 3), wrong(user, tokens, 3)
    fresh = app.test_client()  # 다른 기기 / 시크릿 창
    login(fresh, "tester")
    assert solve(fresh, 3, tokens[3]).status_code == 403
    assert LOCKED_AGAIN in page(fresh, tokens, 3)


def test_text_quiz_keeps_old_rule(user, tokens):
    for _ in range(2):
        assert solve(user, 1, tokens[1], {"answer": "0"}).get_json()["locked"] is False
    assert WARNING not in page(user, tokens, 1)
    assert solve(user, 1, tokens[1]).get_json()["ok"]


def test_concurrent_wrong_answers(user, app, tokens):
    clients = [app.test_client() for _ in range(12)]
    ready = []
    for c in clients:
        login(c, "tester")
        ready.append((c, csrf(c)))
    barrier, results = threading.Barrier(len(ready)), []

    def go(c, t):
        barrier.wait()
        r = c.post(f"/g/3/solve?k={tokens[3]}",
                   json=BAD[3], headers={"X-CSRF-Token": t})
        results.append((r.status_code, r.get_json().get("remaining"), r.get_json().get("day_locked")))

    threads = [threading.Thread(target=go, args=x) for x in ready]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert attempts(app, 3) == 2
    assert sorted(results, key=str) == sorted([(200, 1, None), (200, None, True)] + [(403, None, True)] * 10, key=str)


def test_after_event_shows_ended_first(user, tokens, clock):
    clock.set(2026, 12, 10, 16, 0)
    wrong(user, tokens, 3), wrong(user, tokens, 3)
    clock.set(2026, 12, 10, 16, 30)
    html = page(user, tokens, 3)
    assert "이벤트가 종료되었어요" in html and LOCKED_AGAIN not in html
    r = solve(user, 3, tokens[3])
    assert r.status_code == 409 and r.get_json()["message"] == "이벤트가 종료되었어요"


def test_eligibility_and_spam_notices(client):
    home = client.get("/").get_data(as_text=True)
    assert ELIGIBILITY in home and "퀴즈별로 하루 2번 틀리면" in home
    entry = client.get("/signup/email").get_data(as_text=True)
    assert ELIGIBILITY in entry
    request_code(client, "spam@khu.ac.kr")
    sent = client.get("/signup/email").get_data(as_text=True)
    assert sent.count(SPAM) == 2 and "코드 다시 받기" in sent and ELIGIBILITY in sent
    verify(client, "other@khu.ac.kr")
    assert ELIGIBILITY in client.get("/signup").get_data(as_text=True)
