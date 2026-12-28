"""Chooses bids and plays with pretrained neural networks. See models/README.md."""

from functools import cache
from pathlib import Path

import numpy as np
import onnxruntime

from landlords.ai.encoding import encode, encode_bid, position
from landlords.game import Game
from landlords.rules import Play, legal_plays

MODEL_DIR = Path(__file__).resolve().parents[2] / "models" / "douzero_resnet"

# The bidding network scores a 17-card hand. These cut-offs are the published ones.
BID_THRESHOLDS = ((0.1, 3), (0.0, 2), (-0.1, 1))


@cache
def _model(name: str) -> onnxruntime.InferenceSession:
    """Models are stateless, so every game in the process shares one copy."""
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 1
    return onnxruntime.InferenceSession(
        MODEL_DIR / f"{name}.onnx", options, providers=["CPUExecutionProvider"]
    )


def warm_up() -> None:
    for name in ("landlord", "landlord_down", "landlord_up", "bid"):
        _model(name)


def choose_bid(game: Game) -> int:
    hand = encode_bid(game.hands[game.current])
    score = float(_model("bid").run(None, {"hand": hand})[0].item())
    wanted = next((bid for cutoff, bid in BID_THRESHOLDS if score > cutoff), 0)
    return wanted if wanted > game.bid else 0


def rank_plays(game: Game) -> list[Play | None]:
    """The current player's options, best first. None means pass."""
    seat = game.current
    options: list[Play | None] = [*legal_plays(game.hands[seat], game.to_beat)]
    if game.to_beat is not None:
        options.append(None)
    if len(options) == 1:
        return options
    z, x = encode(game, seat, options)
    values = _model(position(game, seat)).run(None, {"z": z, "x": x})[0].ravel()
    return [options[i] for i in np.argsort(-values, kind="stable")]
