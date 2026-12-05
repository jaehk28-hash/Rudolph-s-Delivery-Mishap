"""화면에 쓰이는 고정 문구. 코드 수정 없이 여기서만 바꾸면 된다."""

EVENT_TITLE = "루돌프의 배송 사고"
EVENT_SUBTITLE = "종강 선물 회수 작전"
HOST = "제28대 컴퓨터공학부 학생회 SYNC"

# 인트로 (루돌프 대사). {n} = 두 자리 선물 번호
INTRO_LINES = [
    "아앗! 오배송이다! 🦌",
    "선물 #{n}이 엉뚱한 곳에 떨어졌어요.",
    "주인에게 돌아가려면 자물쇠를 풀어야 해요!",
]
TREE_HINT = "택배 상자를 탭해서 자물쇠를 확인하세요!"
WRONG_MESSAGE = "자물쇠가 꿈쩍도 안 해요!"
LOCKED_MESSAGE = "루돌프가 자물쇠를 점검 중이에요"
UNLOCKED_MESSAGE = "철컥! 자물쇠가 풀렸어요!"

SUCCESS_TITLE = "🎉 선물 #{n} 회수 완료!"
SUCCESS_LINES = [
    "루돌프의 배송을 도와주셔서 감사합니다.",
    "나의 선물 보따리: {mine}개 / {total}개",
]
COMPLETE_LINES = ["🏁 {total}개 전부 회수! {rank}번째로 완주했어요."]
ALREADY_TITLE = "📦 내가 이미 회수한 선물이에요."
ALREADY_LINES = ["추가 점수는 지급되지 않습니다."]
LATE_TITLE = "🦌 한발 늦었어요!"
LATE_LINES = ["이 선물은 다른 대원이 이미 회수했습니다.", "다른 선물을 찾아주세요!"]
BEFORE_TITLE = "⏳ 아직 시작 전이에요"
BEFORE_LINES = ["행사는 {start}에 시작됩니다.", "조금만 기다려 주세요!"]
AFTER_TITLE = "배송 완료!"
AFTER_LINES = ["여러분 덕분에 종강 선물이 무사히 도착했습니다."]
NOT_FOUND_TITLE = "쿵! 길을 잘못 들었어요"
NOT_FOUND_LINES = ["찾으시는 페이지(또는 QR)가 없어요.", "QR 주소가 훼손되지 않았는지 확인해 주세요."]

FOOTER_LINES = [
    "제28대 경희대학교 컴퓨터공학부 학생회 SYNC '모두의 생각을 이어가다'",
    "전자정보대학관 240호 · khu_computer@khu.ac.kr",
]
INSTAGRAM = ("@khu_computer", "https://www.instagram.com/khu_computer")

MAIL_BODY = (
    "루돌프의 배송 사고 참가 인증 코드입니다.\n\n"
    "    {code}\n\n"
    "{minutes}분 안에 입력해 주세요. 요청한 적이 없다면 이 메일은 무시하셔도 됩니다."
)

PRIZE_SECTION = "배달의 민족 상품권"
PRIZE_NAME = "배달의민족 상품권"
VOUCHER_NAME = "아센 이용권 30분"
EXTRA_PERK = "선물 QR 3개 이상 회수 시 몬스터 에너지 울트라 1캔 (총 70개)"

PHONE_WARNING = "상품 수령을 위해 정확히 기입해주세요."
PHONE_PURPOSE = "경품 전달 목적으로만 사용하며 이벤트 종료 후 삭제됩니다."
PHONE_ERROR = "전화번호는 010으로 시작하는 휴대전화 번호(숫자 10~11자리)로 입력해 주세요."
DOUBLE_MAJOR_LABEL = "컴퓨터공학과 복수전공이면 체크해주세요"

CONSENT_TEXT = (
    "이름, 학번, 학교 메일, 복수전공 여부는 본인 인증, 시상 대상 확인과 아센 이용권 지급에만 사용하며, "
    "행사 종료 후 파기합니다. 전화번호는 " + PHONE_PURPOSE + " (순위표에는 닉네임만 공개됩니다.)"
)
