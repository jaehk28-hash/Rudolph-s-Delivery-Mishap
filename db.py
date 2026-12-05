"""SQLite(WAL) 접근. 요청마다 연결을 열고, 쓰기 트랜잭션은 BEGIN IMMEDIATE 로 직렬화한다."""
import os
import secrets
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nickname TEXT NOT NULL,
    nickname_lower TEXT NOT NULL UNIQUE,
    real_name TEXT NOT NULL DEFAULT '',
    student_id TEXT UNIQUE,
    email TEXT,
    pw_hash TEXT NOT NULL,
    created_ms INTEGER NOT NULL,
    pc_voucher INTEGER NOT NULL DEFAULT 0,
    phone TEXT NOT NULL DEFAULT '',
    double_major INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS email_codes (
    email TEXT PRIMARY KEY,
    code_hash TEXT NOT NULL,
    sent_ms INTEGER NOT NULL,
    expires_ms INTEGER NOT NULL,
    tries INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS gifts (
    id INTEGER PRIMARY KEY,
    token TEXT NOT NULL,
    location TEXT NOT NULL DEFAULT '',
    last_checked_ms INTEGER
);
CREATE TABLE IF NOT EXISTS claims (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    gift_id INTEGER NOT NULL REFERENCES gifts(id),
    claimed_ms INTEGER NOT NULL,
    UNIQUE(user_id, gift_id)
);
CREATE INDEX IF NOT EXISTS idx_claims_gift ON claims(gift_id);
CREATE INDEX IF NOT EXISTS idx_claims_time ON claims(claimed_ms);
CREATE TABLE IF NOT EXISTS unlocks (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    gift_id INTEGER NOT NULL REFERENCES gifts(id),
    unlocked_ms INTEGER NOT NULL,
    PRIMARY KEY (user_id, gift_id)
);
CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    gift_id INTEGER NOT NULL REFERENCES gifts(id),
    ts INTEGER NOT NULL,
    ok INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_attempts_ug ON attempts(user_id, gift_id, id);
CREATE TABLE IF NOT EXISTS rate_events (
    key TEXT NOT NULL,
    ts INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_rate_key ON rate_events(key, ts);
"""


def connect(path):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    conn = sqlite3.connect(path, timeout=15, isolation_level=None)  # 수동 트랜잭션
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=15000")
    return conn


def extra_gifts(conn, total_gifts):
    """설정 개수보다 번호가 큰 선물: (회수 기록 없는 번호, 회수 기록 있는 번호)."""
    rows = conn.execute(
        """SELECT g.id, EXISTS(SELECT 1 FROM claims c WHERE c.gift_id = g.id) AS claimed
           FROM gifts g WHERE g.id > ? ORDER BY g.id""", (total_gifts,)).fetchall()
    return [r["id"] for r in rows if not r["claimed"]], [r["id"] for r in rows if r["claimed"]]


def delete_unclaimed_gifts(conn, ids):
    """회수 기록이 없는 선물만 삭제 (딸린 풀이 시도·unlock 포함). 삭제한 개수를 돌려준다."""
    deleted = 0
    conn.execute("BEGIN IMMEDIATE")
    try:
        for n in ids:
            if conn.execute("SELECT 1 FROM claims WHERE gift_id=?", (n,)).fetchone():
                continue  # 확인하는 사이에 회수된 선물은 남긴다
            conn.execute("DELETE FROM unlocks WHERE gift_id=?", (n,))
            conn.execute("DELETE FROM attempts WHERE gift_id=?", (n,))
            deleted += conn.execute("DELETE FROM gifts WHERE id=?", (n,)).rowcount
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return deleted


# 처음 배포 뒤에 늘어난 users 컬럼. 기존 행은 기본값(전화번호 빈 값, 복수전공 해제)으로 채워진다.
USER_COLUMNS = {
    "email": "TEXT",
    "phone": "TEXT NOT NULL DEFAULT ''",
    "double_major": "INTEGER NOT NULL DEFAULT 0",
}


def migrate(conn):
    """이미 있는 users 테이블에 빠진 컬럼만 추가한다. 재실행해도 안전하고 선물(QR) 테이블은 건드리지 않는다."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        have = {r["name"] for r in conn.execute("PRAGMA table_info(users)")}
        if have:
            for name, decl in USER_COLUMNS.items():
                if name not in have:
                    conn.execute(f"ALTER TABLE users ADD COLUMN {name} {decl}")
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise


def init_db(conn, total_gifts):
    """테이블 생성 + QR 토큰 시드. 재실행해도 기존 토큰은 유지된다."""
    conn.executescript(SCHEMA)
    migrate(conn)
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email)")
    for n in range(1, total_gifts + 1):
        conn.execute(
            "INSERT OR IGNORE INTO gifts(id, token) VALUES (?, ?)",
            (n, secrets.token_urlsafe(12)),
        )
