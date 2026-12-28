"""Messages the browser may send. Anything else is rejected before it reaches a game."""

from enum import IntEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, TypeAdapter


class CloseCode(IntEnum):
    """Why the server hung up. The browser reconnects unless the code is 4000-4999."""

    TRY_AGAIN = 1013
    BAD_JOIN = 4000
    REPLACED = 4001
    FULL = 4003
    NOT_FOUND = 4004


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Join(Message):
    """Must come first. The browser makes up a random `token` and keeps it secret.

    It is what identifies a player, so sending it again gets their seat back.
    """

    action: Literal["join"]
    token: str = Field(min_length=20, max_length=64)
    name: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)] | None
    ) = None


class Bid(Message):
    action: Literal["bid"]
    bid: int = Field(ge=0, le=3)


class PlayCards(Message):
    action: Literal["play"]
    cards: list[Annotated[int, Field(ge=3, le=17)]] = Field(max_length=20)


class AddRobots(Message):
    action: Literal["add_robots"]


class Resume(Message):
    """Take back control from the robot that has been covering for you."""

    action: Literal["resume"]


class NextGame(Message):
    action: Literal["next_game"]


ClientMessage = TypeAdapter(
    Annotated[
        Join | Bid | PlayCards | AddRobots | Resume | NextGame,
        Field(discriminator="action"),
    ]
)
