"""廃墟の街。

地図は住宅街と同じ townmap.py を使い、組み立て方だけ変える:
- 家は屋根が落ちて壁だけが残る（壁の高さはばらばら、ところどころ崩れて無い）。中にがれきと落ちた屋根の板
- 塔は根元だけ残るか、倒れて道にはみ出す
- 空き地は爆発の跡（くぼみ）
- 草と木が道まで広がっている（茂り具合のノイズ）。道にもひびと穴
"""

from __future__ import annotations

import json
import math
import random

import townmap
from townmap import LOT

from .common import LoopNoise, ScenePlan, jitter_points, rotate, shade

LABEL = "廃墟の街"
LIGHT = {"world": (0.66, 0.62, 0.58), "world_strength": 0.5, "sun": 2.0, "sun_color": (1.0, 0.92, 0.82)}

COL = {
    "road": (0.20, 0.20, 0.20),
    "crack": (0.12, 0.12, 0.12),
    "lot": (0.40, 0.36, 0.32),
    "walls": [(0.52, 0.50, 0.46), (0.44, 0.44, 0.45), (0.56, 0.52, 0.47), (0.48, 0.45, 0.42)],
    "inner": (0.30, 0.28, 0.26),  # 屋根の無い家の床（中が暗く見える）
    "rubble": [(0.38, 0.35, 0.32), (0.46, 0.43, 0.39), (0.32, 0.30, 0.29)],
    "crater": (0.13, 0.12, 0.11),
    "grass": [(0.20, 0.27, 0.14), (0.25, 0.31, 0.16), (0.17, 0.23, 0.13)],
    "leaf": [(0.17, 0.29, 0.14), (0.22, 0.33, 0.15), (0.14, 0.25, 0.13)],
    "trunk": (0.27, 0.20, 0.14),
}
# 屋根の色は住宅街と同じ並びを少し暗く・くすませて使う
ROOF_COLORS = [
    (0.20, 0.27, 0.40),
    (0.45, 0.22, 0.20),
    (0.22, 0.40, 0.26),
    (0.30, 0.30, 0.32),
    (0.62, 0.38, 0.30),
    (0.42, 0.33, 0.20),
]


def generate(seed: int, width: float, length: float) -> ScenePlan:
    tm = townmap.generate(seed, width, length)
    rng = random.Random(seed * 7919 + 1)
    grow = LoopNoise(rng, tm.length, scale=35)
    greens, craters = [], []
    for x, y in jitter_points(rng, tm.width, tm.length, 2.2):
        n = grow(x, y)
        if n > 0.5:
            item = {"x": round(x, 2), "y": round(y, 2), "r": round(rng.uniform(1.0, 2.2), 2), "c": rng.randrange(3)}
            # 特に茂っている所は木も生える
            if n > 1.3 and rng.random() < 0.35:
                item["tree"] = round(rng.uniform(1.3, 2.2), 2)
            greens.append(item)
    for x, y in jitter_points(rng, tm.width, tm.length, 14):
        if rng.random() < 0.15:
            craters.append({"x": round(x, 2), "y": round(y, 2), "r": round(rng.uniform(1.2, 2.6), 2)})
    return ScenePlan(
        "ruins",
        seed,
        tm.width,
        tm.length,
        {"map": json.loads(tm.to_json()), "greens": greens, "craters": craters},
        {"map": tm},
    )


def build(plan: ScenePlan, collection) -> None:
    from parts import MeshBuilder

    b = MeshBuilder()
    tm: townmap.TownMap = plan.objs["map"]
    W, L = tm.width, tm.length
    b.box(W / 2, -L / 2, -0.1, W, L, 0.1, b.mat(COL["road"], 0.95))

    for r, row in enumerate(tm.cells):
        y_top = -tm.row_y(r)
        h = tm.row_heights[r]
        for c, cell in enumerate(row):
            if cell.kind == "road":
                continue
            x0 = tm.col_x(c)
            _cell(b, cell, x0 + tm.col_widths[c] / 2, y_top - h / 2)

    # 道のひび（細い暗い板）と穴
    rng = random.Random(plan.seed * 31 + 5)
    crack = b.mat(COL["crack"], 1.0)
    for x, y in jitter_points(rng, W, L, 6):
        if rng.random() < 0.35:
            b.box(x, y, 0.0, rng.uniform(1.5, 4.0), 0.12, 0.015, crack, rng.uniform(0, math.pi))
    for k in plan.data["craters"]:
        _crater(b, rng, k["x"], k["y"], 0.0, k["r"])

    # 草と木（区画の地面より上に敷いて、道にもはみ出させる）
    trunk = b.mat(COL["trunk"])
    for i, g in enumerate(plan.data["greens"]):
        b.cylinder(g["x"], g["y"], 0.0, g["r"], 0.14 + 0.0005 * (i % 40), b.mat(COL["grass"][g["c"]], 0.95), segments=10)
        if "tree" in g:
            t = g["tree"]
            b.cylinder(g["x"], g["y"], 0.1, 0.2, 1.8, trunk, segments=6)
            b.sphere(g["x"], g["y"], 1.9 + t * 0.6, t, b.mat(COL["leaf"][g["c"]]), squash=0.8)
    b.to_object("Ruins", collection)


def _cell(b, cell: townmap.Cell, cx: float, cy: float) -> None:
    rng = random.Random(cell.seed)
    rot = cell.rot * math.pi / 2
    b.box(cx, cy, 0.0, LOT, LOT, 0.12, b.mat(COL["lot"], 0.95))
    z = 0.12
    if cell.kind in ("house", "shop"):
        big = cell.kind == "shop"
        sx = rng.uniform(4.6, 5.4) if big else rng.uniform(3.4, 4.6)
        sy = rng.uniform(4.0, 5.0) if big else rng.uniform(3.0, 4.0)
        full = cell.floors * 2.8
        wall = b.mat(COL["walls"][cell.wall_color])
        roof = b.mat(shade(ROOF_COLORS[cell.roof_color], 0.8), 0.7)
        if rng.random() < 0.15:
            # ほぼ無事な建物（全部壊れていると何の街か分からなくなるので少し残す）
            b.box(cx, cy, z, sx, sy, full, wall, rot)
            if cell.roof in ("gable", "hip"):
                b.gable_roof(cx, cy, z + full, sx, sy, rng.uniform(1.0, 1.5), roof, rot)
            else:
                b.box(cx, cy, z + full, sx - 0.4, sy - 0.4, 0.3, roof, rot)
            return
        _ruined_walls(b, rng, cx, cy, z, sx, sy, full, wall, rot)
        # 落ちた屋根の板（傾いて中に引っかかっている）
        if cell.roof != "flat" and rng.random() < 0.6:
            tilt = rng.uniform(0.25, 0.6) * rng.choice((-1, 1))
            m = (
                _translate(cx + rng.uniform(-0.6, 0.6), cy + rng.uniform(-0.6, 0.6), z + full * 0.35)
                @ _rot_z(rot + rng.uniform(-0.3, 0.3))
                @ _rot_x(tilt)
                @ _scale(sx * rng.uniform(0.5, 0.8), sy * 0.55, 0.18)
            )
            b.box_m(m, roof)
        _rubble(b, rng, cx, cy, z, sx * 0.4, sy * 0.4, rng.randint(3, 7), [wall, roof])

    elif cell.kind == "tower":
        rad = rng.uniform(1.6, 2.1)
        wall = b.mat(COL["walls"][cell.wall_color])
        b.box(cx, cy, z, rad * 2.4, rad * 2.4, 0.6, wall)
        if rng.random() < 0.4:
            # 倒れた塔：根元から横向きに伸びて、道にはみ出す
            b.cylinder(cx, cy, z + 0.6, rad, rng.uniform(1.0, 2.0), wall, segments=10)
            ang = rng.uniform(0, 2 * math.pi)
            length = rng.uniform(5.0, 8.0)
            x1, y1 = rotate(length, 0, ang)
            x0, y0 = rotate(rad + 0.5, 0, ang)
            b.pipe((cx + x0, cy + y0, z + rad * 0.8), (cx + x1, cy + y1, z + rad * 0.8), rad * 0.9, wall, segments=10)
        else:
            hgt = rng.uniform(2.0, 5.0)
            b.cylinder(cx, cy, z + 0.6, rad, hgt, wall, segments=10)
            # 上から見て中が空洞に見えるよう、切り口に暗い円を重ねる
            b.cylinder(cx, cy, z + 0.6 + hgt - 0.03, rad - 0.35, 0.06, b.mat(COL["inner"]), segments=10)
        _rubble(b, rng, cx, cy, z, LOT * 0.4, LOT * 0.4, rng.randint(3, 6), [wall, b.mat(shade(ROOF_COLORS[cell.roof_color], 0.8))])

    elif cell.kind == "tree":
        t = rng.uniform(1.8, 2.6)  # 手入れされずに大きく育った木
        b.cylinder(cx, cy, z, 0.25, 2.0, b.mat(COL["trunk"]), segments=6)
        b.sphere(cx, cy, z + 2.0 + t * 0.6, t, b.mat(rng.choice(COL["leaf"])), squash=0.8)

    elif cell.kind == "park":
        for _ in range(rng.randint(3, 6)):
            x, y = cx + rng.uniform(-2.4, 2.4), cy + rng.uniform(-2.4, 2.4)
            r = rng.uniform(0.8, 1.6)
            b.sphere(x, y, z + r * 0.5, r, b.mat(rng.choice(COL["leaf"])), squash=0.7)

    elif cell.kind == "empty":
        _crater(b, rng, cx, cy, z, rng.uniform(1.8, 2.6))


def _ruined_walls(b, rng, cx, cy, z, sx, sy, full, wall, rot) -> None:
    """屋根の落ちた家の壁。4 辺をそれぞれ 2〜3 つに分け、高さをばらばらに、ときどき無くす"""
    t = 0.3
    b.box(cx, cy, z, sx - t, sy - t, 0.04, b.mat(COL["inner"], 1.0), rot)
    for side in range(4):
        horiz = side < 2
        span = sx if horiz else sy
        n = rng.randint(2, 3)
        for k in range(n):
            if rng.random() < 0.22:
                continue
            u = -span / 2 + (k + 0.5) * span / n
            if horiz:
                ox, oy, w, l = u, (sy / 2 - t / 2) * (1 if side == 0 else -1), span / n, t
            else:
                ox, oy, w, l = (sx / 2 - t / 2) * (1 if side == 2 else -1), u, t, span / n
            rx, ry = rotate(ox, oy, rot)
            b.box(cx + rx, cy + ry, z, w, l, full * rng.uniform(0.25, 1.0), wall, rot)


def _rubble(b, rng, cx, cy, z, rx, ry, n, mats) -> None:
    for _ in range(n):
        s = rng.uniform(0.3, 0.9)
        b.box(
            cx + rng.uniform(-rx, rx),
            cy + rng.uniform(-ry, ry),
            z,
            s,
            s * rng.uniform(0.6, 1.4),
            rng.uniform(0.2, 0.5),
            rng.choice(mats) if rng.random() < 0.5 else b.mat(rng.choice(COL["rubble"]), 1.0),
            rng.uniform(0, math.pi),
        )


def _crater(b, rng, x, y, z, r) -> None:
    """爆発の跡：暗いくぼみと、ふちに飛び散ったがれき"""
    b.cylinder(x, y, z, r, 0.03, b.mat(COL["crater"], 1.0), segments=14)
    b.cylinder(x, y, z, r * 0.6, 0.035, b.mat(shade(COL["crater"], 0.7), 1.0), segments=12)
    for i in range(rng.randint(4, 8)):
        a = rng.uniform(0, 2 * math.pi)
        d = r * rng.uniform(0.9, 1.3)
        ox, oy = rotate(d, 0, a)
        s = rng.uniform(0.25, 0.6)
        b.box(x + ox, y + oy, z, s, s, rng.uniform(0.15, 0.35), b.mat(rng.choice(COL["rubble"]), 1.0), a)


# 行列の小道具（Blender の mathutils を使うので、組み立てのときだけ読み込む）
def _translate(x, y, z):
    from mathutils import Matrix

    return Matrix.Translation((x, y, z))


def _rot_z(a):
    from mathutils import Matrix

    return Matrix.Rotation(a, 4, "Z")


def _rot_x(a):
    from mathutils import Matrix

    return Matrix.Rotation(a, 4, "X")


def _scale(sx, sy, sz):
    from mathutils import Matrix

    return Matrix.Diagonal((sx, sy, sz, 1))
