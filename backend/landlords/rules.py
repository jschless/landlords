"""The rules of dou dizhu: what counts as a play, and which plays beat which.

This is the only rule engine in the project. Players' moves are checked against it
and robots choose from the plays it generates, so the two can never disagree.

Cards are plain ints: 3-10 are themselves, 11-14 are J Q K A, 15 is a 2, 16 is the
black joker and 17 is the red joker. Suits do not matter in this game.
"""

from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from enum import StrEnum
from itertools import combinations

ACE, TWO, BLACK_JOKER, RED_JOKER = 14, 15, 16, 17
DECK: tuple[int, ...] = tuple(list(range(3, 16)) * 4 + [BLACK_JOKER, RED_JOKER])
ROCKET = (BLACK_JOKER, RED_JOKER)


NAMES = {
    11: "a jack",
    12: "a queen",
    13: "a king",
    14: "an ace",
    16: "the black joker",
    17: "the red joker",
}


def card_name(card: int) -> str:
    if card == TWO:
        return "a 2"
    return NAMES.get(card) or ("an 8" if card == 8 else f"a {card}")


class Kind(StrEnum):
    SINGLE = "single"
    PAIR = "pair"
    TRIPLE = "triple"
    TRIPLE_SINGLE = "triple + single"
    TRIPLE_PAIR = "triple + pair"
    STRAIGHT = "straight"
    PAIR_STRAIGHT = "pair straight"
    AIRPLANE = "airplane"
    AIRPLANE_SINGLES = "airplane + singles"
    AIRPLANE_PAIRS = "airplane + pairs"
    FOUR_TWO_SINGLES = "four + two singles"
    FOUR_TWO_PAIRS = "four + two pairs"
    BOMB = "bomb"
    ROCKET = "rocket"


# Chains: kind -> (copies of each card, minimum length). They stop at the ace.
CHAINS = {
    Kind.STRAIGHT: (1, 5),
    Kind.PAIR_STRAIGHT: (2, 3),
    Kind.AIRPLANE: (3, 2),
}
SAME_RANK = {1: Kind.SINGLE, 2: Kind.PAIR, 3: Kind.TRIPLE, 4: Kind.BOMB}


@dataclass(frozen=True)
class Play:
    kind: Kind
    rank: int  # lowest card of the main group; this decides which play is higher
    length: int  # number of consecutive ranks (1 when it is not a chain)
    main: tuple[int, ...]
    kickers: tuple[int, ...] = ()

    @property
    def cards(self) -> list[int]:
        return sorted(self.main + self.kickers)

    @property
    def doubles_stakes(self) -> bool:
        return self.kind in (Kind.BOMB, Kind.ROCKET)

    def beats(self, other: "Play") -> bool:
        if other.kind == Kind.ROCKET:
            return False
        if self.kind == Kind.ROCKET:
            return True
        if self.kind == Kind.BOMB and other.kind != Kind.BOMB:
            return True
        return (self.kind, self.length) == (other.kind, other.length) and (
            self.rank > other.rank
        )

    def to_dict(self) -> dict:
        return {
            "kind": self.kind.value,
            "length": self.length,
            "main": list(self.main),
            "kickers": list(self.kickers),
        }


def _runs(ranks: Iterable[int], length: int) -> Iterator[range]:
    """Every run of `length` consecutive ranks, ignoring 2s and jokers."""
    available = set(ranks)
    for start in range(3, ACE - length + 2):
        run = range(start, start + length)
        if all(rank in available for rank in run):
            yield run


def _single_kickers(counts: Counter, excluded: set[int], n: int) -> set[tuple]:
    pool = [r for r, c in counts.items() if r not in excluded for _ in range(c)]
    return set(combinations(sorted(pool), n))


def _pair_kickers(counts: Counter, excluded: set[int], n: int) -> Iterator[tuple]:
    pool = sorted(r for r, c in counts.items() if r not in excluded and c >= 2)
    for ranks in combinations(pool, n):
        yield tuple(r for r in ranks for _ in range(2))


def all_plays(hand: Iterable[int]) -> list[Play]:
    """Every play that can be led from this hand."""
    counts = Counter(hand)
    plays = []

    for rank, count in counts.items():
        for copies in range(1, count + 1):
            plays.append(Play(SAME_RANK[copies], rank, 1, (rank,) * copies))
        if count >= 3:
            triple = (rank,) * 3
            for kicker in _single_kickers(counts, {rank}, 1):
                plays.append(Play(Kind.TRIPLE_SINGLE, rank, 1, triple, kicker))
            for kicker in _pair_kickers(counts, {rank}, 1):
                plays.append(Play(Kind.TRIPLE_PAIR, rank, 1, triple, kicker))
        if count == 4:
            four = (rank,) * 4
            for kicker in _single_kickers(counts, {rank}, 2):
                plays.append(Play(Kind.FOUR_TWO_SINGLES, rank, 1, four, kicker))
            for kicker in _pair_kickers(counts, {rank}, 2):
                plays.append(Play(Kind.FOUR_TWO_PAIRS, rank, 1, four, kicker))

    if all(counts[joker] for joker in ROCKET):
        plays.append(Play(Kind.ROCKET, BLACK_JOKER, 1, ROCKET))

    for kind, (copies, minimum) in CHAINS.items():
        ranks = [r for r, c in counts.items() if c >= copies]
        for length in range(minimum, ACE - 3 + 2):
            for run in _runs(ranks, length):
                main = tuple(r for r in run for _ in range(copies))
                plays.append(Play(kind, run[0], length, main))
                if kind != Kind.AIRPLANE:
                    continue
                for kicker in _single_kickers(counts, set(run), length):
                    plays.append(
                        Play(Kind.AIRPLANE_SINGLES, run[0], length, main, kicker)
                    )
                for kicker in _pair_kickers(counts, set(run), length):
                    plays.append(
                        Play(Kind.AIRPLANE_PAIRS, run[0], length, main, kicker)
                    )
    return plays


def legal_plays(hand: Iterable[int], to_beat: Play | None) -> list[Play]:
    """Plays available from this hand. Passing is not included."""
    plays = all_plays(hand)
    return plays if to_beat is None else [p for p in plays if p.beats(to_beat)]


def interpretations(cards: Iterable[int]) -> list[Play]:
    """Every way to read this exact set of cards as one play.

    Usually there is one. 333444555666 has two: an airplane of four, or an airplane
    of three carrying a spare triple.
    """
    cards = sorted(cards)
    if not cards or len(cards) > 20:
        return []
    return [play for play in all_plays(cards) if play.cards == cards]


def find_play(cards: Iterable[int], to_beat: Play | None) -> Play | None:
    """Read these cards as a legal play, or return None if there isn't one.

    Players just pick cards; working out which of them are kickers happens here.
    """
    options = interpretations(cards)
    if to_beat is not None:
        options = [play for play in options if play.beats(to_beat)]
    # Prefer the reading with the most cards in the main group.
    return max(options, key=lambda play: len(play.main), default=None)
