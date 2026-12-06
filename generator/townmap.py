"""街の地図（2 次元配列）を作る。Blender に依存しないので、普通の Python でも動かして確かめられる。

古い版の memo.txt にある「グラフィックとプログラマの橋渡しは XY の 2 次元配列」という考えを引き継ぎ、
まず地図（区画・道・空き地）を決めてから、その地図に部品を置く 2 段構えにする。

座標の約束:
- 列（col）は左→右、行（row）は上→下。画像にしたとき行 0 が一番上
- 単位はメートル。区画のマスは LOT（6m、古い版の並べる間隔と同じ）、道のマスは ROAD
- 縦方向は「道の行で始まり、区画で終わる」並びにして、上下につなげても（ループさせても）道の並びが崩れないようにする
"""

from __future__ import annotations

import json
import random
from dataclasses import asdict, dataclass, field

# マスの大きさ（m）
LOT = 6.0
ROAD = 3.0

# 区画（道で囲まれた家の集まり）が何マスか
BLOCK_MIN = 2
BLOCK_MAX = 4

# 区画のマスに何を置くかの重み
KIND_WEIGHTS = {
    "house": 62,
    "tower": 10,
    "tree": 10,
    "empty": 6,  # 空き地（古い版は 1/31 の確率で空き地にしていた）
    "shop": 12,  # 屋上が平らな少し大きい建物
}
# 区画ひとつがまるごと公園になる確率
PARK_RATE = 0.08

ROOF_TYPES = ["gable", "hip", "flat"]
ROOF_COLORS = 6  # parts.py の屋根の色の数
WALL_COLORS = 4


@dataclass
class Cell:
    """地図の 1 マス"""

    kind: str  # road / house / shop / tower / tree / empty / park
    floors: int = 1
    roof: str = ""
    roof_color: int = 0
    wall_color: int = 0
    rot: int = 0  # 90 度単位の向き（0〜3）
    tank: bool = False  # 家の横の給水タンク（古い版の部品にあった）
    seed: int = 0  # 部品の細かいばらつきに使う


@dataclass
class TownMap:
    seed: int
    col_widths: list[float]
    row_heights: list[float]
    cells: list[list[Cell]] = field(default_factory=list)

    @property
    def width(self) -> float:
        return sum(self.col_widths)

    @property
    def length(self) -> float:
        return sum(self.row_heights)

    def col_x(self, c: int) -> float:
        """列 c の左端の x"""
        return sum(self.col_widths[:c])

    def row_y(self, r: int) -> float:
        """行 r の上端からの距離"""
        return sum(self.row_heights[:r])

    def to_json(self) -> str:
        return json.dumps(
            {
                "seed": self.seed,
                "lot": LOT,
                "road": ROAD,
                "width": self.width,
                "length": self.length,
                "col_widths": self.col_widths,
                "row_heights": self.row_heights,
                # 見やすいよう、1 行を 1 文字ずつの文字列でも持っておく
                "preview": ["".join(_letter(c) for c in row) for row in self.cells],
                "cells": [[asdict(c) for c in row] for row in self.cells],
            },
            ensure_ascii=False,
            indent=1,
        )


def _letter(c: Cell) -> str:
    return {"road": ".", "house": "h", "shop": "s", "tower": "T", "tree": "t", "empty": "_", "park": "p"}[c.kind]


def _lane_pattern(rng: random.Random, target: float, start_with_road: bool) -> list[str]:
    """道（'R'）と区画のマス（'L'）の並びを、長さ target に届くまで作る。最後は必ず区画で終える"""
    out: list[str] = []
    total = 0.0
    while total < target:
        if start_with_road or out:
            out.append("R")
            total += ROAD
        n = rng.randint(BLOCK_MIN, BLOCK_MAX)
        out += ["L"] * n
        total += LOT * n
    return out


def generate(seed: int, width: float, length: float) -> TownMap:
    """幅 width・長さ length（m）くらいの街の地図を作る。同じ seed なら同じ地図になる"""
    rng = random.Random(seed)
    cols = _lane_pattern(rng, width, start_with_road=False)
    rows = _lane_pattern(rng, length, start_with_road=True)

    tm = TownMap(
        seed=seed,
        col_widths=[ROAD if k == "R" else LOT for k in cols],
        row_heights=[ROAD if k == "R" else LOT for k in rows],
    )

    # 区画（道で区切られた長方形）ごとに公園にするかを先に決める
    def block_ids(pattern: list[str]) -> list[int]:
        ids, cur = [], -1
        prev = "R"
        for k in pattern:
            if k == "L" and prev == "R":
                cur += 1
            ids.append(cur if k == "L" else -1)
            prev = k
        return ids

    col_block = block_ids(cols)
    row_block = block_ids(rows)
    parks = {
        (rb, cb)
        for rb in set(row_block) - {-1}
        for cb in set(col_block) - {-1}
        if rng.random() < PARK_RATE
    }

    kinds = list(KIND_WEIGHTS)
    weights = list(KIND_WEIGHTS.values())
    for r, rk in enumerate(rows):
        row: list[Cell] = []
        for c, ck in enumerate(cols):
            if rk == "R" or ck == "R":
                row.append(Cell("road"))
                continue
            if (row_block[r], col_block[c]) in parks:
                row.append(Cell("park", seed=rng.randrange(1 << 30)))
                continue
            kind = rng.choices(kinds, weights)[0]
            cell = Cell(kind, seed=rng.randrange(1 << 30), rot=rng.randrange(4))
            if kind == "house":
                # 古い版と同じく、1/3 くらいを 2 階建てに
                cell.floors = 2 if rng.random() < 1 / 3 else 1
                cell.roof = rng.choice(ROOF_TYPES[:2]) if rng.random() < 0.85 else "flat"
                cell.roof_color = rng.randrange(ROOF_COLORS)
                cell.wall_color = rng.randrange(WALL_COLORS)
                cell.tank = rng.random() < 0.3
            elif kind == "shop":
                cell.floors = rng.randint(2, 3)
                cell.roof = "flat"
                cell.roof_color = rng.randrange(ROOF_COLORS)
                cell.wall_color = rng.randrange(WALL_COLORS)
                cell.tank = rng.random() < 0.5
            elif kind == "tower":
                cell.roof = "cone"
                cell.roof_color = rng.randrange(ROOF_COLORS)
                cell.wall_color = rng.randrange(WALL_COLORS)
            row.append(cell)
        tm.cells.append(row)
    return tm


if __name__ == "__main__":
    # 確かめ用: python townmap.py [seed]
    import sys

    m = generate(int(sys.argv[1]) if len(sys.argv) > 1 else 1, 72, 288)
    print(f"{m.width}m x {m.length}m, {len(m.col_widths)} 列 x {len(m.row_heights)} 行")
    for line in json.loads(m.to_json())["preview"]:
        print(line)
