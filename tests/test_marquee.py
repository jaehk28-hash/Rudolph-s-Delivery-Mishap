import re

import pytest

import marquee
from helpers import solve_and_claim

N = len(marquee.BULBS)


def bulbs_of(letters):
    return sum("".join(marquee.FONT[ch]).count("#") for ch in letters)


@pytest.mark.parametrize("mine", range(9))
def test_one_gift_lights_one_letter(mine):
    assert marquee.lit_letters(mine, 8) == mine
    assert marquee.lit_count(mine, 8) == bulbs_of("COMPUTER"[:mine])


@pytest.mark.parametrize("mine,letters", [(0, 0), (1, 0), (15, 4), (29, 7), (30, 8)])
def test_other_totals_use_ratio(mine, letters):
    assert marquee.lit_letters(mine, 30) == letters
    assert marquee.lit_count(mine, 30) == bulbs_of("COMPUTER"[:letters])


def test_font_and_bounds():
    assert all(len(rows) == 7 and all(len(r) == 5 for r in rows) for rows in marquee.FONT.values())
    assert set(marquee.WORD) == set(marquee.FONT) and len(set(marquee.BULBS)) == N
    assert marquee.lit_count(0, 30) == 0 and marquee.lit_count(30, 30) == N
    assert marquee.lit_count(-1, 8) == 0 and marquee.lit_count(9, 8) == N


def lit_bulbs(page):
    on = page.split('<g class="bulbs-on">')[1].split("</g>")[0]
    return on.count("<circle"), on.count(" recent")


def test_bundle_lights_bulbs_per_claim(user, tokens):
    page = user.get("/bundle").get_data(as_text=True)
    assert lit_bulbs(page) == (0, 0) and len(re.findall("<circle cx=", page.split('class="marquee')[1].split("</svg>")[0])) == N
    for n in range(1, 9):
        solve_and_claim(user, n, tokens[n])
        page = user.get("/bundle").get_data(as_text=True)
        now, before = marquee.lit_count(n, 8), marquee.lit_count(n - 1, 8)
        assert lit_bulbs(page) == (now, now - before), n
        assert ('class="marquee complete"' in page) == (n == 8)


def test_bundle_requires_login(client):
    assert client.get("/bundle").headers["Location"] == "/login"
