from clashai.katacr_hud import merge


def test_overlapping_health_bars_keep_one_same_team_measurement():
    closest = ("bar", 1, .9, [20, 10, 70, 30])
    duplicate = ("bar", 1, .8, [22, 10, 70, 30])
    other = ("bar", 0, .7, [80, 10, 130, 30])
    assert merge([other, duplicate, closest]) == [closest, other]


def test_conflicting_team_marks_clock_visible_without_assigning_a_deployment():
    ally_clock = ("clock", 0, .9, [20, 10, 70, 70])
    enemy_clock = ("clock", 1, .8, [22, 10, 70, 70])
    ally_bar = ("bar", 0, .9, [20, 90, 70, 110])
    enemy_bar = ("bar", 1, .8, [22, 90, 70, 110])
    assert merge([ally_clock, enemy_clock, ally_bar, enemy_bar]) == [
        ("clock-unknown", *ally_clock[1:]),
    ]
