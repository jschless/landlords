# Models

`douzero_resnet/` holds four networks, converted to ONNX by `scripts/convert_models.py`:

| File | Used for |
|---|---|
| `landlord`, `landlord_down`, `landlord_up` | Scoring each possible play, one network per position. `landlord_down` plays right after the landlord. |
| `bid` | Scoring a 17-card hand before bidding |

They are the DouZero ResNet checkpoints by [Vincentzyx](https://github.com/Vincentzyx/Douzero_Resnet),
as published in [AlphaDou](https://github.com/RuBP17/AlphaDou) at commit `13e740c`
(`baseline/best` and `baseline/SLModel`). The only change is the file format.

**License:** AlphaDou is distributed under the GPL-3.0, so these files are too. The full
text is in `douzero_resnet/LICENSE`.

## Why these

They replaced the original 2021 DouZero networks. On 545 random deals, each played twice
with sides swapped (landlord always bidding 3):

| Opponent | Games won by ResNet | Average gain per game, in stakes |
|---|---|---|
| DouZero WP | 51.8% | +0.19 |
| DouZero ADP | 56.1% | +0.12 |

The gain was positive in all four batches of deals, though the win rate against WP is
too close to call. PerfectDou is reportedly stronger still, but it needs a closed-source
Python 3.7 library to prepare its inputs.
