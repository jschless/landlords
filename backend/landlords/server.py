import asyncio
import contextlib
import logging
import os
import secrets
import time

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

from landlords.ai import policy
from landlords.game import IllegalAction
from landlords.protocol import CloseCode, Join
from landlords.room import Connection, Room, RoomFull

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)

ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",")
MAX_ROOMS = int(os.getenv("MAX_ROOMS", "500"))
EMPTY_ROOM_LIFETIME = 10 * 60
JOIN_TIMEOUT = 10
# No 0/O or 1/I, since people read these out to each other.
ID_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

rooms: dict[str, Room] = {}


def remove_empty_rooms(now: float) -> None:
    for room_id, room in list(rooms.items()):
        if (
            room.empty_since is not None
            and now - room.empty_since > EMPTY_ROOM_LIFETIME
        ):
            room.close()
            del rooms[room_id]
            logger.info("Removed empty room %s", room_id)


async def _janitor() -> None:
    while True:
        await asyncio.sleep(60)
        remove_empty_rooms(time.monotonic())


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI):
    policy.warm_up()
    janitor = asyncio.create_task(_janitor())
    yield
    janitor.cancel()
    for room in rooms.values():
        room.close()
    rooms.clear()


app = FastAPI(title="Landlords", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/backend/health")
async def health() -> dict:
    return {"status": "ok", "rooms": len(rooms)}


@app.post("/backend/rooms", status_code=201)
async def create_room(solo: bool = False) -> dict:
    remove_empty_rooms(time.monotonic())
    if len(rooms) >= MAX_ROOMS:
        raise HTTPException(503, "The server is full. Try again later.")
    while True:
        room_id = "".join(secrets.choice(ID_ALPHABET) for _ in range(6))
        if room_id not in rooms:
            break
    rooms[room_id] = Room(room_id, solo=solo)
    logger.info("Created room %s (solo=%s)", room_id, solo)
    return {"room": room_id}


@app.websocket("/backend/ws/{room_id}")
async def play(websocket: WebSocket, room_id: str) -> None:
    # Accept before refusing: browsers can only read the close code of an open socket.
    await websocket.accept()
    room = rooms.get(room_id)
    if room is None:
        await websocket.close(CloseCode.NOT_FOUND, "Game not found")
        return
    try:
        first = await asyncio.wait_for(websocket.receive_text(), JOIN_TIMEOUT)
        hello = Join.model_validate_json(first)
    except (TimeoutError, KeyError, ValidationError):
        await websocket.close(CloseCode.BAD_JOIN, "Expected a join message")
        return
    except WebSocketDisconnect:
        return

    connection = Connection(websocket.send_json)
    try:
        index = room.join(connection, hello.token, hello.name)
    except RoomFull:
        await websocket.close(CloseCode.FULL, "This game is full")
        return

    tasks = [
        asyncio.create_task(_receive(websocket, room, index, connection)),
        asyncio.create_task(connection.pump()),
        asyncio.create_task(connection.closed.wait()),
    ]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        room.leave(index, connection)
        for task in tasks:
            task.cancel()
        results = await asyncio.gather(*tasks, return_exceptions=True)
    for error in results:
        # RuntimeError is what sending on a closed socket raises.
        if isinstance(error, Exception) and not isinstance(
            error, WebSocketDisconnect | RuntimeError
        ):
            logger.error("Connection to room %s failed", room_id, exc_info=error)
    if connection.closed.is_set():
        with contextlib.suppress(RuntimeError):  # already gone
            await websocket.close(connection.close_code)


async def _receive(
    websocket: WebSocket, room: Room, index: int, connection: Connection
) -> None:
    while True:
        try:
            room.handle(index, await websocket.receive_json())
        except IllegalAction as error:
            message = str(error)
        except (ValueError, KeyError):  # not JSON, not text, or not a known message
            message = "The server didn't understand that."
        else:
            continue
        connection.send({"action": "alert", "message": message, "level": "error"})
