"""Turns a game into the arrays the DouZero ResNet models were trained on.

`z` has 40 rows of 54 features per candidate play:
    0      the candidate play
    1      cards left, one-hot (landlord, landlord_up, landlord_down)
    2-7    own hand, everyone else's cards, unplayed bottom cards, then the cards
           played so far by the landlord, landlord_up and landlord_down
    8-39   the last 32 turns, newest first and padded at the front with -1
`x` holds bidding and doubling features. This game has no equivalent, so they stay at
the constants the published agent uses.
"""

from collections import Counter
from collections.abc import Iterable, Sequence

import numpy as np

from landlords.game import Game
from landlords.rules import BLACK_JOKER, DECK, Play

HISTORY = 32
LANDLORD_X = [1, 0.5, 1, 1, 1, 1, 1, 5, -4, 1, 1, 1, 1, 1, 1]
PEASANT_X = [1, 0.2, 1, 1, 3.5, 1, 1, 5, 4, 1.035, 1, 0.15, 1, 2.5, 1.2]


def position(game: Game, seat: int) -> str:
    """The landlord_down peasant plays straight after the landlord; landlord_up, before."""
    return ("landlord", "landlord_down", "landlord_up")[(seat - game.landlord) % 3]


def card_vector(cards: Iterable[int]) -> np.ndarray:
    """54 features: four per rank from 3 up to 2, then one for each joker."""
    vector = np.zeros(54, dtype=np.float32)
    for card, count in Counter(cards).items():
        if card >= BLACK_JOKER:
            vector[52 + card - BLACK_JOKER] = 1
        else:
            start = 4 * (card - 3)
            vector[start : start + count] = 1
    return vector


def _cards_left(count: int, size: int) -> np.ndarray:
    vector = np.zeros(size, dtype=np.float32)
    if count:
        vector[count - 1] = 1
    return vector


def encode(
    game: Game, seat: int, options: Sequence[Play | None]
) -> tuple[np.ndarray, np.ndarray]:
    landlord = game.landlord
    down, up = (landlord + 1) % 3, (landlord + 2) % 3
    hand = game.hands[seat]
    played = {s: game.played_by(s) for s in range(3)}
    unseen = Counter(DECK) - Counter(hand) - Counter(sum(played.values(), []))
    bottom = Counter(game.bottom) - Counter(played[landlord])

    state = np.full((39, 54), -1, dtype=np.float32)
    state[0] = np.concatenate(
        [
            _cards_left(len(game.hands[landlord]), 20),
            _cards_left(len(game.hands[up]), 17),
            _cards_left(len(game.hands[down]), 17),
        ]
    )
    state[1] = card_vector(hand)
    state[2] = card_vector(unseen.elements())
    state[3] = card_vector(bottom.elements())
    state[4] = card_vector(played[landlord])
    state[5] = card_vector(played[up])
    state[6] = card_vector(played[down])
    recent = game.turns[-HISTORY:][::-1]
    for row, turn in enumerate(recent, start=39 - len(recent)):
        state[row] = card_vector(turn.play.cards if turn.play else ())

    z = np.empty((len(options), 40, 54), dtype=np.float32)
    z[:, 1:] = state
    for i, option in enumerate(options):
        z[i, 0] = card_vector(option.cards if option else ())
    x = np.array(LANDLORD_X if seat == landlord else PEASANT_X, dtype=np.float32)
    return z, np.tile(x, (len(options), 1))


def encode_bid(hand: Iterable[int]) -> np.ndarray:
    """A 4x15 grid (copies x rank), flattened."""
    grid = np.zeros((4, 15), dtype=np.float32)
    for card, count in Counter(hand).items():
        grid[:count, card - 3] = 1
    return grid.reshape(1, 60)
