import pytest

import db as dbm
from app import create_app
from config import KST
from helpers import Clock, register
from datetime import datetime


def make_app(tmp_path, clock, **extra):
    conf = {
        "DB_PATH": str(tmp_path / "test.db"),
        "PUZZLE_MAP_PATH": str(tmp_path / "puzzle_map.json"),
        "SECRET_KEY": "test-secret",
        "NOW_FN": clock,
        "HASH_METHOD": "pbkdf2:sha256:1",
        "ADMIN_PASSWORD": "adminpw",
        "RATE_LIMITS": {"signup": (1000, 600), "login": (1000, 600), "admin": (1000, 600), "solve": (1000, 600),
                        "mail_ip": (1000, 600), "mail_addr": (1000, 3600),
                        "leaderboard": (1000, 60)},
    }
    outbox = []
    conf["MAIL_SEND"] = lambda to, subject, body: outbox.append((to, subject, body))
    conf.update(extra)
    app = create_app(conf)
    app.outbox = outbox
    conn = dbm.connect(app.config["DB_PATH"])
    dbm.init_db(conn, app.config["TOTAL_GIFTS"])
    conn.close()
    return app


@pytest.fixture
def clock():
    return Clock(datetime(2026, 12, 1, 12, 0, 0, tzinfo=KST))


@pytest.fixture
def app(tmp_path, clock):
    return make_app(tmp_path, clock)


@pytest.fixture
def tokens(app):
    conn = dbm.connect(app.config["DB_PATH"])
    t = {r["id"]: r["token"] for r in conn.execute("SELECT id, token FROM gifts")}
    conn.close()
    return t


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def user(client):
    """가입 + 로그인된 클라이언트."""
    r = register(client)
    assert r.status_code == 302
    return client


@pytest.fixture
def make_user(app):
    counter = {"i": 0}

    def _make(nick=None):
        counter["i"] += 1
        c = app.test_client()
        i = counter["i"]
        r = register(c, nick or f"user{i}", f"20201{i:05d}", f"이름{i}")
        assert r.status_code == 302
        return c
    return _make


def count_claims(app, nick=None):
    conn = dbm.connect(app.config["DB_PATH"])
    if nick:
        n = conn.execute("SELECT COUNT(*) FROM claims c JOIN users u ON u.id=c.user_id WHERE u.nickname=?", (nick,)).fetchone()[0]
    else:
        n = conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0]
    conn.close()
    return n
