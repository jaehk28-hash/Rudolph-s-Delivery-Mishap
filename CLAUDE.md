# 루돌프의 배송 사고 — 종강 선물 회수 작전 (Flask)

경희대 컴퓨터공학부 학생회 SYNC 종강맞이 행사 사이트. 선물 QR 8개를 스캔 → 퍼즐로 자물쇠 해제 → 회수(보따리 트리에 컴퓨터가 켜짐). 순위는 회수 개수 많은 순 → 마지막 회수 시각 빠른 순(`ranking()` 하나로 통일, 1개 이상만), 상위 6명 시상, 하루 제한 없음. `/api/leaderboard` 에는 닉네임·개수·순위·도달 시각(`reached_label`, 한국 시간)만.
행사 기간 2026-12-07 10:30 ~ 12-10 16:30 (KST). 배포: 학교 클라우드 VM (Ubuntu 22.04, **Python 3.10**), gunicorn `--workers 1 --threads 4`.

## 구조
- `app.py` 라우트/검증/회수 트랜잭션/관리자/CLI (`create_app`). `wsgi.py` 는 gunicorn 진입점
- `config.py` 환경변수 · `db.py` SQLite(WAL) 스키마 · `mailer.py` 인증 메일 SMTP · `puzzles.py` 퍼즐 로딩/정답 검증 · `texts.py` 화면 문구 · `art.py` 이미지 플레이스홀더(SVG) · `marquee.py` 보따리의 COMPUTER 전구 간판
- `puzzle_data/puzzles.json` 퍼즐 정의 + **정답** (서버 전용. static/templates 에 두지 말 것)
- `templates/` Jinja, `static/` css·js·`tree_slots.json`(보따리 트리 칸 좌표)·`img/`(에셋을 넣는 곳)
- `tests/` pytest, `deploy/rudolph.service` systemd, `data/`(DB, gitignore), `qr_out/`(gitignore)
- `start.py/` 는 파일이 아니라 폴더(초기 `Hello` 예제). 건드리지 않음

## 실행 / 테스트
```
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
cp .env.example .env
.venv/bin/flask --app app init-db          # 테이블 + QR 토큰 8개 (재실행해도 토큰 유지)
.venv/bin/flask --app app run --debug      # http://127.0.0.1:5000
.venv/bin/python -m pytest -q
```
CLI: `init-db`, `make-qr [--out qr_out]`, `reset-data [--yes]`, `purge-phones [--yes]`, `purge-personal [--yes]`, `test-mail <주소>`.

## 지켜야 할 규칙
- 퍼즐 정답을 HTML/JS/JSON 응답/정적 파일로 내보내지 않는다 (`PuzzleBook.public()` 만 클라이언트로). 테스트가 검사함
- 회수는 `claim_tx` 의 `BEGIN IMMEDIATE` 트랜잭션 안에서만. 퍼즐 unlock(30분) 없이는 회수 불가
- 객관식(choice·multi)은 선물별로 하루 2번 틀리면 KST 0시까지 잠금 (`QUIZ_RULE`). `attempts` 의 오답을 날짜 범위로 세고, 확인과 기록은 `BEGIN IMMEDIATE` 안에서. 주관식은 3번마다 60초 대기
- 모든 POST 는 CSRF(폼 `csrf_token`, fetch 는 `X-CSRF-Token`). `next` 는 `/g/숫자?k=토큰` 형식만 허용
- 참가 등록은 `/signup/email` 에서 @khu.ac.kr 인증 후에만. 인증 코드는 세션(클라이언트에서 읽힘)에 두지 말고 DB 에 해시로. 테스트는 `MAIL_SEND` 로 발송을 가로챔
- 전화번호는 로그·공개 화면에 남기지 않는다. 관리자 화면·CSV 는 `mask_phone`, 전체 번호는 `/admin/contacts` 에서만
- users 컬럼 추가는 `db.USER_COLUMNS` 에 (앱 시작과 `init-db` 때 자동 마이그레이션)
- 시간은 `NOW_FN`(config) 으로 주입 → 테스트에서 날짜 변경. 외부 CDN 사용 금지
- QR: `gift_qr()` 하나로 생성. SVG 는 `omitsize=True`(viewBox) 필수. 관리자 인쇄 화면은 `/admin/qr-sheet`
- 이미지: `static/img/<이름>.png|webp|jpg|svg` 가 있으면 사용, 없으면 `art.py` SVG. 레퍼런스 이미지·기업 로고는 저장소에 넣지 않는다
- 전체 배경은 사진 없이 `scenery.py` 가 그리는 인라인 SVG 마을 (캐릭터 없이 풍경·건물만, 전구는 8초 이상 주기로만 변화)
- 색은 `static/css/style.css` 의 `:root` 변수로만 정의한다 (인쇄용 `qr-sheet.css` 는 별도)
- 확인 없이 git push / force push / 머지 커밋 금지. 커밋은 요청 시에만
