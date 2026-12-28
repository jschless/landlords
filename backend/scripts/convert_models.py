# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "onnx", "onnxruntime", "torch"]
# ///
"""Convert the published DouZero ResNet checkpoints to ONNX.

    git clone https://github.com/RuBP17/AlphaDou
    uv run scripts/convert_models.py AlphaDou models/douzero_resnet

Only needed to rebuild the files in models/. The server never imports PyTorch.
"""

import sys
from pathlib import Path

import numpy as np
import onnxruntime
import torch
import torch.nn.functional as F
from torch import nn


class Block(nn.Module):
    def __init__(self, inputs: int, outputs: int, stride: int):
        super().__init__()
        self.conv1 = nn.Conv1d(inputs, outputs, 3, stride, 1, bias=False)
        self.bn1 = nn.BatchNorm1d(outputs)
        self.conv2 = nn.Conv1d(outputs, outputs, 3, 1, 1, bias=False)
        self.bn2 = nn.BatchNorm1d(outputs)
        self.shortcut = nn.Sequential()
        if stride != 1 or inputs != outputs:
            self.shortcut = nn.Sequential(
                nn.Conv1d(inputs, outputs, 1, stride, bias=False),
                nn.BatchNorm1d(outputs),
            )

    def forward(self, x):
        y = F.relu(self.bn1(self.conv1(x)))
        return F.relu(self.bn2(self.conv2(y)) + self.shortcut(x))


class PlayNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.conv1 = nn.Conv1d(40, 80, 3, 2, 1, bias=False)
        self.bn1 = nn.BatchNorm1d(80)
        self.layer1 = nn.Sequential(Block(80, 80, 2), Block(80, 80, 1))
        self.layer2 = nn.Sequential(Block(80, 160, 2), Block(160, 160, 1))
        self.layer3 = nn.Sequential(Block(160, 320, 2), Block(320, 320, 1))
        self.linear1 = nn.Linear(320 * 4 + 15 * 4, 1024)
        self.linear2 = nn.Linear(1024, 512)
        self.linear3 = nn.Linear(512, 256)
        self.linear4 = nn.Linear(256, 1)

    def forward(self, z, x):
        y = F.relu(self.bn1(self.conv1(z)))
        y = self.layer3(self.layer2(self.layer1(y))).flatten(1)
        y = torch.cat([x, x, x, x, y], dim=-1)
        for layer in (self.linear1, self.linear2, self.linear3, self.linear4):
            y = F.leaky_relu(layer(y))
        return y


class BidNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.conv1 = nn.Conv1d(1, 16, 3, padding=1)
        self.dense1 = nn.Linear(1020, 1024)
        self.dense2 = nn.Linear(1024, 512)
        self.dense3 = nn.Linear(512, 256)
        self.dense4 = nn.Linear(256, 128)
        self.dense5 = nn.Linear(128, 1)

    def forward(self, hand):
        x = F.leaky_relu(self.conv1(hand.unsqueeze(1))).flatten(1)
        x = torch.cat([x, hand], dim=1)
        for layer in (self.dense1, self.dense2, self.dense3, self.dense4):
            x = F.leaky_relu(layer(x))
        return self.dense5(x)


def convert(model: nn.Module, checkpoint: Path, output: Path, **inputs) -> None:
    # weights_only stops a tampered checkpoint from running code.
    state = torch.load(checkpoint, map_location="cpu", weights_only=True)
    model.load_state_dict(state)
    model.eval()
    names = list(inputs)
    torch.onnx.export(
        model,
        tuple(inputs.values()),
        output,
        input_names=names,
        output_names=["value"],
        dynamic_axes={name: {0: "batch"} for name in [*names, "value"]},
        opset_version=17,
        dynamo=False,
    )
    session = onnxruntime.InferenceSession(output)
    actual = session.run(None, {n: v.numpy() for n, v in inputs.items()})[0]
    expected = model(*inputs.values()).detach().numpy()
    np.testing.assert_allclose(actual, expected, atol=1e-4)
    print(f"{output}: matches the original")


def main() -> None:
    source, output = Path(sys.argv[1]) / "baseline", Path(sys.argv[2])
    output.mkdir(parents=True, exist_ok=True)
    for name in ("landlord", "landlord_down", "landlord_up"):
        z = torch.randint(-1, 2, (7, 40, 54)).float()
        convert(
            PlayNet(),
            source / "best" / f"{name}.ckpt",
            output / f"{name}.onnx",
            z=z,
            x=torch.rand(7, 15),
        )
    convert(
        BidNet(),
        source / "SLModel" / "bid_weights_new.pkl",
        output / "bid.onnx",
        hand=torch.randint(0, 2, (7, 60)).float(),
    )


if __name__ == "__main__":
    main()
