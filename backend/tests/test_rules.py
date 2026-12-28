import random
from collections import Counter
from itertools import combinations

import pytest

from landlords.rules import DECK, Kind, all_plays, find_play, interpretations

ROCKET = [16, 17]


@pytest.mark.parametrize(
    ("cards", "kind", "length"),
    [
        ([3], Kind.SINGLE, 1),
        ([17], Kind.SINGLE, 1),
        ([15, 15], Kind.PAIR, 1),
        ([4] * 3, Kind.TRIPLE, 1),
        ([4] * 3 + [15], Kind.TRIPLE_SINGLE, 1),
        ([4] * 3 + [9] * 2, Kind.TRIPLE_PAIR, 1),
        ([10, 11, 12, 13, 14], Kind.STRAIGHT, 5),
        (list(range(3, 15)), Kind.STRAIGHT, 12),
        ([3, 3, 4, 4, 5, 5], Kind.PAIR_STRAIGHT, 3),
        ([3] * 3 + [4] * 3, Kind.AIRPLANE, 2),
        ([3] * 3 + [4] * 3 + [8, 9], Kind.AIRPLANE_SINGLES, 2),
        ([3] * 3 + [4] * 3 + [5, 5], Kind.AIRPLANE_SINGLES, 2),
        ([3] * 3 + [4] * 3 + [8, 8, 9, 9], Kind.AIRPLANE_PAIRS, 2),
        ([4] * 4 + [5, 6], Kind.FOUR_TWO_SINGLES, 1),
        ([4] * 4 + [5, 5], Kind.FOUR_TWO_SINGLES, 1),
        ([4] * 4 + [5, 5, 6, 6], Kind.FOUR_TWO_PAIRS, 1),
        ([15] * 4, Kind.BOMB, 1),
        (ROCKET, Kind.ROCKET, 1),
    ],
)
def test_valid_plays(cards, kind, length):
    random.shuffle(cards)
    play = find_play(cards, None)
    assert (play.kind, play.length) == (kind, length)
    assert play.cards == sorted(cards)


@pytest.mark.parametrize(
    "cards",
    [
        [],
        [3, 4],
        [3, 4, 5, 6],
        [3, 3, 4, 4],
        [11, 12, 13, 14, 15],  # a 2 can't end a straight
        [13, 14, 15, 16, 17],
        [13, 13, 14, 14, 15, 15],
        [14] * 3 + [15] * 3,
        [3] * 3 + [5] * 3,
        [3] * 4 + [4] * 4,  # two bombs are not one bomb
        [4] * 4 + [5],
        [3] * 3 + [4, 5],
        [15, 16, 17],
    ],
)
def test_invalid_plays(cards):
    assert find_play(cards, None) is None


def beats(cards, other):
    return find_play(cards, find_play(other, None)) is not None


def test_ordering():
    assert beats([4], [3])
    assert not beats([3], [4])
    assert not beats([4], [4])
    assert beats([15], [14])
    assert beats([17], [16])
    assert not beats([4, 4], [3])
    assert not beats([4, 5, 6, 7, 8, 9], [3, 4, 5, 6, 7])


def test_kickers_do_not_affect_ordering():
    assert beats([5] * 3 + [3], [4] * 3 + [15])
    assert not beats([5] * 3 + [3, 3], [4] * 3 + [6])


def test_bombs():
    assert beats([3] * 4, [15])
    assert beats([9] * 4, [3] * 4)
    assert not beats([3] * 4, [9] * 4)
    assert not beats([15] * 4, ROCKET)
    assert beats(ROCKET, [15] * 4)
    # Four of a kind with kickers is an ordinary play, not a bomb.
    assert beats([3] * 4, [9] * 4 + [5, 6])
    assert not beats([9] * 4 + [5, 6], [3] * 4)


def test_ambiguous_cards_are_read_whichever_way_is_legal():
    cards = [3] * 3 + [4] * 3 + [5] * 3 + [6] * 3
    assert find_play(cards, None).kind == Kind.AIRPLANE
    lower = find_play([3] * 3 + [4] * 3 + [5] * 3 + [9, 10, 11], None)
    play = find_play([4] * 3 + [5] * 3 + [6] * 3 + [3] * 3, lower)
    assert (play.kind, play.rank) == (Kind.AIRPLANE_SINGLES, 4)


def test_generated_plays_match_brute_force():
    """The generator finds every playable subset of a hand, and nothing else."""
    rng = random.Random(1)
    for _ in range(15):
        # A narrow range of ranks makes for plenty of combinations.
        hand = sorted(rng.sample([c for c in DECK if c < 7 or c > 14], 11))
        generated = {tuple(play.cards) for play in all_plays(hand)}
        subsets = {s for n in range(1, 12) for s in combinations(hand, n)}
        assert generated == {s for s in subsets if interpretations(s)}


def test_generated_plays_are_unique_and_come_from_the_hand():
    rng = random.Random(2)
    for _ in range(50):
        hand = rng.sample(DECK, 20)
        plays = all_plays(hand)
        assert len(plays) == len(set(plays))
        assert not any(Counter(p.cards) - Counter(hand) for p in plays)
