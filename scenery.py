"""전체 배경: 눈 덮인 산골 마을 일러스트(인라인 SVG). 색은 style.css 의 :root 변수(sc-* 클래스)로만 칠한다.

화면 폭에 따라 두 구성(wide/narrow)을 CSS 로 바꿔 보여준다. 전구는 별도 SVG 층 두 장에 그려
층 전체의 투명도만 천천히 바꾼다. 하늘 그라데이션은 CSS.
"""
from functools import lru_cache

from markupsafe import Markup

BULB_PATTERN = ("gold", "gold", "gold", "red", "gold", "gold", "gold", "green")


def _n(v):
    return str(round(v))  # 이 크기에서는 정수 좌표로 충분하다


def _pts(points):
    return " ".join(f"{_n(x)},{_n(y)}" for x, y in points)


def _poly(cls, points):
    return f'<polygon class="{cls}" points="{_pts(points)}"/>'


def _rect(cls, x, y, w, h):
    return f'<rect class="{cls}" x="{_n(x)}" y="{_n(y)}" width="{_n(w)}" height="{_n(h)}"/>'


def _lerp(a, b, t):
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _line(a, b, step):
    """a-b 사이에 step 간격으로 전구 위치."""
    count = max(2, int(((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** .5 // step))
    return [_lerp(a, b, i / count) for i in range(count + 1)]


def _mountains(cls, ridge, bottom, cap):
    """ridge: 골짜기와 봉우리가 번갈아 나오는 점 목록. 홀수 번째가 봉우리."""
    out = [_poly(cls, ridge + [(ridge[-1][0], bottom), (ridge[0][0], bottom)])]
    for i in range(1, len(ridge) - 1, 2):
        peak = ridge[i]
        left, right = _lerp(peak, ridge[i - 1], cap), _lerp(peak, ridge[i + 1], cap)
        dip = (right[0] - left[0]) / 4
        low = max(left[1], right[1])
        edge = [(right[0] - dip, right[1] - 9), (peak[0] + 3, low + 3), (peak[0] - dip * .7, left[1] - 8)]
        out.append(_poly("sc-cap", [left, peak, right] + edge))
    return "".join(out)


def _fir(x, base, h):
    w = h * .56
    out = [_rect("sc-trunk", x - h * .04, base - h * .14, h * .08, h * .16)]
    for top, bot, half in ((.44, .1, .5), (.72, .36, .4), (1.0, .64, .29)):
        ty, by, hw = base - h * top, base - h * bot, w * half
        out.append(_poly("sc-fir", [(x, ty), (x + hw, by), (x - hw, by)]))
        mid = _lerp((x, ty), (x + hw, by), .52), _lerp((x, ty), (x - hw, by), .52)
        out.append(_poly("sc-snow", [(x, ty), mid[0], (x + hw * .18, mid[0][1] - h * .035),
                                     (x - hw * .1, mid[0][1] + h * .02), (x - hw * .3, mid[0][1] - h * .03), mid[1]]))
    return "".join(out)


def _gift(x, base, s, color):
    return (_rect(f"sc-gift-{color}", x, base - s, s * 1.15, s)
            + _rect("sc-ribbon", x + s * .48, base - s, s * .19, s)
            + _rect("sc-ribbon", x, base - s * .64, s * 1.15, s * .17)
            + _poly("sc-ribbon", [(x + s * .57, base - s), (x + s * .2, base - s * 1.34), (x + s * .52, base - s * 1.3)])
            + _poly("sc-ribbon", [(x + s * .57, base - s), (x + s * .96, base - s * 1.34), (x + s * .64, base - s * 1.3)]))


def _window(x, y, w, h):
    return (f'<ellipse class="sc-halo" cx="{_n(x + w / 2)}" cy="{_n(y + h / 2)}" rx="{_n(w * 1.15)}" ry="{_n(h)}"/>'
            + _rect("sc-window", x, y, w, h)
            + f'<path class="sc-frame" d="M{_n(x + w / 2)} {_n(y)}v{_n(h)}M{_n(x)} {_n(y + h / 2)}h{_n(w)}"/>'
            + _rect("sc-snow", x - 2, y + h, w + 4, 3))


def _cabin(x, base, w, h, roof, bulbs):
    eave, cx, over = base - h, x + w / 2, w * .13
    peak = eave - roof
    left, right, top = (x - over, eave + 5), (x + w + over, eave + 5), (cx, peak)
    chim = x + w * .72
    chim_top = peak + roof * .08
    out = [
        f'<ellipse class="sc-shade" cx="{_n(cx)}" cy="{_n(base + 2)}" rx="{_n(w * .78)}" ry="{_n(h * .12)}"/>',
        _rect("sc-wall-dark", chim, chim_top, w * .1, roof * .6),
        _rect("sc-snow", chim - 3, chim_top - 5, w * .1 + 6, 7),
        _rect("sc-wall", x, eave, w, h),
        _poly("sc-wall", [(x, eave + 1), (cx, peak + 6), (x + w, eave + 1)]),
        '<path class="sc-plank" d="' + "".join(f"M{_n(x)} {_n(eave + h * t)}h{_n(w)}" for t in (.25, .5, .75)) + '"/>',
        _poly("sc-wall-dark", [(left[0], left[1] + 4), (cx, peak + 2), (right[0], right[1] + 4),
                               (right[0] - 7, right[1] + 7), (cx, peak + 15), (left[0] + 7, left[1] + 7)]),
    ]
    # 지붕 위 두꺼운 눈: 위는 곧게, 아래 가장자리는 둥글게 처지게
    d = (f"M{_n(left[0] - 5)} {_n(left[1])}Q{_n(x + w * .18)} {_n(eave - roof * .55)} {_n(cx)} {_n(peak - 11)}"
         f"Q{_n(x + w * .82)} {_n(eave - roof * .55)} {_n(right[0] + 5)} {_n(right[1])}")
    for a, b in ((right, top), (top, left)):
        for i in range(3):
            p, q = _lerp(a, b, i / 3), _lerp(a, b, (i + 1) / 3)
            mx, my = _lerp(p, q, .5)
            d += f"Q{_n(mx)} {_n(my + 15)} {_n(q[0])} {_n(q[1] + 4)}"
    out.append(f'<path class="sc-snow" d="{d}Z"/>')
    win_w, win_h = w * .22, h * .38
    out.append(_window(x + w * .1, eave + h * .3, win_w, win_h))
    out.append(_window(x + w * .68, eave + h * .3, win_w, win_h))
    out.append(_rect("sc-wall-dark", cx - w * .09, base - h * .62, w * .18, h * .62))
    out.append(_rect("sc-window", cx - w * .035, base - h * .52, w * .07, h * .12))
    if roof > 40:
        out.append(_window(cx - w * .07, eave - roof * .36, w * .14, roof * .22))
    out.append(f'<ellipse class="sc-snow" cx="{_n(cx)}" cy="{_n(base + 3)}" rx="{_n(w * .64)}" ry="6"/>')
    bulbs += _line((left[0], left[1] + 13), (cx, peak + 20), 15) + _line((cx, peak + 20), (right[0], right[1] + 13), 15)[1:]
    bulbs += _line((x + 5, eave + h * .17), (x + w - 5, eave + h * .17), 17)
    return "".join(out)


def _tree(cx, base, h, bulbs):
    out = [_rect("sc-trunk", cx - h * .05, base - h * .12, h * .1, h * .13)]
    for top, bot, half in ((.46, .08, .34), (.64, .28, .28), (.82, .48, .22), (1.0, .68, .15)):
        ty, by, hw = base - h * top, base - h * bot, h * half
        out.append(_poly("sc-pine", [(cx, ty), (cx + hw, by), (cx - hw, by)]))
        out.append(f'<path class="sc-drift" d="M{_n(cx - hw)} {_n(by)}Q{_n(cx - hw * .5)} {_n(by - 9)} {_n(cx)} {_n(by - 2)}'
                   f'T{_n(cx + hw)} {_n(by)}"/>')
        bulbs += _line((cx - hw * .72, by - h * .07), (cx + hw * .45, by - h * .17), 13)
    sy, r = base - h - 4, h * .075
    star = [(0, -1), (.27, -.31), (1, -.31), (.42, .12), (.62, .81), (0, .4), (-.62, .81), (-.42, .12), (-1, -.31), (-.27, -.31)]
    out.append(f'<circle class="sc-halo" cx="{_n(cx)}" cy="{_n(sy)}" r="{_n(r * 2.1)}"/>')
    out.append(_poly("sc-star", [(cx + px * r, sy + py * r) for px, py in star]))
    return "".join(out)


def _lights(bulbs, group):
    """같은 색 전구를 path 하나로: 길이 0 선분 + 둥근 선 끝."""
    out = []
    for color in ("gold", "red", "green"):
        d = "".join(f"M{_n(x)} {_n(y)}h0" for i, (x, y) in enumerate(bulbs)
                    if i % 2 == group and BULB_PATTERN[(i // 2) % len(BULB_PATTERN)] == color)
        if d:
            out.append(f'<path class="sc-glow sc-{color}" d="{d}"/><path class="sc-bulb sc-{color}" d="{d}"/>')
    return "".join(out)


def _svg(cls, size, body):
    return f'<svg class="{cls}" viewBox="0 0 {size[0]} {size[1]}" preserveAspectRatio="xMidYMax slice">{body}</svg>'


def _village(name, size, far, mid, near, firs, cabins, tree, gifts):
    width, height = size
    bulbs = []
    body = [_mountains("sc-far", far, height, .36), _mountains("sc-mid", mid, height, .26),
            _mountains("sc-near", near, height, .2),
            f'<path class="sc-hill" d="M0 {height - 190}Q{width * .25:.0f} {height - 245} {width * .5:.0f} {height - 180}'
            f'T{width} {height - 200}V{height}H0Z"/>']
    body += [_fir(*f) for f in firs[0]]
    body += [_cabin(*c, bulbs) for c in cabins[0]]
    body.append(f'<path class="sc-ground" d="M0 {height - 105}Q{width * .3:.0f} {height - 150} {width * .55:.0f} {height - 100}'
                f'T{width} {height - 118}V{height}H0Z"/>')
    body.append(_tree(*tree, bulbs))
    body += [_cabin(*c, bulbs) for c in cabins[1]]
    body += [_fir(*f) for f in firs[1]]
    body += [_gift(*g) for g in gifts]
    body.append(f'<path class="sc-snow" d="M0 {height - 30}Q{width * .25:.0f} {height - 62} {width * .5:.0f} {height - 26}'
                f'T{width} {height - 40}V{height}H0Z"/>')
    return (f'<div class="village village-{name}">' + _svg("v-base", size, "".join(body))
            + _svg("v-lights a", size, _lights(bulbs, 0)) + _svg("v-lights b", size, _lights(bulbs, 1)) + "</div>")


def _wide():
    """데스크톱. 가운데는 카드가 덮으므로 오두막은 양옆에 크게 둔다."""
    return _village(
        "wide", (1440, 560),
        far=[(0, 250), (150, 70), (290, 230), (430, 105), (580, 245), (760, 90), (920, 240), (1100, 60), (1260, 215), (1360, 125), (1440, 200)],
        mid=[(0, 300), (80, 200), (230, 320), (380, 190), (560, 330), (730, 235), (900, 320), (1010, 205), (1170, 315), (1320, 170), (1440, 285)],
        near=[(0, 330), (170, 272), (330, 385), (500, 300), (700, 400), (880, 288), (1040, 390), (1230, 275), (1440, 370)],
        firs=([(35, 410, 110), (318, 385, 86), (352, 398, 62), (520, 392, 72), (905, 388, 80), (940, 400, 56), (1105, 392, 94), (1408, 405, 118)],
              [(14, 535, 150), (292, 520, 105), (480, 505, 84), (962, 508, 90), (1150, 525, 120), (1430, 540, 140)]),
        cabins=([(205, 405, 84, 48, 36), (400, 408, 76, 44, 32), (555, 420, 66, 40, 28), (830, 418, 70, 42, 30), (990, 405, 86, 50, 36), (1255, 398, 74, 44, 32)],
                [(68, 505, 150, 88, 72), (335, 485, 108, 66, 50), (1015, 488, 116, 70, 54), (1225, 508, 158, 96, 76)]),
        tree=(720, 490, 235),
        gifts=[(245, 522, 22, "red"), (276, 530, 16, "green"), (662, 508, 20, "green"), (762, 514, 24, "red"), (798, 505, 15, "gold"),
               (1190, 530, 18, "gold")],
    )


def _narrow():
    """모바일: 오두막 수를 줄인 단순한 구성."""
    return _village(
        "narrow", (390, 440),
        far=[(0, 190), (80, 50), (175, 180), (285, 70), (390, 175)],
        mid=[(0, 230), (130, 140), (240, 250), (345, 150), (390, 205)],
        near=[(0, 235), (55, 198), (160, 290), (290, 215), (390, 280)],
        firs=([(22, 292, 72), (150, 272, 52), (250, 276, 62), (374, 296, 80)], [(8, 415, 96), (384, 420, 104)]),
        cabins=([(78, 292, 56, 34, 25)], [(30, 385, 104, 62, 48), (270, 390, 96, 58, 44)]),
        tree=(200, 394, 158),
        gifts=[(150, 404, 18, "red"), (228, 408, 15, "green"), (250, 400, 11, "gold")],
    )


@lru_cache(maxsize=1)
def village():
    return Markup(_wide() + _narrow())
