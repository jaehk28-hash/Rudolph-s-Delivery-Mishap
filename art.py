"""이미지 에셋 플레이스홀더 (코드로 그린 SVG).

static/img/<이름>.(png|webp|jpg|svg) 파일이 있으면 그 파일을 쓰고,
없으면 아래 SVG 를 인라인으로 출력한다. 캐릭터는 독자 디자인이며 특정 기업/작품과 무관하다.
"""
import math
import random

OUT = "#2a1608"   # 캐릭터 외곽선
BROWN = "#b98250"
CREAM = "#e8c9a0"
RED = "#d62839"
GOLD = "#f6c667"
KRAFT = "#c9a47a"
PINE = "#1f5d3a"


def _svg(vb, body, extra=""):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" focusable="false" {extra}>{body}</svg>'


# ---------------------------------------------------------------- 루돌프(독자 디자인 순록)
def _antlers():
    return (
        '<g fill="none" stroke="#6b4423" stroke-width="7" stroke-linecap="round">'
        '<path d="M72 64 C62 40 56 28 48 14 M64 44 C54 40 46 38 38 30 M60 30 C54 26 50 22 46 18"/>'
        '<path d="M128 64 C138 40 144 28 152 14 M136 44 C146 40 154 38 162 30 M140 30 C146 26 150 22 154 18"/></g>'
    )


def _neck():
    return (
        f'<path d="M62 150 Q100 236 138 150Z" fill="{BROWN}" stroke="{OUT}" stroke-width="5" stroke-linejoin="round"/>'
        f'<path d="M64 168 Q100 192 136 168 L136 184 Q100 208 64 184Z" fill="{RED}" stroke="{OUT}" stroke-width="4"/>'
        f'<circle cx="100" cy="200" r="11" fill="{GOLD}" stroke="{OUT}" stroke-width="4"/>'
        f'<path d="M92 202 H108" stroke="{OUT}" stroke-width="3"/>'
    )


def _head(face):
    return (
        f'<ellipse cx="50" cy="86" rx="15" ry="22" transform="rotate(-30 50 86)" fill="{BROWN}" stroke="{OUT}" stroke-width="5"/>'
        f'<ellipse cx="150" cy="86" rx="15" ry="22" transform="rotate(30 150 86)" fill="{BROWN}" stroke="{OUT}" stroke-width="5"/>'
        f'<ellipse cx="100" cy="108" rx="52" ry="48" fill="{BROWN}" stroke="{OUT}" stroke-width="5"/>'
        f'<ellipse cx="100" cy="134" rx="32" ry="24" fill="{CREAM}" stroke="{OUT}" stroke-width="4"/>'
        f'<circle cx="100" cy="124" r="14" fill="#e63946" stroke="{OUT}" stroke-width="4"/>'
        '<circle cx="95" cy="119" r="4" fill="#ffd6d9"/>' + face
    )


def _eyes_panic():
    return (
        '<circle cx="78" cy="96" r="12" fill="#fff" stroke="#2a1608" stroke-width="4"/>'
        '<circle cx="122" cy="96" r="12" fill="#fff" stroke="#2a1608" stroke-width="4"/>'
        '<circle cx="80" cy="98" r="3.5" fill="#2a1608"/><circle cx="120" cy="98" r="3.5" fill="#2a1608"/>'
        '<path d="M62 78 L90 84 M138 78 L110 84" stroke="#2a1608" stroke-width="5" stroke-linecap="round"/>'
        # 이를 악문 입
        '<rect x="78" y="146" width="44" height="18" rx="5" fill="#fff" stroke="#2a1608" stroke-width="4"/>'
        '<path d="M89 146 V164 M100 146 V164 M111 146 V164 M78 155 H122" stroke="#2a1608" stroke-width="2.5"/>'
        # 떠는 선, 땀
        '<path d="M30 112 q-8 6 0 12 M24 106 q-8 10 0 20 M170 112 q8 6 0 12 M176 106 q8 10 0 20" fill="none" stroke="#6b4423" stroke-width="3" stroke-linecap="round"/>'
        '<path d="M148 62 q-6 12 0 16 q6 -4 0 -16z" fill="#7fd0ff" stroke="#2a1608" stroke-width="2"/>'
    )


def _eyes_grumpy():
    return (
        '<path d="M64 98 H92 M108 98 H136" stroke="#2a1608" stroke-width="5" stroke-linecap="round"/>'
        '<path d="M68 100 q10 8 20 0 M112 100 q10 8 20 0" fill="none" stroke="#2a1608" stroke-width="3"/>'
        '<path d="M64 86 L90 92 M136 86 L110 92" stroke="#2a1608" stroke-width="4" stroke-linecap="round"/>'
        '<path d="M86 156 H114" stroke="#2a1608" stroke-width="4" stroke-linecap="round"/>'
    )


def _eyes_happy():
    return (
        '<path d="M66 100 q12 -14 24 0 M110 100 q12 -14 24 0" fill="none" stroke="#2a1608" stroke-width="5" stroke-linecap="round"/>'
        '<path d="M80 148 q20 24 40 0z" fill="#8c1d2b" stroke="#2a1608" stroke-width="4" stroke-linejoin="round"/>'
        '<path d="M90 156 q10 8 20 0" fill="#ff8da1"/>'
        '<circle cx="64" cy="124" r="8" fill="#ff9aa8" opacity=".7"/><circle cx="136" cy="124" r="8" fill="#ff9aa8" opacity=".7"/>'
    )


def rudolph(mood):
    face = {"panic": _eyes_panic, "grumpy": _eyes_grumpy, "happy": _eyes_happy}[mood]()
    extra = ""
    if mood == "grumpy":  # 팔짱
        extra = (
            f'<path d="M58 196 Q100 176 142 196" fill="none" stroke="{OUT}" stroke-width="16" stroke-linecap="round"/>'
            f'<path d="M58 196 Q100 176 142 196" fill="none" stroke="{BROWN}" stroke-width="9" stroke-linecap="round"/>'
            f'<circle cx="60" cy="198" r="8" fill="#3a2a22" stroke="{OUT}" stroke-width="3"/><circle cx="140" cy="198" r="8" fill="#3a2a22" stroke="{OUT}" stroke-width="3"/>'
        )
    return _svg("0 0 200 230", _antlers() + _neck() + _head(face) + extra)


def rudolph_run():
    """당근을 문 채 질주."""
    body = (
        '<path d="M6 100 H60 M0 126 H48 M12 152 H56" stroke="#9fb4ff" stroke-width="5" stroke-linecap="round" opacity=".7"/>'
        f'<ellipse cx="150" cy="150" rx="78" ry="38" fill="{BROWN}" stroke="{OUT}" stroke-width="5"/>'
        f'<path d="M96 168 L70 206 M128 178 L120 214 M178 178 L196 214 M208 166 L238 200" stroke="{OUT}" stroke-width="14" stroke-linecap="round"/>'
        f'<path d="M96 168 L70 206 M128 178 L120 214 M178 178 L196 214 M208 166 L238 200" stroke="{BROWN}" stroke-width="7" stroke-linecap="round"/>'
        f'<path d="M222 150 Q250 150 262 130" fill="none" stroke="{OUT}" stroke-width="5"/>'
        f'<path d="M226 138 Q244 130 252 112" stroke="{RED}" stroke-width="14" stroke-linecap="round" opacity="0"/>'
        '<g transform="translate(150 -20) scale(.8)">' + _antlers()
        + _head(
            '<path d="M66 100 L90 96 M110 96 L134 100" stroke="#2a1608" stroke-width="5" stroke-linecap="round"/>'
            '<circle cx="80" cy="104" r="5" fill="#2a1608"/><circle cx="120" cy="104" r="5" fill="#2a1608"/>'
            '<path d="M84 150 H116" stroke="#2a1608" stroke-width="4" stroke-linecap="round"/>'
            '<path d="M104 150 L170 140 L104 158Z" fill="#ff8a1f" stroke="#2a1608" stroke-width="3" stroke-linejoin="round"/>'
            '<path d="M170 140 l14 -10 M170 140 l16 2 M170 140 l12 10" stroke="#3aa356" stroke-width="5" stroke-linecap="round"/>'
        )
        + f'<path d="M62 168 Q100 192 138 168 L138 184 Q100 208 62 184Z" fill="{RED}" stroke="{OUT}" stroke-width="4"/>'
        + f'<circle cx="100" cy="200" r="11" fill="{GOLD}" stroke="{OUT}" stroke-width="4"/></g>'
    )
    return _svg("0 0 330 230", body)


def rudolph_mugshot():
    """머그샷 구도: 줄무늬 벽은 CSS, 보드 글씨는 HTML. 이 SVG 는 캐릭터와 보드를 든 발굽만."""
    body = (
        f'<rect x="38" y="190" width="124" height="110" rx="22" fill="#e07b2f" stroke="{OUT}" stroke-width="5"/>'
        '<path d="M38 230 H162 M38 262 H162" stroke="#2a1608" stroke-width="6"/>'
        + _antlers() + _neck().replace("M62 150 Q100 236 138 150Z", "M62 150 Q100 200 138 150Z")
        + _head(_eyes_panic())
        + f'<circle cx="44" cy="276" r="14" fill="#3a2a22" stroke="{OUT}" stroke-width="4"/>'
        + f'<circle cx="156" cy="276" r="14" fill="#3a2a22" stroke="{OUT}" stroke-width="4"/>'
    )
    return _svg("0 0 200 300", body)


# ---------------------------------------------------------------- 산타 사고 장면
def _santa_head(cx, cy, s=1.0, eyes="dot"):
    e = {
        "dot": '<circle cx="-14" cy="-6" r="4" fill="#2a1608"/><circle cx="14" cy="-6" r="4" fill="#2a1608"/>',
        "x": '<path d="M-20 -12 l12 12 M-8 -12 l-12 12 M8 -12 l12 12 M20 -12 l-12 12" stroke="#2a1608" stroke-width="3.5" stroke-linecap="round"/>',
        "side": '<circle cx="-10" cy="-6" r="4" fill="#2a1608"/><circle cx="18" cy="-6" r="4" fill="#2a1608"/>',
    }[eyes]
    return (
        f'<g transform="translate({cx} {cy}) scale({s})">'
        '<path d="M-34 -4 Q-40 56 0 62 Q40 56 34 -4Z" fill="#fff" stroke="#2a1608" stroke-width="4" stroke-linejoin="round"/>'
        '<circle cx="0" cy="-2" r="32" fill="#f3c9a5" stroke="#2a1608" stroke-width="4"/>'
        '<path d="M-33 8 Q0 40 33 8 Q36 40 0 50 Q-36 40 -33 8Z" fill="#fff" stroke="#2a1608" stroke-width="4" stroke-linejoin="round"/>'
        f'{e}<circle cx="0" cy="6" r="6" fill="#ff9aa8" stroke="#2a1608" stroke-width="3"/>'
        '<path d="M-34 -14 Q-30 -56 6 -64 Q34 -56 34 -14Z" fill="#d62839" stroke="#2a1608" stroke-width="4" stroke-linejoin="round"/>'
        '<rect x="-38" y="-20" width="76" height="14" rx="7" fill="#fff" stroke="#2a1608" stroke-width="4"/>'
        '<circle cx="14" cy="-70" r="9" fill="#fff" stroke="#2a1608" stroke-width="4"/></g>'
    )


def _box(x, y, w, h, color, ribbon):
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{color}" stroke="#2a1608" stroke-width="3.5"/>'
        f'<rect x="{x + w / 2 - 4}" y="{y}" width="8" height="{h}" fill="{ribbon}" stroke="#2a1608" stroke-width="2"/>'
    )


def santa_tired():
    body = (
        '<ellipse cx="150" cy="186" rx="130" ry="10" fill="#000" opacity=".25"/>'
        + _box(86, 118, 70, 66, "#2f7d4f", "#f6c667")
        + _box(146, 128, 64, 56, "#3d63c9", "#ffe3a3")
        + _box(112, 84, 56, 40, "#d62839", "#f6c667")
        + _box(60, 150, 40, 34, "#8a4fc3", "#f6c667")
        + '<path d="M96 120 L40 98 M200 128 L262 108" stroke="#2a1608" stroke-width="22" stroke-linecap="round"/>'
        '<path d="M96 120 L40 98 M200 128 L262 108" stroke="#d62839" stroke-width="15" stroke-linecap="round"/>'
        '<circle cx="34" cy="96" r="10" fill="#fff" stroke="#2a1608" stroke-width="3.5"/><circle cx="268" cy="106" r="10" fill="#fff" stroke="#2a1608" stroke-width="3.5"/>'
        + _santa_head(150, 70, .7, "x")
        + '<path d="M186 170 L210 150 M214 178 L240 160" stroke="#d62839" stroke-width="12" stroke-linecap="round"/>'
        '<path d="M236 140 l16 -10 -4 20z M258 156 l16 -8 -2 18z" fill="#2b2b33" stroke="#2a1608" stroke-width="3" stroke-linejoin="round"/>'
        '<g fill="#ffe3a3"><path d="M120 30 l4 8 9 1 -7 6 2 9 -8 -4 -8 4 2 -9 -7 -6 9 -1z" transform="scale(.8) translate(40 0)"/></g>'
    )
    return _svg("0 0 300 200", body)


def santa_crash():
    random.seed(7)
    bricks = ""
    for row in range(11):
        off = 0 if row % 2 else 20
        for col in range(-1, 8):
            bricks += f'<rect x="{col * 40 + off}" y="{row * 20}" width="38" height="18" fill="#8a7f94" stroke="#5f566b" stroke-width="2"/>'
    body = (
        bricks
        + '<path d="M150 96 L120 60 L132 30 M150 96 L190 72 L214 40 M150 96 L206 110 L250 104 M150 96 L100 120 L52 128 M150 96 L162 150 L150 200 M150 96 L120 150 L96 190" '
        'fill="none" stroke="#2a1608" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/>'
        '<ellipse cx="150" cy="98" rx="30" ry="26" fill="#2a2433"/>'
        '<path d="M138 120 L132 170 M164 120 L174 168" stroke="#2a1608" stroke-width="22" stroke-linecap="round"/>'
        '<path d="M138 120 L132 170 M164 120 L174 168" stroke="#d62839" stroke-width="15" stroke-linecap="round"/>'
        '<path d="M120 170 h24 l4 18 h-34z M164 168 h26 l4 18 h-36z" fill="#2b2b33" stroke="#2a1608" stroke-width="3.5" stroke-linejoin="round"/>'
        '<path d="M60 30 l5 10 11 1 -8 8 2 11 -10 -6 -10 6 2 -11 -8 -8 11 -1z M236 56 l4 8 9 1 -6 6 2 9 -9 -5 -8 5 2 -9 -7 -6 9 -1z" fill="#ffe3a3" stroke="#2a1608" stroke-width="2"/>'
    )
    return _svg("0 0 300 220", body, 'preserveAspectRatio="xMidYMid slice"')


def santa_shush():
    body = (
        '<path d="M20 230 Q30 150 100 150 Q170 150 180 230Z" fill="#d62839" stroke="#2a1608" stroke-width="4"/>'
        + _santa_head(100, 100, 1.5, "side")
        + '<rect x="92" y="96" width="16" height="64" rx="8" fill="#f3c9a5" stroke="#2a1608" stroke-width="4"/>'
        '<path d="M92 142 q8 6 16 0" fill="none" stroke="#2a1608" stroke-width="2.5"/>'
        '<path d="M70 190 q22 -34 52 -34" fill="none" stroke="#f3c9a5" stroke-width="0"/>'
    )
    return _svg("0 0 200 230", body)


# ---------------------------------------------------------------- 상자/아이콘
def parcel_locked():
    body = (
        f'<rect x="8" y="22" width="104" height="72" rx="4" fill="{KRAFT}" stroke="#7a5a35" stroke-width="3.5"/>'
        '<path d="M8 40 H112" stroke="#a98456" stroke-width="3"/>'
        '<rect x="50" y="22" width="20" height="72" fill="#ead3ad" stroke="#a98456" stroke-width="2"/>'
        '<path d="M8 22 L20 8 H100 L112 22Z" fill="#d6b88e" stroke="#7a5a35" stroke-width="3.5" stroke-linejoin="round"/>'
        '<rect x="74" y="52" width="32" height="34" rx="2" fill="#fffaf0" stroke="#7a5a35" stroke-width="2"/>'
        '<path d="M78 60 H102 M78 66 H98 M78 72 H100" stroke="#8d8d8d" stroke-width="2"/>'
        '<rect x="78" y="76" width="18" height="6" fill="#d62839"/>'
    )
    return _svg("0 0 120 100", body)


def gift_open():
    body = (
        '<circle cx="80" cy="76" r="62" fill="#ffe3a3" opacity=".25"/><circle cx="80" cy="76" r="44" fill="#ffe3a3" opacity=".25"/>'
        f'<rect x="28" y="70" width="104" height="70" rx="4" fill="{RED}" stroke="#7d111c" stroke-width="4"/>'
        f'<rect x="72" y="70" width="16" height="70" fill="{PINE}" stroke="#143d26" stroke-width="2.5"/>'
        '<g transform="rotate(-14 80 60)">'
        f'<rect x="20" y="46" width="120" height="26" rx="4" fill="#e63946" stroke="#7d111c" stroke-width="4"/>'
        f'<rect x="72" y="46" width="16" height="26" fill="{PINE}" stroke="#143d26" stroke-width="2.5"/>'
        '<path d="M80 38 L56 14 Q50 30 66 40Z M80 38 L104 14 Q110 30 94 40Z" fill="#2f8a57" stroke="#143d26" stroke-width="3" stroke-linejoin="round"/>'
        '<circle cx="80" cy="40" r="8" fill="#d62839" stroke="#7d111c" stroke-width="3"/>'
        '<path d="M44 66 L52 52 L60 66Z" fill="#1f5d3a" opacity=".55"/></g>'
        '<path d="M80 62 V6 M54 66 L24 22 M106 66 L136 22" stroke="#ffe3a3" stroke-width="5" stroke-linecap="round" opacity=".8"/>'
    )
    return _svg("0 0 160 150", body)


def computer():
    return _svg(
        "0 0 120 110",
        f'<rect x="8" y="6" width="104" height="74" rx="8" fill="#d9dee8" stroke="{OUT}" stroke-width="5"/>'
        '<rect x="18" y="16" width="84" height="54" rx="3" fill="#12305a"/>'
        '<path d="M30 30 L42 40 L30 50 M50 52 H72" fill="none" stroke="#7dffb0" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<path d="M48 80 H72 L78 96 H42Z" fill="#aab3c5" stroke="{OUT}" stroke-width="4" stroke-linejoin="round"/>'
        f'<rect x="30" y="95" width="60" height="9" rx="4" fill="{GOLD}" stroke="{OUT}" stroke-width="4"/>',
    )


def icon_lock():
    body = (
        '<path class="shackle" d="M16 34 V22 a14 14 0 0 1 28 0 V34" fill="none" stroke="#aab3c5" stroke-width="7" stroke-linecap="round"/>'
        '<rect x="6" y="32" width="48" height="34" rx="7" fill="#3a4256" stroke="#151a26" stroke-width="3.5"/>'
        '<rect x="9" y="35" width="42" height="9" rx="4" fill="#59627a" opacity=".6"/>'
        '<circle cx="30" cy="48" r="5" fill="#0b0e17"/><path d="M28 50 h4 l1 9 h-6z" fill="#0b0e17"/>'
    )
    return _svg("0 0 60 70", body, 'class="lock-svg"')


def icon_key():
    body = (
        f'<circle cx="16" cy="20" r="12" fill="{RED}" stroke="#7d111c" stroke-width="4"/><circle cx="16" cy="20" r="4.5" fill="#1a0b10"/>'
        f'<rect x="26" y="16" width="46" height="8" rx="3" fill="{RED}" stroke="#7d111c" stroke-width="3.5"/>'
        f'<path d="M54 24 v10 h7 v-10 M65 24 v7 h6 v-7" fill="{RED}" stroke="#7d111c" stroke-width="3" stroke-linejoin="round"/>'
        '<path d="M10 14 q4 -5 9 -3" stroke="#ffb3ba" stroke-width="2.5" fill="none" stroke-linecap="round"/>'
    )
    return _svg("0 0 80 40", body)


# ---------------------------------------------------------------- 트리 / 배경
def tree():
    tiers = [
        "200,40 118,172 282,172",
        "200,112 88,284 312,284",
        "200,204 58,404 342,404",
        "200,304 28,548 372,548",
    ]
    parts = [f'<polygon points="{t}" fill="{PINE}" stroke="#123a24" stroke-width="5" stroke-linejoin="round"/>' for t in tiers]
    parts.append('<rect x="172" y="546" width="56" height="46" fill="#5a3a22" stroke="#2a1608" stroke-width="4"/>')
    pts, bulbs = [], []
    y = 62.0
    while y < 540:
        amp = min(165.0, (y - 40) * 0.44)
        x = 200 + amp * 0.86 * math.sin(y / 21.0)
        pts.append(f"{x:.1f} {y:.1f}")
        y += 5
    for i in range(0, len(pts), 4):
        x, yy = pts[i].split()
        bulbs.append(f'<circle class="bulb b{i % 5}" cx="{x}" cy="{yy}" r="4.6" fill="#ffe3a3"/>')
    parts.append('<path class="lights-wire" d="M' + " L".join(pts) + '" fill="none" stroke="#c9a14a" stroke-width="2.2" opacity=".85"/>')
    parts.extend(bulbs)
    star = " ".join(
        f"{200 + (26 if i % 2 == 0 else 11) * math.sin(math.pi * i / 5):.1f},{26 - (26 if i % 2 == 0 else 11) * math.cos(math.pi * i / 5) + 10:.1f}"
        for i in range(10)
    )
    parts.append(f'<polygon class="tree-star" points="{star}" fill="{GOLD}" stroke="#a8761a" stroke-width="3" stroke-linejoin="round"/>')
    return _svg("0 0 400 600", "".join(parts))


def bg_village():
    random.seed(11)
    stars = "".join(
        f'<circle cx="{random.randint(0, 400)}" cy="{random.randint(0, 420)}" r="{random.choice((.8, 1, 1.4, 1.8))}" fill="#fff" opacity="{random.choice((.5, .7, .9))}"/>'
        for _ in range(70)
    )
    houses = ""
    for i, (x, w, h, c) in enumerate([(-10, 90, 80, "#1b2347"), (70, 70, 110, "#202a55"), (150, 100, 70, "#1b2347"), (240, 80, 100, "#222d5a"), (318, 100, 84, "#1b2347")]):
        base = 640
        houses += f'<rect x="{x}" y="{base - h}" width="{w}" height="{h + 160}" fill="{c}"/>'
        houses += f'<polygon points="{x - 6},{base - h} {x + w / 2},{base - h - 34} {x + w + 6},{base - h}" fill="#e9eefc" opacity=".9"/>'
        for wx in range(int(x) + 12, int(x + w) - 14, 28):
            for wy in range(int(base - h) + 14, base - 16, 32):
                if random.random() > .35:
                    houses += f'<rect x="{wx}" y="{wy}" width="14" height="16" rx="2" fill="#ffb347" opacity="{random.choice((.75, .95))}"/>'
    lamps = "".join(
        f'<rect x="{x}" y="590" width="4" height="70" fill="#0a1020"/><circle cx="{x + 2}" cy="586" r="16" fill="#ffd27a" opacity=".25"/><circle cx="{x + 2}" cy="586" r="6" fill="#ffe3a3"/>'
        for x in (36, 190, 352)
    )
    body = (
        '<defs><linearGradient id="vg-sky" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#0a1020"/><stop offset=".55" stop-color="#13214a"/><stop offset=".85" stop-color="#3b2d6b"/><stop offset="1" stop-color="#6a4a8c"/></linearGradient></defs>'
        '<rect width="400" height="800" fill="url(#vg-sky)"/>' + stars
        + '<circle cx="320" cy="90" r="26" fill="#fff6d8" opacity=".95"/><circle cx="320" cy="90" r="46" fill="#fff6d8" opacity=".12"/>'
        + '<path d="M0 560 Q100 500 200 548 T400 520 V800 H0Z" fill="#2a2255"/>'
        + houses + lamps
        + '<path d="M0 650 Q120 620 220 646 T400 636 V800 H0Z" fill="#e9eefc"/><path d="M0 700 Q160 676 400 706 V800 H0Z" fill="#cfd8f0"/>'
    )
    return _svg("0 0 400 800", body, 'preserveAspectRatio="xMidYMax slice"')


PLACEHOLDERS = {
    "rudolph_panic": lambda: rudolph("panic"),
    "rudolph_grumpy": lambda: rudolph("grumpy"),
    "rudolph_happy": lambda: rudolph("happy"),
    "rudolph_run": rudolph_run,
    "rudolph_mugshot": rudolph_mugshot,
    "tree": tree,
    "parcel_locked": parcel_locked,
    "gift_open": gift_open,
    "computer": computer,
    "icon_lock": icon_lock,
    "icon_key": icon_key,
    "bg_village": bg_village,
    "santa_tired": santa_tired,
    "santa_crash": santa_crash,
    "santa_shush": santa_shush,
}
_cache = {}


def placeholder(name):
    if name not in _cache and name in PLACEHOLDERS:
        _cache[name] = PLACEHOLDERS[name]()
    return _cache.get(name)
