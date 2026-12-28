"""A table: who is sitting at it, their connections, and the loop that runs the game.

`run()` is the only thing that moves the game along on its own. Player messages are
applied as they arrive in `handle()`, which then wakes the loop. Sending never waits
for a client, so one bad connection can't hold up the others.
"""

import asyncio
import copy
import logging
import random
import secrets
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TypeVar

from landlords.ai import policy
from landlords.game import Game, IllegalAction, Phase
from landlords.protocol import (
    AddRobots,
    Bid,
    ClientMessage,
    CloseCode,
    NextGame,
    PlayCards,
    Resume,
)
from landlords.rules import Play, card_name

logger = logging.getLogger(__name__)

T = TypeVar("T")

HINTS = 5
ROBOT_NAMES = ["Robot Ana", "Robot Bo", "Robot Cy"]
OUTBOX_LIMIT = 100


@dataclass(frozen=True)
class Timing:
    """All in seconds."""

    turn: float = 45
    reconnect_grace: float = 15  # turn length for someone who has dropped out
    robot_delay: tuple[float, float] = (0.8, 2.0)
    next_game: float = 30  # wait for the others once somebody is ready
    redeal: float = 2


class RoomFull(Exception):
    pass


class Connection:
    """Queues outgoing messages so that senders never wait on the network."""

    def __init__(self, send: Callable[[dict], Awaitable[None]]):
        self._send = send
        self._queue: asyncio.Queue[dict] = asyncio.Queue(OUTBOX_LIMIT)
        self.closed = asyncio.Event()
        self.close_code = CloseCode.TRY_AGAIN

    def close(self, code: CloseCode) -> None:
        self.close_code = code
        self.closed.set()

    def send(self, message: dict) -> None:
        try:
            self._queue.put_nowait(message)
        except asyncio.QueueFull:
            self.close(
                CloseCode.TRY_AGAIN
            )  # hopelessly behind; reconnecting catches up

    async def pump(self) -> None:
        """Deliver messages until the connection breaks."""
        while True:
            await self._send(await self._queue.get())


@dataclass
class Seat:
    name: str
    token: str | None = None  # secret; robots don't have one
    connection: Connection | None = None
    autopilot: bool = False  # a robot is covering for an absent player
    ready: bool = False
    left_at: float = 0

    @property
    def robot(self) -> bool:
        return self.token is None

    @property
    def present(self) -> bool:
        return self.connection is not None


class Room:
    def __init__(
        self,
        room_id: str,
        solo: bool = False,
        timing: Timing | None = None,
        rng: random.Random | None = None,
    ):
        self.id = room_id
        self.timing = timing or Timing()
        self.rng = rng or random.Random()
        self.game = Game(rng=self.rng)
        self.seats: list[Seat | None] = [None, None, None]
        self.empty_since: float | None = time.monotonic()
        self.deadline: float | None = None
        self.hints: list[Play] = []
        self._changed = asyncio.Event()
        self._occupied = asyncio.Event()
        self._task: asyncio.Task | None = None
        if solo:
            self._add_robots(leave_empty=1)

    # --- people coming and going ---

    def join(self, connection: Connection, token: str, name: str | None = None) -> int:
        """Sit down, or return to your seat if the token matches one."""
        index = self._find_seat(token)
        if index is None:
            index = self._free_seat()
            seat = Seat(self._unique_name(name or f"Player {index + 1}"), token)
            self.seats[index] = seat
        else:
            seat = self.seats[index]
            if seat.connection:
                # The same player in another tab.
                seat.connection.close(CloseCode.REPLACED)
        seat.connection = connection
        seat.autopilot = False
        self.empty_since = None
        self._occupied.set()
        self.broadcast()
        self._start_if_ready()
        return index

    def leave(self, index: int, connection: Connection) -> None:
        seat = self.seats[index]
        if seat is None or seat.connection is not connection:
            return  # they already reconnected elsewhere
        seat.connection = None
        seat.ready = False
        seat.left_at = time.monotonic()
        if not any(s and s.present for s in self.seats):
            self.empty_since = seat.left_at
            self._occupied.clear()
        self._wake()
        self.broadcast()

    def _find_seat(self, token: str) -> int | None:
        for i, seat in enumerate(self.seats):
            if (
                seat
                and not seat.robot
                and secrets.compare_digest(seat.token.encode(), token.encode())
            ):
                return i
        return None

    def _free_seat(self) -> int:
        for i, seat in enumerate(self.seats):
            if seat is None:
                return i
        if self.game.phase == Phase.LOBBY:
            # Until the game starts, someone who wandered off loses their place.
            for i, seat in enumerate(self.seats):
                if not seat.robot and not seat.present:
                    return i
        raise RoomFull

    def _unique_name(self, name: str) -> str:
        taken = {seat.name for seat in self.seats if seat}
        candidate, n = name, 2
        while candidate in taken:
            candidate, n = f"{name} ({n})", n + 1
        return candidate

    def _add_robots(self, leave_empty: int = 0) -> None:
        empty = [
            i
            for i, seat in enumerate(self.seats)
            if seat is None or not (seat.robot or seat.present)
        ]
        for i in empty[leave_empty:]:
            self.seats[i] = None  # so that nobody keeps a name from being reused
            self.seats[i] = Seat(self._unique_name(ROBOT_NAMES[i]))

    # --- messages from players ---

    def handle(self, index: int, data: object) -> None:
        """Apply one message. Raises ValueError if it's malformed or not allowed."""
        message = ClientMessage.validate_python(data)
        seat, game = self.seats[index], self.game
        match message:
            case Bid():
                self._bid(index, message.bid)
            case PlayCards():
                game.play(index, message.cards)
            case Resume():
                if not seat.autopilot:
                    return
            case AddRobots():
                if game.phase != Phase.LOBBY:
                    raise IllegalAction("The game has already started.")
                self._add_robots()
            case NextGame():
                if game.phase != Phase.OVER:
                    raise IllegalAction("This game isn't over yet.")
                seat.ready = True
            case _:
                raise IllegalAction("You've already joined.")
        seat.autopilot = False
        self._wake()
        self.broadcast()
        self._start_if_ready()

    def _bid(self, index: int, bid: int) -> None:
        self.game.place_bid(index, bid)
        name = self.seats[index].name
        self.alert(f"{name} bid {bid}" if bid else f"{name} passed")

    # --- running the game ---

    def _start_if_ready(self) -> None:
        if self._task is None and all(s and (s.robot or s.present) for s in self.seats):
            self._task = asyncio.create_task(self.run(), name=f"room {self.id}")
            self._task.add_done_callback(self._on_stopped)

    def _on_stopped(self, task: asyncio.Task) -> None:
        if not task.cancelled() and task.exception():
            logger.error("Room %s crashed", self.id, exc_info=task.exception())
            self.alert("Sorry, this game hit a bug and can't continue.", "error")

    def close(self) -> None:
        if self._task:
            self._task.cancel()
        for seat in self.seats:
            if seat and seat.connection:
                seat.connection.close(CloseCode.NOT_FOUND)

    async def run(self) -> None:
        while True:
            self._deal()
            for seat in self.seats:
                seat.ready = False
            while self.game.phase != Phase.OVER:
                if self.game.needs_redeal:
                    self.alert("Everyone passed, so the cards were dealt again.")
                    self.broadcast()
                    await asyncio.sleep(self.timing.redeal)
                    self._deal()
                await self._occupied.wait()  # pause while nobody is here
                await self._take_turn()
            await self._wait_for_next_game()

    def _deal(self) -> None:
        self.game.deal()
        first = self.game.current
        [card] = self.game.revealed[first]
        self.alert(f"{self.seats[first].name} flipped {card_name(card)} and bids first")

    async def _take_turn(self) -> None:
        seat = self.seats[self.game.current]
        self.hints = []
        if seat.robot or seat.autopilot:
            await self._robot_turn(seat)
        else:
            await self._human_turn(seat)

    async def _human_turn(self, seat: Seat) -> None:
        turn = self._turn_key()
        turn_ends = self.deadline = time.monotonic() + self.timing.turn
        self.broadcast()
        if self.game.phase == Phase.PLAYING:
            ranked = await self._think(policy.rank_plays)
            if self._turn_key() == turn:
                self.hints = [play for play in ranked if play][:HINTS]
                self.broadcast()

        while self._turn_key() == turn:
            self.deadline = turn_ends
            if not seat.present:
                self.deadline = min(
                    turn_ends, seat.left_at + self.timing.reconnect_grace
                )
            remaining = self.deadline - time.monotonic()
            if remaining <= 0 or not await self._wait_for_change(remaining):
                seat.autopilot = (
                    True  # so the next pass of the main loop plays for them
                )
                self.alert(f"{seat.name} is away, so a robot is playing for them.")
                break
        self.deadline = None

    async def _robot_turn(self, seat: Seat) -> None:
        turn = self._turn_key()
        self.broadcast()
        await asyncio.sleep(self.rng.uniform(*self.timing.robot_delay))
        bidding = self.game.phase == Phase.BIDDING
        action = await self._think(policy.choose_bid if bidding else self._pick)
        if self._turn_key() != turn or not (seat.robot or seat.autopilot):
            return  # the player came back while the robot was thinking
        if bidding:
            self._bid(self.game.current, action)
        else:
            self.game.play(self.game.current, action)
        self.broadcast()

    async def _think(self, choose: Callable[[Game], T]) -> T:
        """Run a model off the event loop, on a copy that players can't change."""
        return await asyncio.to_thread(choose, copy.deepcopy(self.game))

    @staticmethod
    def _pick(game: Game) -> list[int]:
        best = policy.rank_plays(game)[0]
        return best.cards if best else []

    def _turn_key(self) -> tuple:
        """Changes whenever somebody bids or plays."""
        return self.game.phase, len(self.game.bids), len(self.game.turns)

    async def _wait_for_next_game(self) -> None:
        self.hints = []
        self.broadcast()
        while True:
            people = [s for s in self.seats if s.present]
            ready = sum(s.ready for s in people)
            if people and ready == len(people):
                break
            if not ready:
                self.deadline = None
                await self._wait_for_change(None)
                continue
            if self.deadline is None:
                self.deadline = time.monotonic() + self.timing.next_game
                self.broadcast()
            remaining = self.deadline - time.monotonic()
            if remaining <= 0 or not await self._wait_for_change(remaining):
                break
        self.deadline = None

    def _wake(self) -> None:
        self._changed.set()

    async def _wait_for_change(self, timeout: float | None) -> bool:
        """Wait until a player does something. False if the time runs out first."""
        self._changed.clear()
        try:
            await asyncio.wait_for(self._changed.wait(), timeout)
        except TimeoutError:
            return False
        return True

    # --- messages to players ---

    def alert(self, message: str, level: str = "info") -> None:
        for seat in self.seats:
            if seat and seat.connection:
                seat.connection.send(
                    {"action": "alert", "message": message, "level": level}
                )

    def broadcast(self) -> None:
        for index, seat in enumerate(self.seats):
            if seat and seat.connection:
                seat.connection.send(self.view(index))

    def view(self, index: int) -> dict:
        """The whole table as one player sees it, without anyone else's cards.

        Each update is complete, so reconnecting only takes the latest one.
        """
        game = self.game
        over = game.phase == Phase.OVER
        my_turn = (
            game.phase in (Phase.BIDDING, Phase.PLAYING)
            and game.current == index
            and not game.needs_redeal
        )
        seconds_left = None
        if self.deadline is not None:
            seconds_left = max(0, round(self.deadline - time.monotonic()))

        def player(i: int, seat: Seat | None) -> dict | None:
            if seat is None:
                return None
            return {
                "name": seat.name,
                "robot": seat.robot,
                "present": seat.robot or seat.present,
                "autopilot": seat.autopilot,
                "ready": seat.ready,
                "card_count": len(game.hands[i]),
                "revealed": game.revealed[i],
                "bid": game.bids.get(i),
                "score": game.scores[i],
                "score_change": game.score_changes[i],
                "hand": game.hands[i] if over else None,
            }

        return {
            "action": "state",
            "room": self.id,
            "phase": game.phase.value,
            "you": index,
            "players": [player(i, seat) for i, seat in enumerate(self.seats)],
            "hand": game.hands[index],
            "current": None
            if game.phase in (Phase.LOBBY, Phase.OVER)
            else game.current,
            "my_turn": my_turn,
            "leading": game.to_beat is None,
            "seconds_left": seconds_left,
            "hints": [p.to_dict() for p in self.hints] if my_turn else [],
            "landlord": game.landlord,
            # The bottom cards are shown to everyone once there's a landlord.
            "bottom": game.bottom if game.landlord is not None else [],
            "bid": game.bid,
            "stakes": game.stakes,
            "rounds": [
                [
                    {"seat": t.seat, "play": t.play.to_dict() if t.play else None}
                    for t in round_
                ]
                for round_ in game.rounds
            ],
            "winner": game.winner,
        }
