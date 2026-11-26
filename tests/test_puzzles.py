import json
import os

import pytest

from helpers import ROOT, PUZZLES, claim, correct_payload, post, puzzle_for, solve
from puzzles import PuzzleBook, normalize


def test_normalize():
    assert normalize(" 157,000원 ") == "157000"
    assert normalize("9명") == "9"
    assert normalize("JAVA!") == "java"


def test_default_mapping_cycles(app):
    book = app.config["PUZZLE_BOOK"]
    total = app.config["TOTAL_GIFTS"]
    assert total == len(book.items) == 8  # 선물과 퍼즐이 1:1
    assert [book.puzzle_id_for(n) for n in range(1, total + 1)] == list(range(1, 9))
    assert [book.puzzle_id_for(n) for n in (9, 16, 17)] == [1, 8, 1]  # 더 많으면 순환


def test_map_override(tmp_path, clock, client):
    from conftest import make_app
    (tmp_path / "puzzle_map.json").write_text(json.dumps({"1": 3, "2": "P5"}))
    app = make_app(tmp_path, clock)
    book = app.config["PUZZLE_BOOK"]
    assert book.puzzle_id_for(1) == 3 and book.puzzle_id_for(2) == 5 and book.puzzle_id_for(3) == 3


def test_check_unit():
    book = PuzzleBook(os.path.join(ROOT, "puzzle_data", "puzzles.json"), "nonexistent.json")
    p = book.by_id
    assert book.check(p[1], "9") and book.check(p[1], "9명") and not book.check(p[1], "10")
    assert book.check(p[2], "자바") and book.check(p[2], "Java") and not book.check(p[2], "python")
    assert book.check(p[3], "바다") and not book.check(p[3], "산") and not book.check(p[3], "없는보기")
    assert book.check(p[4], "승민") and not book.check(p[4], "찬종")
    assert book.check(p[5], ["화요일", "토요일"]) and book.check(p[5], ["토요일", "화요일"])
    assert not book.check(p[5], ["화요일"]) and not book.check(p[5], ["화요일", "토요일", "월요일"])
    assert not book.check(p[5], "화요일") and not book.check(p[5], [])
    assert book.check(p[6], "157,000원") and book.check(p[6], "157000") and not book.check(p[6], "156000")
    assert book.check(p[7], "19767") and not book.check(p[7], "19768")
    assert book.check(p[8], "찬종") and not book.check(p[8], "광호")
    assert not book.check(p[1], None) and not book.check(p[1], "")


def test_solve_endpoint_each_puzzle(user, tokens):
    # QR 1~8 은 퍼즐 1~8. 정답 제출 -> unlock
    for n in range(1, 9):
        r = solve(user, n, tokens[n])
        assert r.status_code == 200 and r.get_json()["ok"] is True, n


def test_wrong_answer_does_not_unlock(user, tokens, app):
    r = solve(user, 1, tokens[1], {"answer": "100"})
    assert r.get_json()["ok"] is False
    assert claim(user, 1, tokens[1]).status_code == 403
    r = solve(user, 5, tokens[5], {"answers": ["화요일"]})
    assert r.get_json()["ok"] is False
    r = solve(user, 5, tokens[5], {"answers": ["화요일", "토요일", "일요일"]})
    assert r.get_json()["ok"] is False
    # 같은 QR 에서 여러 번 틀려도 정답은 응답에 없다
    for r in (solve(user, 6, tokens[6], {"answer": "1"}),):
        body = r.get_data(as_text=True)
        assert "157000" not in body and "answer" not in r.get_json()


def test_lockout_after_three_wrong(user, tokens, clock):
    k = tokens[1]
    bad = {"answer": "0"}
    for i in range(2):
        d = solve(user, 1, k, bad).get_json()
        assert d["ok"] is False and not d["locked"]
    d = solve(user, 1, k, bad).get_json()
    assert d["ok"] is False and d["locked"] and d["retry_after"] == 60
    # 대기 중에는 정답이어도 거부
    r = solve(user, 1, k)
    assert r.status_code == 429 and r.get_json()["locked"]
    clock.advance(seconds=30)
    r = solve(user, 1, k)
    assert r.status_code == 429 and r.get_json()["retry_after"] == 30
    clock.advance(seconds=31)
    # 대기 후 재시도 가능. 오답 4,5번째는 잠기지 않고, 6번째에서 다시 60초 (반복 적용)
    assert solve(user, 1, k, bad).get_json()["locked"] is False
    assert solve(user, 1, k, bad).get_json()["locked"] is False
    d = solve(user, 1, k, bad).get_json()
    assert d["locked"] and d["retry_after"] == 60
    clock.advance(seconds=61)
    assert solve(user, 1, k).get_json()["ok"] is True


def test_lockout_is_per_gift(user, tokens):
    for _ in range(3):
        solve(user, 1, tokens[1], {"answer": "0"})
    assert solve(user, 2, tokens[2]).get_json()["ok"] is True  # 다른 QR 은 영향 없음


def test_answers_not_exposed_anywhere(user, tokens, app):
    texts = {}
    for n in range(1, 9):
        texts[n] = user.get(f"/g/{n}?k={tokens[n]}").get_data(as_text=True)
    secrets_ = ["157000", "19767", "java", "자바", "157,000"]
    for n, html in texts.items():
        for s in secrets_:
            assert s not in html.lower(), (n, s)
        for marker in ("data-answer", "correct", "accept", "puzzles.json"):
            assert marker not in html, (n, marker)
    # 정적 파일/JSON 어디에도 없음
    static_root = app.static_folder
    for dirpath, _d, files in os.walk(static_root):
        for f in files:
            if f.lower().endswith((".png", ".jpg", ".webp", ".woff", ".woff2", ".ttf")):
                continue
            body = open(os.path.join(dirpath, f), encoding="utf-8", errors="ignore").read().lower()
            for s in ("157000", "19767", "puzzles.json"):
                assert s not in body, (f, s)
    for path in ("/static/../puzzle_data/puzzles.json", "/static/puzzles.json", "/puzzle_data/puzzles.json",
                 "/static/..%2fpuzzle_data%2fpuzzles.json", "/puzzles.json", "/puzzles.py", "/app.py"):
        assert user.get(path).status_code == 404, path
    # 메인/순위/보따리 페이지에도 없음
    for path in ("/", "/leaderboard", "/bundle"):
        body = user.get(path).get_data(as_text=True).lower()
        assert "157000" not in body and "19767" not in body
    # solve 응답(JSON)에도 없음
    r = solve(user, 7, tokens[7], {"answer": "11111"})
    assert "19767" not in r.get_data(as_text=True)
