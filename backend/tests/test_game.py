import random

import pytest

from landlords.game import Game, IllegalAction, Phase
from landlords.rules import DECK


def playing(*hands, landlord=0, bid=3):
    """A game past the bidding, where each player has the given cards."""
    return Game(
        phase=Phase.PLAYING,
        hands=[sorted(h) for h in hands],
        landlord=landlord,
        current=landlord,
        bid=bid,
    )


@pytest.fixture
def dealt():
    game = Game(rng=random.Random(1))
    game.deal(first=0)
    return game


def test_deal_uses_the_whole_deck(dealt):
    assert [len(h) for h in dealt.hands] == [17, 17, 17]
    assert sorted(sum(dealt.hands, dealt.bottom)) == sorted(DECK)


def test_first_bidder_flips_a_card(dealt):
    [flipped] = dealt.revealed[0]
    assert flipped in dealt.hands[0]
    assert dealt.revealed[1:] == [[], []]


def test_revealed_cards_stay_visible_until_played():
    game = playing([5, 5, 7, 9], [4], [6])
    game.revealed[0] = [5, 9]
    game.play(0, [5, 5])
    assert game.revealed[0] == [9]


def test_landlord_shows_the_bottom_cards(dealt):
    flipped = dealt.revealed[0]
    dealt.place_bid(0, 0)
    dealt.place_bid(1, 3)
    assert dealt.revealed == [flipped, dealt.bottom, []]
    dealt.deal(first=2)
    assert [len(cards) for cards in dealt.revealed] == [0, 0, 1]


def test_highest_bidder_becomes_landlord(dealt):
    dealt.place_bid(0, 1)
    dealt.place_bid(1, 2)
    dealt.place_bid(2, 0)
    assert (dealt.landlord, dealt.bid, dealt.current) == (1, 2, 1)
    assert len(dealt.hands[1]) == 20


def test_bidding_three_ends_the_auction(dealt):
    dealt.place_bid(0, 3)
    assert dealt.phase == Phase.PLAYING


@pytest.mark.parametrize("bid", [-1, 1, 2, 4, 1000])
def test_bids_must_go_up_and_stop_at_three(dealt, bid):
    dealt.place_bid(0, 2)
    with pytest.raises(IllegalAction):
        dealt.place_bid(1, bid)
    assert dealt.current == 1


def test_redeal_when_everyone_passes(dealt):
    for seat in range(3):
        dealt.place_bid(seat, 0)
    assert dealt.needs_redeal
    with pytest.raises(IllegalAction):
        dealt.place_bid(2, 1)
    dealt.deal()
    assert not dealt.needs_redeal


def test_illegal_plays_change_nothing():
    game = playing([3, 5, 5], [4, 4], [6, 9])
    for cards in ([], [6], [3, 5], [5, 5, 5]):
        with pytest.raises(IllegalAction):
            game.play(0, cards)
    with pytest.raises(IllegalAction):
        game.play(1, [4])
    game.play(0, [5])
    with pytest.raises(IllegalAction, match="doesn't beat"):
        game.play(1, [4])
    assert game.hands == [[3, 5], [4, 4], [6, 9]]
    assert game.current == 1


def test_two_passes_end_the_round():
    game = playing([3, 5], [4], [6])
    game.play(0, [5])
    game.play(1, [])
    assert game.to_beat.rank == 5
    game.play(2, [])
    assert game.to_beat is None
    assert [len(r) for r in game.rounds] == [3, 0]
    game.play(0, [3])
    assert game.winner == 0


def test_peasants_win_together():
    game = playing([3, 9], [4], [5, 6], bid=2)
    game.play(0, [3])
    game.play(1, [4])
    assert game.phase == Phase.OVER
    assert game.score_changes == [-4, 2, 2]


def test_landlord_wins_double():
    game = playing([4], [3], [5], landlord=2, bid=1)
    game.play(2, [5])
    assert game.score_changes == [-1, -1, 2]


def test_bombs_double_the_stakes_until_the_next_deal():
    game = playing([3] * 4 + [16, 17, 5], [4], [6])
    game.play(0, [3] * 4)
    game.play(1, [])
    game.play(2, [])
    game.play(0, [16, 17])
    game.play(1, [])
    game.play(2, [])
    game.play(0, [5])
    assert game.score_changes == [24, -12, -12]
    game.deal()
    assert (game.bombs, game.turns, game.landlord) == (0, [], None)
    assert game.scores == [24, -12, -12]
