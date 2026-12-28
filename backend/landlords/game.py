"""State of one table: dealing, bidding, playing and scoring. No networking here."""

import random
from collections import Counter
from dataclasses import dataclass, field
from enum import StrEnum

from landlords.rules import DECK, Play, find_play

MAX_BID = 3


class IllegalAction(ValueError):
    """The player tried something the rules don't allow. The message is shown to them."""


class Phase(StrEnum):
    LOBBY = "lobby"
    BIDDING = "bidding"
    PLAYING = "playing"
    OVER = "over"


@dataclass
class Turn:
    seat: int
    play: Play | None  # None is a pass


@dataclass
class Game:
    """Seats are 0, 1 and 2, and play goes in that order."""

    rng: random.Random = field(default_factory=random.Random)
    phase: Phase = Phase.LOBBY
    hands: list[list[int]] = field(default_factory=lambda: [[], [], []])
    # Cards everyone has seen: the one flipped to choose the first bidder, then the
    # landlord's bottom cards. They stay visible until they are played.
    revealed: list[list[int]] = field(default_factory=lambda: [[], [], []])
    scores: list[int] = field(default_factory=lambda: [0, 0, 0])
    current: int = 0
    bottom: list[int] = field(default_factory=list)
    bids: dict[int, int] = field(default_factory=dict)
    landlord: int | None = None
    bid: int = 0
    bombs: int = 0
    turns: list[Turn] = field(default_factory=list)
    winner: int | None = None
    score_changes: list[int] = field(default_factory=lambda: [0, 0, 0])

    # --- dealing and bidding ---

    def deal(self, deck: list[int] | None = None, first: int | None = None) -> None:
        if deck is None:
            deck = list(DECK)
            self.rng.shuffle(deck)
        if Counter(deck) != Counter(DECK):
            raise ValueError("Not a full deck")
        self.hands = [sorted(deck[17 * i : 17 * (i + 1)]) for i in range(3)]
        self.bottom = sorted(deck[51:])
        self.current = self.rng.randrange(3) if first is None else first
        self.revealed = [[], [], []]
        self.revealed[self.current] = [self.rng.choice(self.hands[self.current])]
        self.phase = Phase.BIDDING
        self.bids = {}
        self.landlord = None
        self.bid = 0
        self.bombs = 0
        self.turns = []
        self.winner = None
        self.score_changes = [0, 0, 0]

    def place_bid(self, seat: int, bid: int) -> None:
        """Bid 1-3, or 0 to pass. If everyone passes, `needs_redeal` becomes true."""
        self._check_turn(seat, Phase.BIDDING)
        if bid != 0 and not self.bid < bid <= MAX_BID:
            raise IllegalAction(f"Bid between {self.bid + 1} and {MAX_BID}, or pass.")
        self.bids[seat] = bid
        self.bid = max(self.bid, bid)
        if self.bid == MAX_BID or len(self.bids) == 3:
            if self.bid:
                self._make_landlord(max(self.bids, key=self.bids.__getitem__))
        else:
            self.current = (seat + 1) % 3

    @property
    def needs_redeal(self) -> bool:
        return self.phase == Phase.BIDDING and len(self.bids) == 3

    def _make_landlord(self, seat: int) -> None:
        self.landlord = self.current = seat
        self.hands[seat] = sorted(self.hands[seat] + self.bottom)
        self.revealed[seat] = sorted(self.revealed[seat] + self.bottom)
        self.phase = Phase.PLAYING

    # --- playing ---

    @property
    def to_beat(self) -> Play | None:
        """The play on the table, or None if the current player leads."""
        for turn in self.turns[-2:][::-1]:
            if turn.play:
                return turn.play
        return None

    def play(self, seat: int, cards: list[int]) -> Play | None:
        """Play these cards, or pass if there are none."""
        self._check_turn(seat, Phase.PLAYING)
        if not cards:
            if self.to_beat is None:
                raise IllegalAction("You're leading, so you can't pass.")
            self._finish_turn(Turn(seat, None))
            return None

        if Counter(cards) - Counter(self.hands[seat]):
            raise IllegalAction("You don't have those cards.")
        play = find_play(cards, self.to_beat)
        if play is None:
            if find_play(cards, None) is None:
                raise IllegalAction("Those cards don't make a valid play.")
            beat = self.to_beat
            size = f" of {beat.length}" if beat.length > 1 else ""
            raise IllegalAction(f"That doesn't beat the {beat.kind}{size}.")

        for card in cards:
            self.hands[seat].remove(card)
            if card in self.revealed[seat]:
                self.revealed[seat].remove(card)
        self.bombs += play.doubles_stakes
        self._finish_turn(Turn(seat, play))
        return play

    def _finish_turn(self, turn: Turn) -> None:
        self.turns.append(turn)
        if self.hands[turn.seat]:
            self.current = (turn.seat + 1) % 3
        else:
            self._finish_game(turn.seat)

    def _check_turn(self, seat: int, phase: Phase) -> None:
        if self.phase != phase or self.needs_redeal:
            raise IllegalAction("You can't do that right now.")
        if seat != self.current:
            raise IllegalAction("It isn't your turn.")

    # --- scoring ---

    @property
    def stakes(self) -> int:
        """What each peasant wins or loses."""
        return self.bid * 2**self.bombs

    def _finish_game(self, winner: int) -> None:
        """The peasants win and lose together, each against the landlord."""
        self.phase = Phase.OVER
        self.winner = winner
        peasant = -self.stakes if winner == self.landlord else self.stakes
        self.score_changes = [
            -2 * peasant if seat == self.landlord else peasant for seat in range(3)
        ]
        self.scores = [
            a + b for a, b in zip(self.scores, self.score_changes, strict=False)
        ]

    # --- history ---

    @property
    def rounds(self) -> list[list[Turn]]:
        """Turns grouped into rounds. A round ends when two players pass in a row."""
        rounds: list[list[Turn]] = [[]]
        for turn in self.turns:
            rounds[-1].append(turn)
            if len(rounds[-1]) >= 3 and not any(t.play for t in rounds[-1][-2:]):
                rounds.append([])
        return rounds

    def played_by(self, seat: int) -> list[int]:
        return [
            c for t in self.turns if t.seat == seat and t.play for c in t.play.cards
        ]
