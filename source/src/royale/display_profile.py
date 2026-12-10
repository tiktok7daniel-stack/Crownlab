"""Required display settings for Crownlab's dedicated MuMu Setup.

Reference: user-supplied RoyaleMind setup_actions.py and setup_check.py.
The portrait display profile is not a certification of game/model compatibility.
"""
REQUIRED_DISPLAY = (1080, 1920, 270)


def display_matches(width, height, dpi):
    return all(type(x) is int for x in (width, height, dpi)) and (width, height, dpi) == REQUIRED_DISPLAY
