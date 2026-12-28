import random

import numpy as np
import pytest

from landlords.ai import policy
from landlords.ai.encoding import card_vector, encode, encode_bid, position
from landlords.game import Game, Phase, Turn
from landlords.rules import find_play


def game_with(hands, landlord=0, current=0, turns=(), **kwargs):
    return Game(
        phase=Phase.PLAYING,
        hands=hands,
        landlord=landlord,
        current=current,
        bid=3,
        turns=[Turn(s, find_play(c, None)) for s, c in turns],
        **kwargs,
    )


@pytest.mark.parametrize("landlord", [0, 1, 2])
def test_position_follows_turn_order(landlord):
    game = game_with([[3], [3], [3]], landlord=landlord)
    assert position(game, landlord) == "landlord"
    assert position(game, (landlord + 1) % 3) == "landlord_down"
    assert position(game, (landlord + 2) % 3) == "landlord_up"


def test_card_vector():
    vector = card_vector([3, 3, 15, 17])
    assert np.flatnonzero(vector).tolist() == [0, 1, 48, 53]


def test_encoding_layout():
    turns = [(1, [7]), (2, [9]), (0, [])]
    game = game_with([[4], [5, 5], [6, 6, 6]], 1, 1, turns, bottom=[7, 8, 8])
    option = find_play([5, 5], None)
    z, x = encode(game, 1, [option, None])
    assert z.shape == (2, 40, 54)
    assert x.shape == (2, 15)
    row = z[0]
    assert (row[0] == card_vector([5, 5])).all()
    assert not z[1, 0].any()
    # Landlord (seat 1) has 2 cards, landlord_up (seat 0) 1, landlord_down (seat 2) 3.
    assert np.flatnonzero(row[1]).tolist() == [1, 20 + 0, 37 + 2]
    assert (row[2] == card_vector([5, 5])).all()
    assert (row[4] == card_vector([8, 8])).all()  # the bottom 7 has been played
    assert (row[5] == card_vector([7])).all()
    assert not row[6].any()
    assert (row[7] == card_vector([9])).all()
    assert (row[8:37] == -1).all()
    assert not row[37].any()  # newest first: the pass, then 9, then 7
    assert (row[38] == card_vector([9])).all()
    assert (row[39] == card_vector([7])).all()


def test_encoding_never_uses_who_holds_which_hidden_card():
    a = game_with([[3, 4], [5, 6], [7, 8]])
    b = game_with([[3, 4], [7, 6], [5, 8]])
    assert (encode(a, 0, [None])[0] == encode(b, 0, [None])[0]).all()


def test_robots_can_finish_games():
    rng = random.Random(3)
    for _ in range(5):
        game = Game(rng=rng)
        game.deal()
        while game.phase != Phase.OVER:
            if game.needs_redeal:
                game.deal()
            elif game.phase == Phase.BIDDING:
                game.place_bid(game.current, policy.choose_bid(game))
            else:
                best = policy.rank_plays(game)[0]
                game.play(game.current, best.cards if best else [])


def test_takes_an_immediate_win():
    game = game_with([[9, 9], [3] * 5, [4] * 5], turns=[(1, [8, 8]), (2, [])])
    assert policy.rank_plays(game)[0].cards == [9, 9]


def test_bids_on_strong_hands_only():
    game = Game()
    game.deal(first=0)
    game.hands[0] = [3, 4, 5, 6, 7, 8, 9, 14, 14, 14, 15, 15, 15, 15, 13, 16, 17]
    assert policy.choose_bid(game) == 3
    game.hands[0] = [3, 3, 4, 4, 5, 6, 6, 7, 8, 8, 9, 10, 10, 11, 12, 12, 13]
    assert policy.choose_bid(game) == 0
    assert encode_bid([3, 3]).sum() == 2
