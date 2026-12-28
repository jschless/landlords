import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from landlords import server
from landlords.protocol import CloseCode

TOKEN = "a-secret-the-browser-made-up"


@pytest.fixture
def client():
    with TestClient(server.app) as client:
        yield client


def create(client, **params):
    response = client.post("/backend/rooms", params=params)
    assert response.status_code == 201
    return response.json()["room"]


def receive(ws, action):
    while (message := ws.receive_json())["action"] != action:
        pass
    return message


def close_code(ws):
    with pytest.raises(WebSocketDisconnect) as error:
        while True:
            ws.receive_json()
    return error.value.code


def test_solo_game_over_a_real_socket(client):
    room = create(client, solo=True)
    with client.websocket_connect(f"/backend/ws/{room}") as ws:
        ws.send_json({"action": "join", "token": TOKEN, "name": "Joe"})
        state = receive(ws, "state")
        assert state["players"][state["you"]]["name"] == "Joe"
        while state["phase"] == "lobby":
            state = receive(ws, "state")
        assert len(state["hand"]) >= 17

        ws.send_text("not json")
        while receive(ws, "alert")["level"] != "error":
            pass
        ws.send_bytes(b"\x00")
        while receive(ws, "alert")["level"] != "error":
            pass  # robots' bids are alerts too

    with client.websocket_connect(f"/backend/ws/{room}") as ws:
        ws.send_json({"action": "join", "token": TOKEN})
        state = receive(ws, "state")
        assert state["players"][state["you"]]["name"] == "Joe"


def test_unknown_room(client):
    with client.websocket_connect("/backend/ws/NOPE") as ws:
        assert close_code(ws) == CloseCode.NOT_FOUND


def test_full_room(client):
    room = create(client, solo=True)
    with client.websocket_connect(f"/backend/ws/{room}") as first:
        first.send_json({"action": "join", "token": TOKEN})
        receive(first, "state")
        with client.websocket_connect(f"/backend/ws/{room}") as second:
            second.send_json({"action": "join", "token": "someone-else-entirely"})
            assert close_code(second) == CloseCode.FULL


def test_must_join_first(client):
    room = create(client)
    with client.websocket_connect(f"/backend/ws/{room}") as ws:
        ws.send_json({"action": "bid", "bid": 3})
        assert close_code(ws) == CloseCode.BAD_JOIN


def test_empty_rooms_are_removed(client):
    room = create(client)
    created = server.rooms[room].empty_since
    server.remove_empty_rooms(created + server.EMPTY_ROOM_LIFETIME - 1)
    assert room in server.rooms
    server.remove_empty_rooms(created + server.EMPTY_ROOM_LIFETIME + 1)
    assert room not in server.rooms


def test_room_limit(client, monkeypatch):
    monkeypatch.setattr(server, "MAX_ROOMS", 0)
    assert client.post("/backend/rooms").status_code == 503
