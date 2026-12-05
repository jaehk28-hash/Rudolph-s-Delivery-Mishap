import itertools
import json
import os
import re
from datetime import datetime, timedelta

from config import KST

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUZZLES = {p["id"]: p for p in json.load(open(os.path.join(ROOT, "puzzle_data", "puzzles.json"), encoding="utf-8"))}


class Clock:
    def __init__(self, dt):
        self.dt = dt

    def __call__(self):
        return self.dt

    def set(self, y, m, d, hh=12, mm=0, ss=0):
        self.dt = datetime(y, m, d, hh, mm, ss, tzinfo=KST)

    def advance(self, **kw):
        self.dt = self.dt + timedelta(**kw)


def puzzle_for(n):
    return PUZZLES[(n - 1) % 8 + 1]


def csrf(client):
    html = client.get("/login").get_data(as_text=True)
    return re.search(r'name="csrf-token" content="([^"]+)"', html).group(1)


def post(client, url, data=None, json_body=None, token=True, **kw):
    t = csrf(client) if token else None
    if json_body is not None:
        headers = {"X-CSRF-Token": t} if t else {}
        return client.post(url, json=json_body, headers=headers, **kw)
    data = dict(data or {})
    if t:
        data["csrf_token"] = t
    return client.post(url, data=data, **kw)


_mail_seq = itertools.count(1)


def request_code(client, email, nxt=""):
    return post(client, "/signup/email", {"email": email, "next": nxt})


def last_code(app):
    return re.search(r"\b\d{6}\b", app.outbox[-1][2]).group(0)


def verify(client, email=None, nxt=""):
    email = email or f"student{next(_mail_seq)}@khu.ac.kr"
    request_code(client, email, nxt)
    r = post(client, "/signup/email/code", {"code": last_code(client.application), "next": nxt})
    assert r.status_code == 303, r.get_data(as_text=True)
    return r


def register(client, nick="tester", sid="2020100001", name="홍길동", pw="secret1", nxt="", email=None,
             phone="01012345678", **extra):
    verify(client, email)
    return post(client, "/signup", {
        "nickname": nick, "real_name": name, "student_id": sid, "password": pw, "consent": "on", "next": nxt,
        "phone": phone, **extra,
    })


def login(client, nick, pw="secret1"):
    return post(client, "/login", {"nickname": nick, "password": pw})


def correct_payload(n):
    p = puzzle_for(n)
    return {"answers": p["answer"]} if p["type"] == "multi" else {"answer": p["answer"][0]}


def solve(client, n, k, payload=None):
    return post(client, f"/g/{n}/solve?k={k}", json_body=payload if payload is not None else correct_payload(n))


def claim(client, n, k):
    return post(client, f"/g/{n}/claim?k={k}")


def solve_and_claim(client, n, k):
    r = solve(client, n, k)
    assert r.get_json()["ok"], r.get_json()
    return claim(client, n, k)
