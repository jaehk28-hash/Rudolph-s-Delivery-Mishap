"""보따리 화면의 COMPUTER 전구 간판. 5×7 도트 폰트와 켜진 글자·전구 계산."""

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


def lit_letters(mine, total):
    """켜진 글자 수. 선물 8개면 1개당 1글자. 다른 개수면 비율로 나누고 내림해서,
    전부 회수하기 전에는 단어가 완성되지 않는다."""
    if total <= 0:
        return 0
    return len(WORD) * max(0, min(mine, total)) // total


def lit_count(mine, total):
    """켜진 전구 수 = 앞에서부터 켜진 글자들의 전구 합."""
    letters = lit_letters(mine, total)
    return sum(row.count("#") for ch in WORD[:letters] for row in FONT[ch])
