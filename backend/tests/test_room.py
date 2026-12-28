"""Room behaviour, with fake connections and very short timers."""

import asyncio
import random
import secrets

import pytest

from landlords.game import IllegalAction, Phase
from landlords.protocol import CloseCode
from landlords.room import OUTBOX_LIMIT, Connection, Room, RoomFull, Timing

FAST = Timing(
    turn=5, reconnect_grace=0.05, robot_delay=(0, 0), next_game=0.05, redeal=0
)


class Client:
    def __init__(self, room, token=None, name=None):
        self.room = room
        self.messages = []
        self.connection = Connection(self._receive)
        self.pump = asyncio.create_task(self.connection.pump())
        try:
            self.token = token or secrets.token_hex(16)
            self.seat = room.join(self.connection, self.token, name)
        except RoomFull:
            self.pump.cancel()
            raise

    async def _receive(self, message):
        self.messages.append(message)

    @property
    def state(self):
        return [m for m in self.messages if m["action"] == "state"][-1]

    def do(self, action, **kwargs):
        self.room.handle(self.seat, {"action": action, **kwargs})

    def leave(self):
        self.pump.cancel()
        self.room.leave(self.seat, self.connection)


async def until(condition, timeout=5):
    async with asyncio.timeout(timeout):
        while not condition():
            await asyncio.sleep(0.005)


@pytest.fixture
async def make_room():
    def make(solo=False, **timing):
        values = {**FAST.__dict__, **timing}
        return Room("TEST", solo, Timing(**values), random.Random(4))

    yield make
    tasks = asyncio.all_tasks() - {asyncio.current_task()}
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


async def full_table(room):
    clients = [Client(room) for _ in range(3)]
    await until(lambda: room.game.phase == Phase.BIDDING)
    return clients


async def start_playing(room, clients):
    landlord = room.game.current
    clients[landlord].do("bid", bid=3)
    await until(lambda: room.game.phase == Phase.PLAYING)
    return landlord


async def test_starts_when_three_people_are_here(make_room):
    room = make_room()
    Client(room)
    Client(room)
    await asyncio.sleep(0.02)
    assert room.game.phase == Phase.LOBBY
    Client(room)
    await until(lambda: room.game.phase == Phase.BIDDING)


async def test_players_never_see_each_others_cards_or_tokens(make_room):
    room = make_room()
    clients = await full_table(room)
    await start_playing(room, clients)
    await asyncio.sleep(0.05)
    for client in clients:
        others = [c for c in clients if c is not client]
        assert client.state["hand"] == room.game.hands[client.seat]
        assert all(p["hand"] is None for p in client.state["players"])
        assert not any(o.token in str(client.messages) for o in others)


async def test_everyone_sees_the_flipped_card(make_room):
    room = make_room()
    clients = await full_table(room)
    await asyncio.sleep(0.02)
    first = room.game.current
    for client in clients:
        assert client.state["players"][first]["revealed"] == room.game.revealed[first]
        assert any("flipped" in m.get("message", "") for m in client.messages)


async def test_someone_leaving_the_lobby_frees_their_seat(make_room):
    room = make_room()
    a, b = Client(room), Client(room)
    a.leave()
    c, d = Client(room), Client(room)
    assert sorted(x.seat for x in (b, c, d)) == [0, 1, 2]


async def test_fourth_person_is_turned_away(make_room):
    room = make_room()
    await full_table(room)
    with pytest.raises(RoomFull):
        Client(room)
    solo = make_room(solo=True)
    Client(solo)
    with pytest.raises(RoomFull):
        Client(solo)


async def test_reconnecting_returns_to_the_same_seat(make_room):
    room = make_room()
    clients = await full_table(room)
    old = clients[1]
    new = Client(room, token=old.token)
    await asyncio.sleep(0.02)
    assert new.seat == old.seat
    assert old.connection.close_code == CloseCode.REPLACED
    old.leave()  # the old socket closing late must not unseat them
    assert room.seats[new.seat].present
    assert new.state["hand"] == room.game.hands[new.seat]


@pytest.mark.parametrize(
    "message",
    [
        {"action": "bid", "bid": "lots"},
        {"action": "bid", "bid": 1000},
        {"action": "bid"},
        {"action": "play"},
        {"action": "play", "cards": [99]},
        {"action": "nonsense"},
        {"action": "join"},
        [],
        None,
    ],
)
async def test_bad_messages_do_not_affect_the_game(make_room, message):
    room = make_room()
    clients = await full_table(room)
    with pytest.raises(ValueError):
        room.handle(room.game.current, message)
    await start_playing(room, clients)


async def test_robot_covers_for_someone_who_drops_out(make_room):
    room = make_room()
    clients = await full_table(room)
    landlord = await start_playing(room, clients)
    clients[landlord].leave()
    await until(lambda: room.game.turns)  # they were due to lead
    assert room.seats[landlord].autopilot

    back = Client(room, token=clients[landlord].token)
    assert not room.seats[back.seat].autopilot
    assert back.seat == landlord


async def test_robot_covers_for_someone_idle_until_they_resume(make_room):
    room = make_room(turn=0.05)
    clients = await full_table(room)
    first = room.game.current
    await until(lambda: room.seats[first].autopilot)
    clients[first].do("resume")
    assert not room.seats[first].autopilot


async def test_quick_reconnect_keeps_your_turn(make_room):
    room = make_room(reconnect_grace=1)
    clients = await full_table(room)
    seat = room.game.current
    clients[seat].leave()
    await asyncio.sleep(0.05)
    Client(room, token=clients[seat].token).do("bid", bid=3)
    assert room.game.landlord == seat


async def test_game_pauses_when_everyone_leaves(make_room):
    room = make_room(solo=True)
    client = Client(room)
    await until(lambda: room.game.phase != Phase.LOBBY)
    client.leave()
    assert room.empty_since is not None
    await asyncio.sleep(0.2)
    before = room._turn_key()
    await asyncio.sleep(0.1)
    assert room._turn_key() == before
    Client(room, token=client.token)
    assert room.empty_since is None


async def test_solo_game_plays_through_and_deals_again(make_room):
    room = make_room(solo=True, turn=0.01)
    client = Client(room, name="Joe")
    await until(lambda: room.game.phase == Phase.OVER, timeout=30)
    await until(lambda: client.state["phase"] == "over")
    state = client.state
    assert state["players"][state["winner"]]["hand"] == []
    assert state["rounds"][-1][-1]["seat"] == state["winner"]
    assert sum(p["score"] for p in state["players"]) == 0

    hands = room.game.hands
    client.do("next_game")
    await until(lambda: room.game.hands is not hands)


async def test_next_game_does_not_wait_forever_for_others(make_room):
    room = make_room(turn=0.01)
    clients = await full_table(room)
    await until(lambda: room.game.phase == Phase.OVER, timeout=30)
    await asyncio.sleep(0.1)
    assert room.game.phase == Phase.OVER  # nobody is ready yet
    hands = room.game.hands
    clients[0].do("next_game")
    await until(lambda: room.game.hands is not hands)


async def test_redeals_when_everyone_passes(make_room):
    room = make_room()
    clients = await full_table(room)
    hands = room.game.hands
    for _ in range(3):
        clients[room.game.current].do("bid", bid=0)
    await until(lambda: room.game.hands is not hands and not room.game.bids)


async def test_can_fill_the_table_with_robots(make_room):
    room = make_room()
    a, b = Client(room), Client(room)
    a.do("add_robots")
    await until(lambda: room.game.phase == Phase.BIDDING)
    assert [s.robot for s in room.seats].count(True) == 1
    with pytest.raises(IllegalAction):
        b.do("add_robots")


async def test_hints_are_only_shown_to_the_player_whose_turn_it_is(make_room):
    room = make_room()
    clients = await full_table(room)
    landlord = await start_playing(room, clients)
    await until(lambda: clients[landlord].state["hints"])
    assert all(not c.state["hints"] for c in clients if c.seat != landlord)


async def test_a_stuck_client_is_dropped_without_blocking():
    async def never(_):
        await asyncio.sleep(3600)

    connection = Connection(never)
    for _ in range(OUTBOX_LIMIT + 1):
        connection.send({})
    assert connection.closed.is_set()


async def test_duplicate_names_are_told_apart(make_room):
    room = make_room()
    for _ in range(3):
        Client(room, name="Joe")
    assert [s.name for s in room.seats] == ["Joe", "Joe (2)", "Joe (3)"]
