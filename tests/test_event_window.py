"""행사 시작/종료 시각 설정(EVENT_START, EVENT_END) 테스트."""
from datetime import datetime

import pytest

from config import KST, parse_event_window
from conftest import make_app
from helpers import Clock, register


def build(tmp_path, start, end, now=(2026, 12, 8, 12, 0, 0)):
    clock = Clock(datetime(*now, tzinfo=KST))
    app = make_app(tmp_path, clock, EVENT_START=start, EVENT_END=end)
    return app, clock


def states(app, clock, *moments):
    out = []
    for m in moments:
        clock.set(*m)
        with app.app_context():
            from app import event_state
            out.append(event_state())
    return out


def test_date_only_means_whole_days(tmp_path):
    app, clock = build(tmp_path, "2026-12-07", "2026-12-10")
    assert app.config["EVENT_START_DT"].isoformat() == "2026-12-07T00:00:00+09:00"
    assert states(app, clock,
                  (2026, 12, 6, 23, 59, 59), (2026, 12, 7, 0, 0, 0),
                  (2026, 12, 10, 23, 59, 59), (2026, 12, 11, 0, 0, 0)) == ["before", "during", "during", "after"]


@pytest.mark.parametrize("start,end", [
    ("2026-12-07 10:30", "2026-12-10 16:30"),
    ("2026-12-07T10:30:00+09:00", "2026-12-10T16:30:00+09:00"),
])
def test_time_boundaries(tmp_path, start, end):
    app, clock = build(tmp_path, start, end)
    assert states(app, clock,
                  (2026, 12, 7, 10, 29, 59), (2026, 12, 7, 10, 30, 0),
                  (2026, 12, 10, 16, 29, 59), (2026, 12, 10, 16, 30, 0)) == ["before", "during", "during", "after"]


def test_pages_before_and_after(tmp_path):
    app, clock = build(tmp_path, "2026-12-07 10:30", "2026-12-10 16:30", now=(2026, 12, 7, 10, 29, 59))
    c = app.test_client()
    register(c)
    import db as dbm
    conn = dbm.connect(app.config["DB_PATH"])
    g = conn.execute("SELECT token FROM gifts WHERE id=1").fetchone()
    conn.close()
    assert "아직 시작 전" in c.get(f"/g/1?k={g['token']}").get_data(as_text=True)
    clock.set(2026, 12, 7, 10, 30, 0)
    assert "아직 시작 전" not in c.get(f"/g/1?k={g['token']}").get_data(as_text=True)
    clock.set(2026, 12, 10, 16, 30, 0)
    assert "이벤트가 종료되었어요" in c.get(f"/g/1?k={g['token']}").get_data(as_text=True)


def test_day_counter_uses_dates_only(tmp_path):
    app, clock = build(tmp_path, "2026-12-07 10:30", "2026-12-10 16:30", now=(2026, 12, 7, 10, 30, 0))
    c = app.test_client()
    assert "진행 1일차 / 4일" in c.get("/").get_data(as_text=True)
    clock.set(2026, 12, 10, 16, 29, 59)  # 시각과 무관하게 날짜로만 4일차
    assert "진행 4일차 / 4일" in c.get("/").get_data(as_text=True)
    clock.set(2026, 12, 7, 10, 29, 59)  # 시작 전에는 일차 없음
    home = c.get("/").get_data(as_text=True)
    assert "일차" not in home and "D-DAY" in home
    clock.set(2026, 12, 10, 16, 30, 0)
    assert ">종료</p>" in c.get("/").get_data(as_text=True)


def test_period_text_shows_times(tmp_path):
    app, _ = build(tmp_path, "2026-12-07 10:30", "2026-12-10 16:30")
    assert "12월 7일(월) 10:30 ~ 12월 10일(목) 16:30" in app.test_client().get("/").get_data(as_text=True)


@pytest.mark.parametrize("start,end", [
    ("내일 오후 3시", "2026-12-10 16:30"),
    ("2026-12-07 10:30", ""),
    ("2026-13-45", "2026-12-10"),
    ("2026-12-10 16:30", "2026-12-07 10:30"),  # 종료가 시작보다 앞섬
])
def test_invalid_falls_back_to_defaults(tmp_path, start, end):
    s, e, problem = parse_event_window(start, end)
    assert problem
    assert (s.isoformat(), e.isoformat()) == ("2026-12-07T10:30:00+09:00", "2026-12-10T16:30:00+09:00")
    app, _ = build(tmp_path, start, end)  # 앱이 죽지 않고 기본 기간으로 뜬다
    assert app.config["EVENT_START_DT"] == s and app.config["EVENT_END_DT"] == e


def test_valid_has_no_problem():
    assert parse_event_window("2026-12-07", "2026-12-10")[2] is None


def test_screen_text_follows_settings(tmp_path):
    """화면 문구에 날짜·요일·일수가 박혀 있지 않고 설정값에서 계산되는지 (기본 기간과 전혀 다른 값으로 확인)."""
    app, clock = build(tmp_path, "2027-03-02 09:00", "2027-03-06 18:30", now=(2027, 3, 3, 12, 0, 0))
    c = app.test_client()
    home = c.get("/").get_data(as_text=True)
    assert "3월 2일(화) 09:00 ~ 3월 6일(토) 18:30" in home
    assert "진행 2일차 / 5일" in home
    assert "12월" not in home and "10:30" not in home and "16:30" not in home
    clock.set(2027, 3, 1, 12, 0, 0)
    c.get("/")  # 시작 전
    register(c)
    import db as dbm
    conn = dbm.connect(app.config["DB_PATH"])
    tok = conn.execute("SELECT token FROM gifts WHERE id=1").fetchone()["token"]
    conn.close()
    before = c.get(f"/g/1?k={tok}").get_data(as_text=True)
    assert "2027년 03월 02일(화) 09:00" in before and "12월" not in before
