"""보따리 화면의 COMPUTER 전구 간판. 5×7 도트 폰트와 켜진 전구 수 계산."""

WORD = "COMPUTER"

FONT = {
    "C": (".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
}

CELL = 10      # 전구 간격 (SVG 좌표)
ADVANCE = 6    # 글자 폭 5칸 + 간격 1칸


def _bulbs():
    """켜지는 순서대로의 전구 좌표: 글자 순서 → 글자 안에서 위→아래, 왼쪽→오른쪽."""
    out = []
    for i, ch in enumerate(WORD):
        for row, line in enumerate(FONT[ch]):
            for col, dot in enumerate(line):
                if dot == "#":
                    out.append(((i * ADVANCE + col) * CELL + CELL // 2, row * CELL + CELL // 2))
    return tuple(out)


BULBS = _bulbs()
WIDTH = (len(WORD) * ADVANCE - 1) * CELL
HEIGHT = 7 * CELL


def lit_count(mine, total):
    """전체 전구 수 × mine / total 을 반올림 (0.5 는 올림)."""
    if total <= 0:
        return 0
    mine = max(0, min(mine, total))
    return (2 * len(BULBS) * mine + total) // (2 * total)
