"""환경변수 기반 설정."""
import os
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))  # Asia/Seoul (DST 없음)


def env_bool(name, default=False):
    v = os.environ.get(name)
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "yes", "on")


DEFAULT_EVENT_START = "2026-12-07 10:30"
DEFAULT_EVENT_END = "2026-12-10 16:30"


def parse_when(value, end=False):
    """'2026-12-07', '2026-12-07 10:30', '2026-12-07T10:30:00+09:00' -> KST aware datetime.
    시간대가 없으면 KST. end 는 배타적 상한: 시각까지 주면 그 시각에 종료,
    날짜만 주면 그날 23:59:59 까지(= 다음 날 00:00 미만). 시작을 날짜만 주면 그날 00:00.
    형식이 잘못되면 ValueError."""
    value = value.strip()
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=KST)
    dt = dt.astimezone(KST)
    if end and len(value) <= 10:
        dt = dt + timedelta(days=1)
    return dt


def parse_event_window(start, end):
    """(시작, 종료) 문자열 -> KST datetime 쌍. 잘못된 형식이거나 종료가 시작보다 앞서면 기본 기간으로 돌아간다.
    두 번째 값은 문제가 있었을 때의 사유(없으면 None)."""
    try:
        s, e = parse_when(start), parse_when(end, end=True)
        if e > s:
            return s, e, None
        reason = "EVENT_END 가 EVENT_START 보다 늦어야 합니다"
    except (ValueError, TypeError, AttributeError):
        reason = "EVENT_START/EVENT_END 형식이 잘못되었습니다 (예: 2026-12-07 10:30)"
    return parse_when(DEFAULT_EVENT_START), parse_when(DEFAULT_EVENT_END, end=True), reason


def default_config():
    base = os.path.dirname(os.path.abspath(__file__))
    return {
        "SECRET_KEY": os.environ.get("SECRET_KEY", ""),
        "DB_PATH": os.environ.get("DB_PATH", os.path.join(base, "data", "rudolph.db")),
        "EVENT_START": os.environ.get("EVENT_START", DEFAULT_EVENT_START),
        "EVENT_END": os.environ.get("EVENT_END", DEFAULT_EVENT_END),
        "TOTAL_GIFTS": int(os.environ.get("TOTAL_GIFTS", "8")),
        "ADMIN_PASSWORD": os.environ.get("ADMIN_PASSWORD", ""),
        "BASE_URL": os.environ.get("BASE_URL", "http://localhost:8000"),
        "EXCLUSIVE_CLAIM": env_bool("EXCLUSIVE_CLAIM", False),
        "TRUST_PROXY": env_bool("TRUST_PROXY", False),
        "PORT": int(os.environ.get("PORT", "8000")),
        # 인증 메일 (SMTP)
        "SMTP_HOST": os.environ.get("SMTP_HOST", ""),
        "SMTP_PORT": int(os.environ.get("SMTP_PORT", "587")),
        "SMTP_USER": os.environ.get("SMTP_USER", ""),
        "SMTP_PASSWORD": os.environ.get("SMTP_PASSWORD", ""),
        "MAIL_FROM": os.environ.get("MAIL_FROM", ""),
        # 내부 설정
        "MAIL_SEND": None,  # 테스트에서 발송을 가로챔 (to, subject, body)
        "CODE_VALID_SEC": 10 * 60,
        "CODE_RESEND_SEC": 60,
        "CODE_MAX_TRIES": 5,
        "VERIFIED_VALID_SEC": 30 * 60,
        "NOW_FN": None,  # 테스트에서 시간을 주입 (인자 없는 callable -> aware datetime)
        "HASH_METHOD": "pbkdf2:sha256:260000",
        "PUZZLE_PATH": os.path.join(base, "puzzle_data", "puzzles.json"),
        "PUZZLE_MAP_PATH": os.path.join(base, "data", "puzzle_map.json"),
        "PRIZES": [30000, 20000, 20000, 10000, 10000, 10000],
        "MONSTER_MIN_GIFTS": 3,  # 추가 혜택(몬스터 에너지) 대상 회수 개수
        "MONSTER_LIMIT": 70,  # 준비 수량. 넘어도 차단하지 않고 관리자 화면에 표시만 한다
        # 객관식(choice, multi) 오답 제한: 퀴즈(선물)별 하루 max_wrong 번, 매일 reset_hour 시(KST)에 초기화
        "QUIZ_RULE": {"max_wrong": 2, "reset_hour": 0},
        "UNLOCK_VALID_SEC": 30 * 60,
        "LOCK_AFTER_WRONG": 3,
        "LOCK_SECONDS": 60,
        # (허용 횟수, 윈도우 초)
        "RATE_LIMITS": {
            "signup": (20, 600),
            "login": (20, 600),
            "admin": (10, 600),
            "solve": (60, 600),
            "mail_ip": (60, 600),  # 캠퍼스 와이파이는 IP 를 공유하므로 넉넉하게
            "mail_addr": (5, 3600),
            "leaderboard": (1200, 60),  # 20초 자동 갱신 × 공용망 동시 접속 약 400명
        },
    }
