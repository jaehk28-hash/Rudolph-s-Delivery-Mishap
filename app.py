"""루돌프의 배송 사고 — 종강 선물 회수 작전 (Flask)."""
import csv
import hashlib
import hmac
import io
import json
import math
import os
import re
import secrets
import time
from datetime import datetime, timedelta
from urllib.parse import quote
from zoneinfo import ZoneInfo

import click
from flask import (Blueprint, Flask, Response, abort, current_app, g, jsonify, redirect,
                   render_template, request, session, url_for)
from markupsafe import Markup, escape
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash

import art as art_mod
import db as dbm
import mailer
import marquee
import scenery
import texts
from config import KST, default_config, parse_event_window
from puzzles import PuzzleBook

bp = Blueprint("main", __name__)

NICK_RE = re.compile(r"^[가-힣A-Za-z0-9_-]{2,12}$")
SID_RE = re.compile(r"^\d{8,10}$")
NEXT_RE = re.compile(r"^/g/\d{1,3}\?k=[A-Za-z0-9_-]{1,64}$")
# "+" 별칭은 한 사람이 여러 계정을 만들 수 있어 허용하지 않는다
EMAIL_RE = re.compile(r"^[a-z0-9._-]{1,64}@khu\.ac\.kr$")
CODE_RE = re.compile(r"^[0-9]{6}$")
PHONE_RE = re.compile(r"010[0-9]{7,8}")
WEEKDAYS = "월화수목금토일"
HOME_TOP_N = 3  # 메인 화면 순위 미리보기 인원
SEOUL = ZoneInfo("Asia/Seoul")


# ------------------------------------------------------------------ 기본 헬퍼
def cfg(key):
    return current_app.config[key]


def now():
    return cfg("NOW_FN")()


def to_ms(dt):
    return int(dt.timestamp() * 1000)


def now_ms():
    return to_ms(now())


def get_db():
    if "db" not in g:
        g.db = dbm.connect(cfg("DB_PATH"))
    return g.db


def event_state(dt=None):
    dt = dt or now()
    if dt < cfg("EVENT_START_DT"):
        return "before"
    if dt >= cfg("EVENT_END_DT"):
        return "after"
    return "during"


def fmt_date(dt):
    return f"{dt.year}년 {dt.month}월 {dt.day}일({WEEKDAYS[dt.weekday()]})"


def fmt_day_time(dt):
    return f"{dt.month:02d}월 {dt.day:02d}일({WEEKDAYS[dt.weekday()]}) {dt:%H:%M}"


def fmt_short(dt):
    return f"{dt.month}월 {dt.day}일({WEEKDAYS[dt.weekday()]}) {dt:%H:%M}"


def fmt_when(dt):
    return f"{dt.year}년 {fmt_day_time(dt)}"


def fmt_period(start, end):
    """end 는 배타적 상한. 자정이면(날짜만 설정) 전날 23:59 까지로 표시한다."""
    if (end.hour, end.minute, end.second) == (0, 0, 0):
        end -= timedelta(minutes=1)
    return f"{fmt_short(start)} ~ {fmt_short(end)}"


# ------------------------------------------------------------------ 전화번호 (로그에 남기지 않는다)
def normalize_phone(raw):
    """하이픈·공백을 정리해 숫자만 돌려준다. 010 휴대전화 형식이 아니면 None."""
    digits = re.sub(r"[\s-]", "", raw or "")
    return digits if PHONE_RE.fullmatch(digits) else None


def format_phone(p):
    return f"{p[:3]}-{p[3:-4]}-{p[-4:]}" if p else ""


def mask_phone(p):
    return f"{p[:3]}-****-{p[-4:]}" if p else ""


def needs_phone(user):
    """전화번호 도입 전에 가입한 사용자. 행사가 끝나면 더 받지 않는다."""
    return bool(user) and not user["phone"] and event_state() != "after"


def day_bounds_ms(dt):
    start = dt.astimezone(KST).replace(hour=0, minute=0, second=0, microsecond=0)
    return to_ms(start), to_ms(start + timedelta(days=1))


def current_user():
    if "_user" in g:
        return g._user
    user = None
    uid = session.get("uid")
    if uid:
        user = get_db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if user is None:
            session.pop("uid", None)
    g._user = user
    return user


def client_ip():
    return request.remote_addr or "?"


def safe_equal(a, b):
    return hmac.compare_digest(str(a).encode("utf-8"), str(b).encode("utf-8"))


def csrf_token():
    tok = session.get("csrf")
    if not tok:
        tok = secrets.token_urlsafe(24)
        session["csrf"] = tok
    return tok


def rate_ok(name, ident):
    """윈도우 내 시도 횟수를 제한한다. 허용되면 이벤트를 기록하고 True."""
    limit, window = cfg("RATE_LIMITS")[name]
    key = f"{name}:{ident}"
    t = now_ms()
    db = get_db()
    db.execute("DELETE FROM rate_events WHERE key=? AND ts<?", (key, t - window * 1000))
    n = db.execute("SELECT COUNT(*) FROM rate_events WHERE key=?", (key,)).fetchone()[0]
    if n >= limit:
        return False
    db.execute("INSERT INTO rate_events(key, ts) VALUES (?, ?)", (key, t))
    return True


def safe_next(value):
    return value if value and NEXT_RE.match(value) else None


# ------------------------------------------------------------------ 도메인 로직
def count_total(db, uid):
    return db.execute("SELECT COUNT(*) FROM claims WHERE user_id=? AND gift_id<=?",
                      (uid, cfg("TOTAL_GIFTS"))).fetchone()[0]


def reached_label(ms, cnt):
    """순위 동점 처리에 쓰는 마지막 회수 시각을 한국 시간으로 표시."""
    word = "완료" if cnt >= cfg("TOTAL_GIFTS") else "달성"
    return f"{word} {datetime.fromtimestamp(ms / 1000, SEOUL):%m/%d %H:%M:%S}"


def ranking(db, include_zero=False):
    """회수 개수가 많은 순, 같으면 그 개수에 먼저 도달한 순(마지막 회수 시각 → claims.id).
    1개 이상 회수해야 순위가 생긴다. 쿼리 한 번으로 계산하며 캐시하지 않는다."""
    join = "LEFT JOIN" if include_zero else "JOIN"
    rows = db.execute(
        f"""SELECT u.id, u.nickname, u.real_name, u.student_id, u.email, u.pc_voucher, u.phone, u.double_major,
                   COUNT(c.id) AS cnt, MAX(c.claimed_ms) AS last_ms, MAX(c.id) AS last_id
            FROM users u {join} claims c ON c.user_id = u.id AND c.gift_id <= ?
            GROUP BY u.id
            ORDER BY cnt DESC, last_ms ASC, last_id ASC, u.id ASC""",
        (cfg("TOTAL_GIFTS"),),
    ).fetchall()
    prizes = cfg("PRIZES")
    out = []
    for i, r in enumerate(rows, 1):
        d = dict(r)
        d["rank"] = i if d["cnt"] else None  # 0개인 사람은 항상 뒤에 정렬된다
        d["time"] = reached_label(d["last_ms"], d["cnt"]) if d["cnt"] else ""
        d["prize"] = prizes[i - 1] if d["cnt"] and i <= len(prizes) else 0
        out.append(d)
    return out


def gift_state(db, user, n):
    es = event_state()
    if es != "during":
        return es
    uid = user["id"]
    if db.execute("SELECT 1 FROM claims WHERE user_id=? AND gift_id=?", (uid, n)).fetchone():
        return "already"
    if cfg("EXCLUSIVE_CLAIM") and db.execute("SELECT 1 FROM claims WHERE gift_id=?", (n,)).fetchone():
        return "late"
    return "open"


def unlock_valid(db, uid, n):
    row = db.execute("SELECT unlocked_ms FROM unlocks WHERE user_id=? AND gift_id=?", (uid, n)).fetchone()
    return bool(row) and now_ms() - row["unlocked_ms"] <= cfg("UNLOCK_VALID_SEC") * 1000


def lock_wait(db, uid, n):
    """오답 누적이 3의 배수면 마지막 오답 후 60초간 대기. 남은 초(없으면 0)."""
    row = db.execute(
        """SELECT COUNT(*) AS c, MAX(ts) AS last FROM attempts
           WHERE user_id=? AND gift_id=? AND ok=0
             AND id > COALESCE((SELECT MAX(id) FROM attempts WHERE user_id=? AND gift_id=? AND ok=1), 0)""",
        (uid, n, uid, n),
    ).fetchone()
    if row["c"] and row["c"] % cfg("LOCK_AFTER_WRONG") == 0:
        until = row["last"] + cfg("LOCK_SECONDS") * 1000
        remain = until - now_ms()
        if remain > 0:
            return math.ceil(remain / 1000)
    return 0


# ------------------------------------------------------------------ 객관식 오답 제한
# 별도 카운터 없이 attempts 의 오답을 '퀴즈의 하루' 범위로 센다. 날짜가 바뀌면 자연히 0 이 된다.
def is_limited(puzzle):
    return puzzle["type"] in ("choice", "multi")


def quiz_day():
    """지금이 속한 '퀴즈의 하루' [시작, 다음 초기화). 서버 시각, KST."""
    shift = timedelta(hours=cfg("QUIZ_RULE")["reset_hour"])
    start = (now().astimezone(KST) - shift).replace(hour=0, minute=0, second=0, microsecond=0) + shift
    return start, start + timedelta(days=1)


def wrong_today(db, uid, n):
    start, end = quiz_day()
    return db.execute("SELECT COUNT(*) FROM attempts WHERE user_id=? AND gift_id=? AND ok=0 AND ts>=? AND ts<?",
                      (uid, n, to_ms(start), to_ms(end))).fetchone()[0]


def day_locked(db, uid, n):
    return wrong_today(db, uid, n) >= cfg("QUIZ_RULE")["max_wrong"]


def until_reset():
    """다음 초기화까지 남은 시간. 예) '7시간 12분' (분 단위 올림)."""
    hours, minutes = divmod(math.ceil((quiz_day()[1] - now()).total_seconds() / 60), 60)
    return " ".join(p for p in (f"{hours}시간" if hours else "", f"{minutes}분" if minutes else "") if p)


def quiz_text(template, **kw):
    rule = cfg("QUIZ_RULE")
    return template.format(max=rule["max_wrong"], hour=rule["reset_hour"], **kw)


def load_gift(n):
    """번호 + 토큰(k)이 맞는 선물만 반환, 아니면 404."""
    if not 1 <= n <= cfg("TOTAL_GIFTS"):
        abort(404)
    row = get_db().execute("SELECT * FROM gifts WHERE id=?", (n,)).fetchone()
    k = request.args.get("k", "")
    if row is None or not k or not safe_equal(k, row["token"]):
        abort(404)
    return row


def gift_next_url(n, token):
    return f"/g/{n}?k={token}"


def gift_qr(base_url, n, token):
    """선물 QR (오류정정 Q). SVG 는 viewBox 를 써야(omitsize) CSS 로 줄여도 잘리지 않는다."""
    import segno
    return segno.make(f"{base_url.rstrip('/')}{gift_next_url(n, token)}", error="q", boost_error=False)


def claim_tx(db, user, n):
    """회수 등록. 호출 전 BEGIN IMMEDIATE 로 직렬화되어 있어야 한다."""
    es = event_state()
    if es != "during":
        return es
    uid = user["id"]
    if db.execute("SELECT 1 FROM claims WHERE user_id=? AND gift_id=?", (uid, n)).fetchone():
        return "already"
    if cfg("EXCLUSIVE_CLAIM") and db.execute("SELECT 1 FROM claims WHERE gift_id=?", (n,)).fetchone():
        return "late"
    if not unlock_valid(db, uid, n):
        return "nounlock"
    db.execute("INSERT INTO claims(user_id, gift_id, claimed_ms) VALUES (?, ?, ?)", (uid, n, now_ms()))
    db.execute("DELETE FROM unlocks WHERE user_id=? AND gift_id=?", (uid, n))
    return "ok"


# ------------------------------------------------------------------ 요청 훅
@bp.before_app_request
def _csrf_guard():
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        sent = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
        good = session.get("csrf", "")
        if not good or not sent or not safe_equal(sent, good):
            abort(400, description="csrf")


@bp.after_app_request
def _headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    resp.headers.setdefault("X-Robots-Tag", "noindex")
    resp.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'",
    )
    if request.endpoint != "static":
        resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.app_context_processor
def _ctx():
    return {
        "me": current_user(),
        "texts": texts,
        "village": scenery.village(),
        "csrf_token": csrf_token,
        "total_gifts": cfg("TOTAL_GIFTS"),
        "ev_state": event_state(),
        "ev_period": fmt_period(cfg("EVENT_START_DT"), cfg("EVENT_END_DT")),
        "quiz_rule_summary": quiz_text(texts.QUIZ_RULE_SUMMARY),
        "needs_phone": needs_phone(current_user()),
        "phone_next": safe_next(request.full_path),
        "prizes": cfg("PRIZES"),
    }


# ------------------------------------------------------------------ 에러
def _err(code, title, lines, art_name="santa_crash"):
    if request.path.endswith("/solve") or request.is_json:
        return jsonify(ok=False, message=" ".join(lines)), code
    return render_template("status.html", variant="error", title=title, lines=lines, art_name=art_name), code


@bp.app_errorhandler(404)
def _404(e):
    return _err(404, texts.NOT_FOUND_TITLE, texts.NOT_FOUND_LINES)


@bp.app_errorhandler(400)
def _400(e):
    return _err(400, "요청이 만료되었어요", ["페이지를 새로고침한 뒤 다시 시도해 주세요."], "rudolph_panic")


@bp.app_errorhandler(405)
def _405(e):
    return _err(405, "허용되지 않는 요청이에요", ["처음 화면으로 돌아가 주세요."])


@bp.app_errorhandler(500)
def _500(e):
    return _err(500, "루돌프가 넘어졌어요", ["잠시 뒤 다시 시도해 주세요."], "rudolph_panic")


# ------------------------------------------------------------------ 메인/공통
@bp.get("/healthz")
def healthz():
    get_db().execute("SELECT 1")
    return "ok"


@bp.get("/")
def index():
    db = get_db()
    start, last = cfg("EVENT_START_DT"), cfg("EVENT_END_DT") - timedelta(seconds=1)
    today = now().date()
    total_days = (last.date() - start.date()).days + 1
    es = event_state()
    if es == "before":
        days = (start.date() - today).days
        status = f"D-{days}" if days > 0 else f"D-DAY · {start:%H:%M} 시작"
    elif es == "during":
        status = f"진행 {(today - start.date()).days + 1}일차 / {total_days}일"
    else:
        status = "종료"
    top_rows = ranking(db)[:HOME_TOP_N]
    return render_template("index.html", status=status, top_rows=top_rows, top_n=HOME_TOP_N)


@bp.get("/leaderboard")
def leaderboard():
    return render_template("leaderboard.html", rows=ranking(get_db())[:100])


@bp.get("/api/leaderboard")
def api_leaderboard():
    if not rate_ok("leaderboard", client_ip()):
        return jsonify(ok=False), 429
    # 공개해도 되는 항목만 골라 담는다
    return jsonify(rows=[{"rank": r["rank"], "nickname": r["nickname"], "count": r["cnt"], "time": r["time"]}
                         for r in ranking(get_db())[:100]])


@bp.get("/bundle")
def bundle():
    me = current_user()
    if not me:
        return redirect(url_for("main.login"))
    db = get_db()
    claimed = {r["gift_id"] for r in db.execute("SELECT gift_id FROM claims WHERE user_id=?", (me["id"],))}
    mine, total = count_total(db, me["id"]), cfg("TOTAL_GIFTS")
    return render_template(
        "bundle.html", slots=current_app.config["TREE_SLOTS"], claimed=claimed, mine=mine,
        marquee=marquee, lit=marquee.lit_count(mine, total), recent_from=marquee.lit_count(mine - 1, total),
    )


# ------------------------------------------------------------------ 메일 인증
def code_hash(email, code):
    return hmac.new(cfg("SECRET_KEY").encode(), f"{email}:{code}".encode(), hashlib.sha256).hexdigest()


def verified_email():
    """이 브라우저에서 인증을 마친 메일. 유효 시간이 지났으면 None."""
    v = session.get("verified")
    if v and now_ms() - v[1] <= cfg("VERIFIED_VALID_SEC") * 1000:
        return v[0]
    return None


def email_taken(db, email):
    return db.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone() is not None


def send_code(db, email):
    """새 코드를 저장하고 발송한다. 실패하면 사용자에게 보여줄 문구, 성공하면 None."""
    t = now_ms()
    row = db.execute("SELECT sent_ms FROM email_codes WHERE email=?", (email,)).fetchone()
    if row and t - row["sent_ms"] < cfg("CODE_RESEND_SEC") * 1000:
        return f"코드를 방금 보냈어요. {cfg('CODE_RESEND_SEC')}초 뒤에 다시 받을 수 있어요."
    if not (rate_ok("mail_ip", client_ip()) and rate_ok("mail_addr", email)):
        return "시도 횟수가 너무 많아요. 잠시 후 다시 해 주세요."
    code = f"{secrets.randbelow(10 ** 6):06d}"
    db.execute(
        "INSERT OR REPLACE INTO email_codes(email, code_hash, sent_ms, expires_ms, tries) VALUES (?,?,?,?,0)",
        (email, code_hash(email, code), t, t + cfg("CODE_VALID_SEC") * 1000),
    )
    subject = f"[{texts.EVENT_TITLE}] 인증 코드 {code}"
    body = texts.MAIL_BODY.format(code=code, minutes=cfg("CODE_VALID_SEC") // 60)
    try:
        if cfg("MAIL_SEND"):
            cfg("MAIL_SEND")(email, subject, body)
        elif cfg("SMTP_HOST"):
            mailer.send_mail(current_app.config, email, subject, body)
        elif current_app.debug:  # 개발 모드 + SMTP 미설정: 터미널에 출력
            current_app.logger.warning("[개발용] %s 인증 코드: %s", email, code)
        else:
            raise RuntimeError("SMTP_HOST 가 설정되지 않았습니다")
    except Exception:
        current_app.logger.exception("인증 메일 발송 실패")
        db.execute("DELETE FROM email_codes WHERE email=?", (email,))
        return "메일을 보내지 못했어요. 잠시 후 다시 시도해 주세요."
    return None


def verify_page(nxt, error=None, email=""):
    return render_template("verify_email.html", nxt=nxt, error=error, email=email,
                           pending=session.get("pending_email"), code_minutes=cfg("CODE_VALID_SEC") // 60)


@bp.route("/signup/email", methods=["GET", "POST"])
def verify_email():
    nxt = safe_next(request.values.get("next"))
    if request.method == "GET":
        if request.args.get("change"):
            session.pop("pending_email", None)
            session.pop("verified", None)
        elif verified_email():
            return redirect(url_for("main.signup", next=nxt))
        return verify_page(nxt)
    email = request.form.get("email", "").strip().lower()
    if not EMAIL_RE.match(email):
        session.pop("pending_email", None)
        return verify_page(nxt, "@khu.ac.kr 메일 주소를 정확히 입력해 주세요.", email)
    db = get_db()
    if email_taken(db, email):
        session.pop("pending_email", None)
        return verify_page(nxt, "이미 가입된 메일이에요. 로그인해 주세요.", email)
    error = send_code(db, email)
    # 이미 받은 코드가 살아 있으면 (재전송 대기 중이어도) 입력 화면을 보여준다
    if db.execute("SELECT 1 FROM email_codes WHERE email=?", (email,)).fetchone():
        session["pending_email"] = email
    else:
        session.pop("pending_email", None)
    if error:
        return verify_page(nxt, error, email)
    return redirect(url_for("main.verify_email", next=nxt), code=303)


@bp.post("/signup/email/code")
def verify_code():
    nxt = safe_next(request.form.get("next"))
    email = session.get("pending_email")
    if not email:
        return redirect(url_for("main.verify_email", next=nxt))
    code = request.form.get("code", "").strip()
    db = get_db()
    # 시도 횟수를 먼저 차감해 동시 요청으로 한도를 넘지 못하게 한다
    cur = db.execute("UPDATE email_codes SET tries=tries+1 WHERE email=? AND tries<? AND expires_ms>=?",
                     (email, cfg("CODE_MAX_TRIES"), now_ms()))
    if cur.rowcount != 1:
        return verify_page(nxt, "코드가 만료됐거나 너무 많이 틀렸어요. 코드를 다시 받아 주세요.")
    row = db.execute("SELECT code_hash FROM email_codes WHERE email=?", (email,)).fetchone()
    if not (row and CODE_RE.match(code) and safe_equal(code_hash(email, code), row["code_hash"])):
        return verify_page(nxt, "인증 코드가 맞지 않아요.")
    db.execute("DELETE FROM email_codes WHERE email=?", (email,))
    session.pop("pending_email", None)
    session["verified"] = [email, now_ms()]
    return redirect(url_for("main.signup", next=nxt), code=303)


# ------------------------------------------------------------------ 가입/로그인
def _login(user):
    session.clear()
    session.permanent = True
    session["uid"] = user["id"]
    csrf_token()


@bp.route("/signup", methods=["GET", "POST"])
def signup():
    nxt = safe_next(request.values.get("next"))
    form, error = {}, None
    email = verified_email()
    if not email:
        return redirect(url_for("main.verify_email", next=nxt))
    if request.method == "POST":
        form = {k: request.form.get(k, "").strip() for k in ("nickname", "real_name", "student_id", "phone")}
        form["double_major"] = request.form.get("double_major") == "on"
        phone = normalize_phone(form["phone"])
        pw = request.form.get("password", "")
        consent = request.form.get("consent") == "on"
        if not rate_ok("signup", client_ip()):
            error = "시도 횟수가 너무 많아요. 잠시 후 다시 해 주세요."
        elif not NICK_RE.match(form["nickname"]):
            error = "닉네임은 2~12자의 한글/영문/숫자/_/- 만 쓸 수 있어요."
        elif not form["real_name"] or len(form["real_name"]) > 20:
            error = "이름을 입력해 주세요. (20자 이내)"
        elif not SID_RE.match(form["student_id"]):
            error = "학번은 숫자 8~10자리로 입력해 주세요."
        elif not phone:
            error = texts.PHONE_ERROR
        elif len(pw) < 6 or len(pw) > 128:
            error = "비밀번호는 6자 이상이어야 해요."
        elif not consent:
            error = "개인정보 수집·이용에 동의해 주세요."
        else:
            db = get_db()
            try:
                cur = db.execute(
                    "INSERT INTO users(nickname, nickname_lower, real_name, student_id, email, pw_hash, created_ms, "
                    "phone, double_major) VALUES (?,?,?,?,?,?,?,?,?)",
                    (form["nickname"], form["nickname"].lower(), form["real_name"], form["student_id"], email,
                     generate_password_hash(pw, method=cfg("HASH_METHOD")), now_ms(), phone, int(form["double_major"])),
                )
            except Exception as ex:  # sqlite3.IntegrityError
                msg = str(ex)
                if "nickname" in msg:
                    error = "이미 사용 중인 닉네임이에요."
                elif "student_id" in msg:
                    error = "이미 가입된 학번이에요."
                elif "users.email" in msg:
                    error = "이미 가입된 메일이에요."
                else:
                    raise
            else:
                _login({"id": cur.lastrowid})
                return redirect(nxt or url_for("main.index"))
    return render_template("signup.html", form=form, error=error, nxt=nxt, email=email)


@bp.route("/login", methods=["GET", "POST"])
def login():
    nxt = safe_next(request.values.get("next"))
    error, nick = None, ""
    if request.method == "POST":
        nick = request.form.get("nickname", "").strip()
        pw = request.form.get("password", "")
        if not rate_ok("login", client_ip()):
            error = "시도 횟수가 너무 많아요. 잠시 후 다시 해 주세요."
        else:
            user = get_db().execute("SELECT * FROM users WHERE nickname_lower=?", (nick.lower(),)).fetchone()
            ok = bool(user) and check_password_hash(user["pw_hash"], pw)
            if ok:
                _login(user)
                if needs_phone(user):
                    return redirect(url_for("main.phone", next=nxt))
                return redirect(nxt or url_for("main.index"))
            error = "닉네임 또는 비밀번호가 맞지 않아요."
    return render_template("login.html", error=error, nick=nick, nxt=nxt)


@bp.route("/phone", methods=["GET", "POST"])
def phone():
    """전화번호가 비어 있는 기존 참가자의 추가 입력."""
    nxt = safe_next(request.values.get("next"))
    user = current_user()
    if not user:
        return redirect(url_for("main.login", next=nxt))
    if not needs_phone(user):
        return redirect(nxt or url_for("main.index"))
    value, error = "", None
    if request.method == "POST":
        value = request.form.get("phone", "").strip()
        digits = normalize_phone(value)
        if not digits:
            error = texts.PHONE_ERROR
        elif request.form.get("consent") != "on":
            error = "개인정보 수집·이용에 동의해 주세요."
        else:
            get_db().execute("UPDATE users SET phone=? WHERE id=?", (digits, user["id"]))
            return redirect(nxt or url_for("main.index"), code=303)
    return render_template("phone.html", phone=value, error=error, nxt=nxt)


@bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("main.index"))


# ------------------------------------------------------------------ 선물(QR) 흐름
def status_view(variant, n, mine=None, rank=None):
    """상태/결과 화면 구성. 문구는 texts.py 에서 가져온다."""
    fmt = dict(n=f"{n:02d}", total=cfg("TOTAL_GIFTS"), mine=mine, rank=rank,
               start=fmt_when(cfg("EVENT_START_DT")))
    table = {
        "success": (texts.SUCCESS_TITLE, texts.SUCCESS_LINES, "rudolph_happy"),
        "already": (texts.ALREADY_TITLE, texts.ALREADY_LINES, "rudolph_happy"),
        "late": (texts.LATE_TITLE, texts.LATE_LINES, "rudolph_grumpy"),
        "before": (texts.BEFORE_TITLE, texts.BEFORE_LINES, "rudolph_run"),
        "after": (texts.AFTER_TITLE, texts.AFTER_LINES, "rudolph_grumpy"),
    }
    title, lines, art_name = table[variant]
    if variant == "success" and rank:
        lines = lines + texts.COMPLETE_LINES
    return render_template(
        "status.html", variant=variant, n=n, art_name=art_name,
        title=title.format(**fmt), lines=[ln.format(**fmt) for ln in lines],
    )


@bp.get("/g/<int:n>")
def gift(n):
    row = load_gift(n)
    user = current_user()
    if not user:
        return redirect(url_for("main.signup", next=gift_next_url(n, row["token"])))
    db = get_db()
    state = gift_state(db, user, n)
    if state != "open":
        return status_view(state, n)
    book = current_app.config["PUZZLE_BOOK"]
    puzzle = book.public(book.for_gift(n))
    start = cfg("EVENT_START_DT")
    unlocked, quiz = unlock_valid(db, user["id"], n), None
    if is_limited(puzzle):
        locked = not unlocked and day_locked(db, user["id"], n)
        quiz = {"warning": quiz_text(texts.QUIZ_WARNING), "locked": locked,
                "message": quiz_text(texts.QUIZ_LOCKED_AGAIN) if locked else "",
                "remain": until_reset() if locked else ""}
    return render_template(
        "gift.html", n=n, token=row["token"], puzzle=puzzle, quiz=quiz,
        unlocked=unlocked, wait=0 if quiz else lock_wait(db, user["id"], n),
        waybill=f"{start.year}-{start:%m%d}-{n:02d}", today_str=f"{now():%Y-%m-%d}",
        intro=[ln.format(n=f"{n:02d}") for ln in texts.INTRO_LINES],
    )


@bp.post("/g/<int:n>/solve")
def solve(n):
    row = load_gift(n)
    user = current_user()
    if not user:
        return jsonify(ok=False, state="login", message="로그인이 필요해요."), 401
    db = get_db()
    state = gift_state(db, user, n)
    if state != "open":
        message = texts.ENDED_MESSAGE if state == "after" else "지금은 회수할 수 없는 선물이에요."
        return jsonify(ok=False, state=state, message=message), 409
    if not rate_ok("solve", user["id"]):
        return jsonify(ok=False, locked=True, retry_after=60, message=texts.LOCKED_MESSAGE), 429
    book = current_app.config["PUZZLE_BOOK"]
    puzzle = book.for_gift(n)
    limited = is_limited(puzzle)
    if not limited:  # 주관식: 3번 틀릴 때마다 60초 대기
        wait = lock_wait(db, user["id"], n)
        if wait:
            return jsonify(ok=False, locked=True, retry_after=wait, message=texts.LOCKED_MESSAGE), 429
    data = request.get_json(silent=True) or {}
    submitted = data.get("answers") if puzzle["type"] == "multi" else data.get("answer")
    correct = book.check(puzzle, submitted)
    # 잠금 확인과 기록을 한 트랜잭션에서: 동시에 여러 번 제출해도 한도를 넘지 못한다
    db.execute("BEGIN IMMEDIATE")
    try:
        rejected = limited and day_locked(db, user["id"], n)
        if not rejected:
            t = now_ms()
            db.execute("INSERT INTO attempts(user_id, gift_id, ts, ok) VALUES (?,?,?,?)",
                       (user["id"], n, t, 1 if correct else 0))
            if correct:
                db.execute("INSERT OR REPLACE INTO unlocks(user_id, gift_id, unlocked_ms) VALUES (?,?,?)",
                           (user["id"], n, t))
        wrong = wrong_today(db, user["id"], n) if limited else 0
        db.execute("COMMIT")
    except Exception:
        db.execute("ROLLBACK")
        raise
    if rejected:  # 정답이든 오답이든 받지 않는다
        return jsonify(ok=False, day_locked=True, message=quiz_text(texts.QUIZ_LOCKED_AGAIN),
                       remain=until_reset()), 403
    if correct:
        return jsonify(ok=True, message=texts.UNLOCKED_MESSAGE)
    if limited:
        left = cfg("QUIZ_RULE")["max_wrong"] - wrong
        if left > 0:
            return jsonify(ok=False, remaining=left, message=quiz_text(texts.QUIZ_WRONG_LEFT, left=left))
        return jsonify(ok=False, day_locked=True, message=quiz_text(texts.QUIZ_LOCKED_NOW), remain=until_reset())
    wait = lock_wait(db, user["id"], n)
    return jsonify(ok=False, locked=bool(wait), retry_after=wait,
                   message=texts.LOCKED_MESSAGE if wait else texts.WRONG_MESSAGE)


@bp.post("/g/<int:n>/claim")
def claim(n):
    row = load_gift(n)
    user = current_user()
    if not user:
        return redirect(url_for("main.signup", next=gift_next_url(n, row["token"])))
    db = get_db()
    db.execute("BEGIN IMMEDIATE")
    try:
        result = claim_tx(db, user, n)
        db.execute("COMMIT")
    except Exception:
        db.execute("ROLLBACK")
        raise
    if result == "ok":
        return redirect(f"/g/{n}/done?k={row['token']}", code=303)
    if result == "nounlock":
        return render_template(
            "status.html", variant="error", n=n, art_name="rudolph_panic",
            title="자물쇠가 아직 잠겨 있어요", lines=["먼저 퍼즐을 풀어 자물쇠를 열어 주세요."],
            back=gift_next_url(n, row["token"]),
        ), 403
    return redirect(gift_next_url(n, row["token"]), code=303)


@bp.get("/g/<int:n>/done")
def done(n):
    row = load_gift(n)
    user = current_user()
    if not user:
        return redirect(url_for("main.signup", next=gift_next_url(n, row["token"])))
    db = get_db()
    if not db.execute("SELECT 1 FROM claims WHERE user_id=? AND gift_id=?", (user["id"], n)).fetchone():
        return redirect(gift_next_url(n, row["token"]))
    mine, rank = count_total(db, user["id"]), None
    if mine >= cfg("TOTAL_GIFTS"):  # 전부 모은 경우에만 완주 안내
        rank = next(r["rank"] for r in ranking(db) if r["id"] == user["id"])
    return status_view("success", n, mine=mine, rank=rank)


# ------------------------------------------------------------------ 관리자
def admin_enabled():
    return bool(cfg("ADMIN_PASSWORD"))


def require_admin():
    if not admin_enabled():
        abort(404)
    return bool(session.get("admin"))


def _csv_safe(v):
    v = "" if v is None else str(v)
    return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


@bp.get("/admin")
def admin():
    if not require_admin():
        return render_template("admin_login.html", error=None)
    db = get_db()
    book = current_app.config["PUZZLE_BOOK"]
    s, e = day_bounds_ms(now())
    totals = {
        "users": db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "claims": db.execute("SELECT COUNT(*) FROM claims").fetchone()[0],
        "today": db.execute("SELECT COUNT(*) FROM claims WHERE claimed_ms>=? AND claimed_ms<?", (s, e)).fetchone()[0],
    }
    daily = {}
    for r in db.execute("SELECT claimed_ms FROM claims"):
        d = datetime.fromtimestamp(r["claimed_ms"] / 1000, KST).strftime("%Y-%m-%d")
        daily[d] = daily.get(d, 0) + 1
    att = {r["gift_id"]: r for r in db.execute(
        "SELECT gift_id, COUNT(*) AS total, SUM(CASE WHEN ok=0 THEN 1 ELSE 0 END) AS wrong FROM attempts GROUP BY gift_id")}
    gifts, pz = [], {}
    for r in db.execute(
        """SELECT g.id, g.location, g.last_checked_ms, COUNT(c.id) AS cnt, MAX(c.claimed_ms) AS last_ms
           FROM gifts g LEFT JOIN claims c ON c.gift_id = g.id WHERE g.id <= ?
           GROUP BY g.id ORDER BY g.id""", (cfg("TOTAL_GIFTS"),)):
        pid = book.puzzle_id_for(r["id"])
        gifts.append(dict(r, puzzle=pid))
        a = att.get(r["id"])
        if a:
            p = pz.setdefault(pid, {"total": 0, "wrong": 0})
            p["total"] += a["total"]
            p["wrong"] += a["wrong"] or 0
    puzzle_stats = [{"id": p["id"], "level": p["level"], **pz.get(p["id"], {"total": 0, "wrong": 0})} for p in book.items]
    people = ranking(db, include_zero=True)
    return render_template("admin.html", totals=totals, daily=sorted(daily.items()), gifts=gifts,
                           puzzle_stats=puzzle_stats, people=people, monster=monster_targets(people),
                           monster_min=cfg("MONSTER_MIN_GIFTS"), monster_limit=cfg("MONSTER_LIMIT"))


def monster_targets(rows):
    """추가 혜택 대상. ranking() 의 회수 개수를 그대로 쓴다."""
    return [r for r in rows if r["cnt"] >= cfg("MONSTER_MIN_GIFTS")]


@bp.get("/admin/contacts")
def admin_contacts():
    """전체 전화번호를 보여주는 유일한 화면. 경품 전달 대상만 담는다."""
    if not require_admin():
        return redirect(url_for("main.admin"))
    rows = ranking(get_db())
    return render_template("admin_contacts.html", winners=[r for r in rows if r["prize"]],
                           monster=monster_targets(rows), monster_min=cfg("MONSTER_MIN_GIFTS"),
                           monster_limit=cfg("MONSTER_LIMIT"))


@bp.post("/admin/login")
def admin_login():
    if not admin_enabled():
        abort(404)
    if not rate_ok("admin", client_ip()):
        return render_template("admin_login.html", error="시도 횟수가 너무 많아요."), 429
    if safe_equal(request.form.get("password", ""), cfg("ADMIN_PASSWORD")):
        session["admin"] = True
        return redirect(url_for("main.admin"))
    return render_template("admin_login.html", error="비밀번호가 맞지 않아요."), 403


@bp.post("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for("main.index"))


@bp.post("/admin/gift/<int:n>/location")
def admin_location(n):
    if not require_admin():
        abort(403)
    get_db().execute("UPDATE gifts SET location=? WHERE id=?", (request.form.get("location", "").strip()[:200], n))
    return redirect(url_for("main.admin") + f"#gift-{n}")


@bp.post("/admin/gift/<int:n>/check")
def admin_check(n):
    if not require_admin():
        abort(403)
    get_db().execute("UPDATE gifts SET last_checked_ms=? WHERE id=?", (now_ms(), n))
    return redirect(url_for("main.admin") + f"#gift-{n}")


@bp.post("/admin/user/<int:uid>/voucher")
def admin_voucher(uid):
    if not require_admin():
        abort(403)
    get_db().execute("UPDATE users SET pc_voucher = 1 - pc_voucher WHERE id=?", (uid,))
    return redirect(url_for("main.admin") + "#people")


@bp.get("/admin/qr-sheet")
def admin_qr_sheet():
    if not require_admin():
        return redirect(url_for("main.admin"))
    base = cfg("BASE_URL").rstrip("/")
    rows = get_db().execute("SELECT id, token FROM gifts WHERE id<=? ORDER BY id", (cfg("TOTAL_GIFTS"),)).fetchall()
    cards = [{"n": r["id"], "svg": Markup(gift_qr(base, r["id"], r["token"]).svg_inline(border=2, omitsize=True))}
             for r in rows]
    pages = [cards[i:i + 6] for i in range(0, len(cards), 6)]
    return render_template("qr_sheet.html", cards=cards, pages=pages, base_url=base)


@bp.get("/admin/export.csv")
def admin_export():
    if not require_admin():
        abort(403)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["순위", "닉네임", "이름", "학번", "메일", "전화번호", "복수전공", "회수 개수", "마지막 회수 시각",
                "상품", f"{texts.VOUCHER_NAME} 지급"])
    for r in ranking(get_db(), include_zero=True):
        last = datetime.fromtimestamp(r["last_ms"] / 1000, KST).strftime("%Y-%m-%d %H:%M:%S") if r["last_ms"] else ""
        w.writerow([r["rank"] or "", _csv_safe(r["nickname"]), _csv_safe(r["real_name"]), _csv_safe(r["student_id"]),
                    _csv_safe(r["email"]), mask_phone(r["phone"]), "O" if r["double_major"] else "X", r["cnt"], last,
                    f"{texts.PRIZE_NAME} {r['prize']:,}원권" if r["prize"] else "", "O" if r["pc_voucher"] else ""])
    body = "﻿" + buf.getvalue()  # 엑셀용 BOM
    return Response(body, mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=rudolph_participants.csv"})


# ------------------------------------------------------------------ 앱 팩토리
def create_app(overrides=None):
    app = Flask(__name__)
    conf = default_config()
    conf.update(overrides or {})
    app.config.update(conf)
    if app.config["NOW_FN"] is None:
        app.config["NOW_FN"] = lambda: datetime.now(KST)
    start_dt, end_dt, problem = parse_event_window(app.config["EVENT_START"], app.config["EVENT_END"])
    if problem:
        app.logger.warning("%s — 기본 기간(%s)을 사용합니다.", problem, fmt_period(start_dt, end_dt))
    app.config["EVENT_START_DT"], app.config["EVENT_END_DT"] = start_dt, end_dt

    if not app.config["SECRET_KEY"]:  # data/.secret_key 자동 생성
        kp = os.path.join(os.path.dirname(os.path.abspath(app.config["DB_PATH"])), ".secret_key")
        os.makedirs(os.path.dirname(kp), exist_ok=True)
        if not os.path.exists(kp):
            with open(kp, "w") as f:
                f.write(secrets.token_hex(32))
            os.chmod(kp, 0o600)
        app.config["SECRET_KEY"] = open(kp).read().strip()

    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=app.config["BASE_URL"].startswith("https"),
        PERMANENT_SESSION_LIFETIME=timedelta(days=45),
        MAX_CONTENT_LENGTH=64 * 1024,
    )
    if os.path.exists(app.config["DB_PATH"]):  # 코드만 갱신하고 재시작해도 새 컬럼이 생기게
        conn = dbm.connect(app.config["DB_PATH"])
        try:
            dbm.migrate(conn)
        finally:
            conn.close()

    if app.config["TRUST_PROXY"]:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    app.config["PUZZLE_BOOK"] = PuzzleBook(app.config["PUZZLE_PATH"], app.config["PUZZLE_MAP_PATH"])
    with open(os.path.join(app.static_folder, "tree_slots.json"), encoding="utf-8") as f:
        app.config["TREE_SLOTS"] = json.load(f)

    # 이미지 에셋: static/img/<name>.(png|webp|jpg|svg) 가 있으면 사용, 없으면 SVG 플레이스홀더
    _exists = {}

    def find_asset(name):
        hit = _exists.get(name)
        if hit and time.time() - hit[0] < 10:
            return hit[1]
        found = None
        for ext in ("png", "webp", "jpg", "jpeg", "svg", "gif"):
            if os.path.exists(os.path.join(app.static_folder, "img", f"{name}.{ext}")):
                found = f"img/{name}.{ext}"
                break
        _exists[name] = (time.time(), found)
        return found

    @app.template_global()
    def art(name, cls="", alt=""):
        f = find_asset(name)
        if f:
            return Markup('<img class="art art-{n} {c}" src="{u}" alt="{a}" loading="lazy" decoding="async">').format(
                n=name, c=cls, u=url_for("static", filename=f), a=alt)
        if name == "sync_logo":
            return Markup('<span class="logo-text {}">SYNC</span>').format(cls)
        svg = art_mod.placeholder(name)
        return Markup('<span class="art art-{n} {c}" role="img" aria-label="{a}">{s}</span>').format(
            n=name, c=cls, a=alt, s=Markup(svg))

    @app.template_filter("kst")
    def kst(ms):
        if not ms:
            return "-"
        return datetime.fromtimestamp(ms / 1000, KST).strftime("%m-%d %H:%M")

    app.add_template_filter(mask_phone, "mask_phone")
    app.add_template_filter(format_phone, "format_phone")

    @app.teardown_appcontext
    def _close(_exc):
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()

    app.register_blueprint(bp)
    register_cli(app)
    return app


# ------------------------------------------------------------------ CLI
def register_cli(app):
    @app.cli.command("init-db")
    def init_db_cmd():
        """테이블 생성 + QR 토큰 시드 (재실행해도 토큰 유지)."""
        conn = dbm.connect(app.config["DB_PATH"])
        total = app.config["TOTAL_GIFTS"]
        dbm.init_db(conn, total)
        click.echo(f"DB 준비 완료: {app.config['DB_PATH']} (선물 {total}개)")
        unclaimed, claimed = dbm.extra_gifts(conn, total)
        if unclaimed or claimed:
            click.echo(f"경고: 설정(TOTAL_GIFTS={total})보다 많은 선물이 DB에 {len(unclaimed) + len(claimed)}개 있습니다.", err=True)
        if claimed:
            click.echo(f"회수 기록이 있어 남겨 두는 번호: {', '.join(map(str, claimed))}", err=True)
        if unclaimed:
            try:
                yes = click.confirm(
                    f"회수 기록이 없는 {len(unclaimed)}개(번호 {', '.join(map(str, unclaimed))})를 지울까요? "
                    "토큰·설치 위치·풀이 시도 기록도 함께 삭제됩니다", default=False)
            except click.Abort:  # 입력을 받을 수 없는 환경 (스크립트 등)
                yes = False
            if yes:
                click.echo(f"{dbm.delete_unclaimed_gifts(conn, unclaimed)}개 삭제")
            else:
                click.echo("지우지 않았습니다.")
        conn.close()

    @app.cli.command("test-mail")
    @click.argument("to")
    def test_mail_cmd(to):
        """SMTP 설정 확인용 테스트 메일 발송."""
        if not app.config["SMTP_HOST"]:
            raise click.ClickException("SMTP_HOST 환경변수가 비어 있습니다.")
        mailer.send_mail(app.config, to, f"[{texts.EVENT_TITLE}] 테스트 메일", "메일 발송 설정이 정상입니다.")
        click.echo(f"발송 완료: {to}")

    @app.cli.command("make-qr")
    @click.option("--out", default="qr_out", show_default=True, help="출력 폴더")
    def make_qr_cmd(out):
        """선물별 QR SVG + A4 인쇄용 sheet.html (한 페이지 6개, 오류정정 Q)."""
        conn = dbm.connect(app.config["DB_PATH"])
        rows = conn.execute("SELECT id, token FROM gifts WHERE id<=? ORDER BY id", (app.config["TOTAL_GIFTS"],)).fetchall()
        conn.close()
        if not rows:
            raise click.ClickException("선물이 없습니다. 먼저 flask --app app init-db 를 실행하세요.")
        os.makedirs(out, exist_ok=True)
        base = app.config["BASE_URL"].rstrip("/")
        cards = []
        for r in rows:
            qr = gift_qr(base, r["id"], r["token"])
            qr.save(os.path.join(out, f"gift_{r['id']:02d}.svg"), scale=10, border=2)
            cards.append(f'<div class="card"><div class="qr">{qr.svg_inline(border=2, omitsize=True)}</div>'
                         f'<div class="no">선물 #{r["id"]:02d}</div><div class="sub">루돌프의 배송 사고 · 종강 선물 회수 작전</div></div>')
        pages = "".join('<section class="page">' + "".join(cards[i:i + 6]) + "</section>" for i in range(0, len(cards), 6))
        html = (
            '<!doctype html><html lang="ko"><meta charset="utf-8"><title>QR 인쇄용</title><style>'
            "@page{size:A4;margin:10mm}body{margin:0;font-family:system-ui,sans-serif}"
            ".page{display:grid;grid-template-columns:1fr 1fr;grid-template-rows:repeat(3,minmax(0,1fr));gap:6mm;height:276mm;page-break-after:always}.page:last-child{page-break-after:auto}"
            ".card{border:1px dashed #888;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:2mm;break-inside:avoid}"
            ".qr svg{display:block;width:65mm;height:65mm}.no{font-size:22pt;font-weight:800;margin-top:2mm}.sub{font-size:9pt;color:#555}"
            f"</style><body>{pages}</body></html>"
        )
        with open(os.path.join(out, "sheet.html"), "w", encoding="utf-8") as f:
            f.write(html)
        click.echo(f"{len(rows)}개 QR 생성: {os.path.abspath(out)} (sheet.html 을 브라우저에서 인쇄)")

    @app.cli.command("reset-data")
    @click.option("--yes", is_flag=True, help="확인 없이 실행")
    def reset_data_cmd(yes):
        """테스트 데이터(참가자/회수/시도) 삭제. QR 토큰과 설치 위치는 유지."""
        if not yes:
            click.confirm("모든 참가자·회수 기록을 삭제합니다. 계속할까요?", abort=True)
        conn = dbm.connect(app.config["DB_PATH"])
        for t in ("claims", "unlocks", "attempts", "rate_events", "email_codes", "users"):
            conn.execute(f"DELETE FROM {t}")
        conn.execute("UPDATE gifts SET last_checked_ms=NULL")
        conn.close()
        click.echo("초기화 완료 (토큰/위치 유지)")

    @app.cli.command("purge-personal")
    @click.option("--yes", is_flag=True, help="확인 없이 실행")
    def purge_cmd(yes):
        """행사 종료 후 이름·학번·메일·전화번호·복수전공 삭제 (닉네임·기록은 유지)."""
        if not yes:
            click.confirm("모든 참가자의 이름·학번·메일·전화번호·복수전공 정보를 영구 삭제합니다. 시상 확인이 끝났나요?", abort=True)
        conn = dbm.connect(app.config["DB_PATH"])
        conn.execute("PRAGMA secure_delete=ON")
        conn.execute("UPDATE users SET real_name='', student_id=NULL, email=NULL, phone='', double_major=0")
        conn.execute("DELETE FROM email_codes")
        conn.execute("DELETE FROM rate_events")  # 키에 메일 주소가 들어 있음
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        conn.close()
        click.echo("이름·학번·메일·전화번호·복수전공 삭제 완료")

    @app.cli.command("purge-phones")
    @click.option("--yes", is_flag=True, help="확인 없이 실행")
    def purge_phones_cmd(yes):
        """행사 종료 후 전화번호만 일괄 삭제 (다른 정보와 기록은 유지)."""
        if not yes:
            click.confirm("모든 참가자의 전화번호를 영구 삭제합니다. 경품 전달이 끝났나요?", abort=True)
        conn = dbm.connect(app.config["DB_PATH"])
        conn.execute("PRAGMA secure_delete=ON")  # 지운 값이 파일의 빈 공간에 남지 않게
        n = conn.execute("UPDATE users SET phone='' WHERE phone<>''").rowcount
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        conn.close()
        click.echo(f"전화번호 {n}건 삭제 완료")


def make_app():
    return create_app()
