"""퍼즐 로딩/검증. 정답은 이 모듈(서버) 밖으로 나가지 않는다.

- puzzle_data/puzzles.json : 퍼즐 정의 (코드 수정 없이 항목 추가 가능)
- data/puzzle_map.json     : (선택) QR 번호 -> 퍼즐 번호 덮어쓰기. 예) {"7": 3, "8": "P5"}
  없으면 기본 규칙 n -> P[(n-1) % 개수 + 1] (퍼즐 id 순서대로 순환)
"""
import json
import os
import re

_STRIP = re.compile(r"[\s,，!！]+|원|명")


def normalize(s):
    """공백·쉼표·'원'·'명'·느낌표 제거 + 소문자화."""
    return _STRIP.sub("", str(s)).lower()


class PuzzleBook:
    def __init__(self, puzzle_path, map_path):
        self.puzzle_path = puzzle_path
        self.map_path = map_path
        with open(puzzle_path, encoding="utf-8") as f:
            items = json.load(f)
        self.items = sorted(items, key=lambda p: p["id"])
        self.by_id = {p["id"]: p for p in self.items}
        self._map = {}
        self._map_mtime = None

    def _load_map(self):
        try:
            mtime = os.path.getmtime(self.map_path)
        except OSError:
            self._map, self._map_mtime = {}, None
            return
        if mtime == self._map_mtime:
            return
        try:
            with open(self.map_path, encoding="utf-8") as f:
                raw = json.load(f)
        except (OSError, ValueError):
            raw = {}
        m = {}
        for k, v in raw.items():
            try:
                pid = int(str(v).lstrip("Pp"))
                if pid in self.by_id:
                    m[int(k)] = pid
            except ValueError:
                continue
        self._map, self._map_mtime = m, mtime

    def puzzle_id_for(self, gift_no):
        self._load_map()
        if gift_no in self._map:
            return self._map[gift_no]
        ids = [p["id"] for p in self.items]
        return ids[(gift_no - 1) % len(ids)]

    def for_gift(self, gift_no):
        return self.by_id[self.puzzle_id_for(gift_no)]

    @staticmethod
    def public(p):
        """클라이언트에 내려도 되는 필드만."""
        out = {"id": p["id"], "level": p["level"], "type": p["type"], "question": p["question"]}
        if "choices" in p:
            out["choices"] = list(p["choices"])
        if "table" in p:
            out["table"] = list(p["table"])
        return out

    @staticmethod
    def check(p, submitted):
        """submitted: 문자열(text/choice) 또는 문자열 리스트(multi)."""
        accepted = {normalize(a) for a in p["answer"]}
        if p["type"] == "multi":
            if not isinstance(submitted, (list, tuple)):
                return False
            valid = {normalize(c) for c in p["choices"]}
            got = {normalize(x) for x in submitted if isinstance(x, str)}
            return bool(got) and got <= valid and got == accepted
        if not isinstance(submitted, str):
            return False
        got = normalize(submitted)
        if not got:
            return False
        if p["type"] == "choice":
            valid = {normalize(c) for c in p["choices"]}
            if got not in valid:
                return False
        return got in accepted
