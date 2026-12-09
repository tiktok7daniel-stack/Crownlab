"""Read the eight cards and Tower Troop from a Clash Royale shared deck link."""

import re
from urllib.parse import parse_qs, urlsplit


def parse_game_deck_link(link):
    """Return card IDs and the Tower Troop ID without opening the link."""
    url = urlsplit(link.strip())
    if url.scheme == "https" and url.netloc.lower() == "link.clashroyale.com":
        url = urlsplit(url.query)
    if (url.scheme, url.netloc.lower(), url.path, url.fragment) != ("clashroyale", "copydeck", "", ""):
        raise ValueError("Paste a Clash Royale Share Deck link.")

    fields = parse_qs(url.query, keep_blank_values=True)
    cards = fields.get("deck", [])
    tower = fields.get("tt", [])
    if len(cards) != 1 or not re.fullmatch(r"[1-9][0-9]{7}(?:;[1-9][0-9]{7}){7}", cards[0]):
        raise ValueError("The link must contain eight valid card IDs.")
    deck = tuple(int(card) for card in cards[0].split(";"))
    if len(set(deck)) != 8:
        raise ValueError("The link must contain eight distinct cards.")
    if len(tower) != 1 or not re.fullmatch(r"[1-9][0-9]{8}", tower[0]):
        raise ValueError("The link must include its Tower Troop. Share the deck from inside the game.")
    return deck, int(tower[0])


def compare_game_deck_link(link, deck, tower_troop_id):
    """Return independent match results for card membership and tower troop."""
    game_deck, game_tower = parse_game_deck_link(link)
    return set(game_deck) == set(deck), game_tower == tower_troop_id
