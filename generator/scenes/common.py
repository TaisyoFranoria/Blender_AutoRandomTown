"""場面（scene）づくりで共通に使う道具。Blender に依存しない。

どの場面も「縦にループする」のが前提なので、ここの道具はすべて y 方向に周期 length でくり返す。
座標は parts.py と同じく、左上が (0, 0)・x は右・y は下へ行くほど負（範囲は y = 0 〜 -length）。
"""

from __future__ import annotations

import json
import math
import random
from dataclasses import dataclass, field


@dataclass
class ScenePlan:
    """場面の設計図。data は JSON に書き出す中身、objs は組み立てのときだけ使う Python のもの"""

    scene: str
    seed: int
    width: float
    length: float
    data: dict = field(default_factory=dict)
    objs: dict = field(default_factory=dict)

    def to_json(self) -> str:
        return json.dumps(
            {"scene": self.scene, "seed": self.seed, "width": self.width, "length": self.length, **self.data},
            ensure_ascii=False,
        )


class LoopNoise:
    """なめらかなノイズ（茂り具合・草の広がりなどに使う）。y は周期 length でくり返す。

    いろいろな向き・細かさの波（サイン）を足して作る。値は平均 0・ばらつき 1 くらい。
    scale は模様の大きさ（m）のめやす。"""

    def __init__(self, rng: random.Random, length: float, scale: float = 40.0, octaves: int = 3, waves: int = 4):
        self.terms: list[tuple[float, float, float, float]] = []
        var = 0.0
        for o in range(octaves):
            amp = 0.5**o
            wl = scale / (2**o)
            for _ in range(waves):
                theta = rng.uniform(0, math.pi)
                f = 2 * math.pi / (wl * rng.uniform(0.7, 1.3))
                # y の向きの波は、周期の中でちょうど整数回まわるように丸める
                cyc = round(f * math.sin(theta) * length / (2 * math.pi))
                ky = 2 * math.pi * cyc / length
                kx = f * math.cos(theta)
                self.terms.append((amp, kx, ky, rng.uniform(0, 2 * math.pi)))
                var += amp * amp / 2
        self.norm = 1 / math.sqrt(var)

    def __call__(self, x: float, y: float) -> float:
        return self.norm * sum(a * math.sin(kx * x + ky * y + ph) for a, kx, ky, ph in self.terms)


class Meander:
    """上から下へ左右にうねる線（川・道）。周期 length でくり返す"""

    def __init__(self, rng: random.Random, length: float, x0: float, amp: float, width: float, width_var: float = 0.2):
        self.length = length
        self.x0 = x0
        self.width = width
        self.waves = []
        rest = amp
        for cyc in (1, 2, 3):
            a = rest * rng.uniform(0.5, 0.8) if cyc < 3 else rest
            rest -= a
            self.waves.append((a, cyc, rng.uniform(0, 2 * math.pi)))
        self.wwaves = [(width * width_var * rng.uniform(0.3, 1.0), c, rng.uniform(0, 2 * math.pi)) for c in (2, 5)]

    def x(self, y: float) -> float:
        t = 2 * math.pi * y / self.length
        return self.x0 + sum(a * math.sin(c * t + ph) for a, c, ph in self.waves)

    def w(self, y: float) -> float:
        t = 2 * math.pi * y / self.length
        return self.width + sum(a * math.sin(c * t + ph) for a, c, ph in self.wwaves)

    def edges(self, extra: float = 0.0, step: float = 1.0) -> tuple[list, list]:
        """帯の左右の点列（y = 0 〜 -length）。extra だけ両側に広げる（川岸の砂地など）"""
        n = max(2, round(self.length / step))
        left, right = [], []
        for i in range(n + 1):
            y = -self.length * i / n
            cx, hw = self.x(y), self.w(y) / 2 + extra
            left.append((cx - hw, y))
            right.append((cx + hw, y))
        return left, right

    def to_dict(self) -> dict:
        return {"x0": self.x0, "width": self.width, "waves": self.waves, "width_waves": self.wwaves}


def jitter_points(rng: random.Random, width: float, length: float, spacing: float):
    """だいたい spacing おきに、少しばらした点を返す（木などを置く場所）。
    縦の数は周期にちょうど収まるように調整するので、上下の継ぎ目で詰まったり空いたりしない"""
    rows = max(1, round(length / spacing))
    sy = length / rows
    cols = max(1, math.ceil(width / spacing))
    for r in range(rows):
        for c in range(cols):
            yield (c + rng.random()) * spacing, -(r + rng.random()) * sy


def periodic_steps(length: float, step: float):
    """0 〜 -length を、周期にちょうど収まるおよそ step 間隔で区切った y の列（終わりは含まない）"""
    n = max(1, round(length / step))
    return [-length * i / n for i in range(n)]


def rotate(ox: float, oy: float, rot: float) -> tuple[float, float]:
    c, s = math.cos(rot), math.sin(rot)
    return ox * c - oy * s, ox * s + oy * c


def shade(color, k: float):
    """色を k 倍に（暗く・明るく）"""
    return tuple(min(1.0, v * k) for v in color)
