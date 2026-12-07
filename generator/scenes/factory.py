"""工場地帯。

- 太い道（5m）で大きな区画（14〜26m）に分け、区画ごとに 1 つの施設を置く
- 施設: のこぎり屋根の工場・倉庫・タンク群・煙突のある工場・コンテナ置き場・配管のある資材置き場
- 縦の道の 1 本は線路にする（上下にずっと続くので、スクロールの流れが分かりやすい）
"""

from __future__ import annotations

import math
import random

from .common import ScenePlan, periodic_steps

LABEL = "工場地帯"
LIGHT = {"world": (0.60, 0.62, 0.66), "world_strength": 0.5, "sun": 2.2}

ROAD = 5.0
RAIL = 7.0
BLOCK_MIN, BLOCK_MAX = 14, 26
MARGIN = 1.5  # 区画の端から施設までのすき間
SLAB = 0.15  # 区画のコンクリートの厚み

KIND_WEIGHTS = {"hall": 28, "warehouse": 18, "tanks": 16, "chimney": 12, "containers": 14, "yard": 12}

COL = {
    "asphalt": (0.15, 0.15, 0.16),
    "slab": (0.42, 0.42, 0.40),
    "slab2": (0.36, 0.36, 0.35),
    "line": (0.70, 0.68, 0.60),
    "gravel": (0.33, 0.31, 0.29),
    "sleeper": (0.25, 0.20, 0.16),
    "rail": (0.55, 0.55, 0.57),
    "walls": [(0.56, 0.56, 0.54), (0.48, 0.50, 0.52), (0.60, 0.57, 0.50), (0.45, 0.43, 0.40)],
    "roofs": [(0.24, 0.37, 0.39), (0.31, 0.35, 0.42), (0.44, 0.28, 0.20), (0.60, 0.61, 0.60), (0.38, 0.40, 0.38)],
    "tank": [(0.74, 0.74, 0.71), (0.62, 0.64, 0.66), (0.55, 0.48, 0.36)],
    "red": (0.55, 0.16, 0.13),
    "white": (0.78, 0.78, 0.76),
    "pipe": [(0.58, 0.52, 0.30), (0.50, 0.52, 0.55), (0.35, 0.45, 0.50)],
    "containers": [(0.50, 0.20, 0.15), (0.18, 0.30, 0.48), (0.22, 0.38, 0.28), (0.58, 0.46, 0.20), (0.45, 0.45, 0.45), (0.62, 0.60, 0.56)],
    "truck": (0.70, 0.70, 0.68),
}


def _lanes(rng: random.Random, target: float, start_with_road: bool) -> list[list]:
    """道（R）と区画（B）の並び。最後は区画で終える（縦にループしても道の並びが崩れない）"""
    out: list[list] = []
    total = 0.0
    while total < target:
        if start_with_road or out:
            out.append(["R", ROAD])
            total += ROAD
        s = float(rng.randint(BLOCK_MIN, BLOCK_MAX))
        remain = target - total
        if remain - s < ROAD + BLOCK_MIN:
            # この後にもう 1 区画入らないなら、この区画で終わるように大きさを合わせる（めやすから大きく外れないように）
            s = float(min(BLOCK_MAX + 8, max(BLOCK_MIN, round(remain))))
        out.append(["B", s])
        total += s
    return out


def generate(seed: int, width: float, length: float) -> ScenePlan:
    rng = random.Random(seed)
    cols = _lanes(rng, width, start_with_road=False)
    rows = _lanes(rng, length, start_with_road=True)
    roads = [i for i, (k, _) in enumerate(cols) if k == "R"]
    if roads:
        cols[rng.choice(roads)] = ["T", RAIL]  # 縦の道の 1 本を線路に

    kinds, weights = list(KIND_WEIGHTS), list(KIND_WEIGHTS.values())
    blocks = []
    y = 0.0
    for rk, rh in rows:
        x = 0.0
        for ck, cw in cols:
            if rk == "B" and ck == "B":
                blocks.append(
                    {
                        "kind": rng.choices(kinds, weights)[0],
                        "x": x,
                        "y": -y,
                        "w": cw,
                        "h": rh,
                        "seed": rng.randrange(1 << 30),
                    }
                )
            x += cw
        y += rh
    return ScenePlan(
        "factory",
        seed,
        sum(w for _, w in cols),
        sum(h for _, h in rows),
        {"cols": cols, "rows": rows, "blocks": blocks},
    )


def build(plan: ScenePlan, collection) -> None:
    from parts import MeshBuilder

    b = MeshBuilder()
    W, L = plan.width, plan.length
    d = plan.data
    b.box(W / 2, -L / 2, -0.1, W, L, 0.1, b.mat(COL["asphalt"], 0.95))

    # 縦の道の中央線（破線）と線路
    x = 0.0
    line = b.mat(COL["line"], 0.9)
    for k, w in d["cols"]:
        cx = x + w / 2
        if k == "R":
            for y in periodic_steps(L, 6.0):
                b.box(cx, y - 1.5, 0.0, 0.18, 3.0, 0.02, line)
        elif k == "T":
            _rail(b, cx, w, L)
        x += w
    # 横の道の中央線
    y = 0.0
    for k, h in d["rows"]:
        if k == "R":
            cy = -(y + h / 2)
            for x in periodic_steps(W, 6.0):
                b.box(-x + 1.5, cy, 0.0, 3.0, 0.18, 0.02, line)  # x は 0 〜 -W なので符号を戻す
        y += h

    for blk in d["blocks"]:
        rng = random.Random(blk["seed"])
        cx, cy = blk["x"] + blk["w"] / 2, blk["y"] - blk["h"] / 2
        slab = COL["slab2"] if blk["kind"] in ("yard", "containers") else COL["slab"]
        b.box(cx, cy, 0.0, blk["w"], blk["h"], SLAB, b.mat(slab, 0.95))
        BUILDERS[blk["kind"]](b, rng, cx, cy, blk["w"] - 2 * MARGIN, blk["h"] - 2 * MARGIN)
    b.to_object("Factory", collection)


def _rail(b, cx: float, w: float, L: float) -> None:
    """線路（砂利の上に複線）"""
    b.box(cx, -L / 2, 0.0, w - 0.6, L, 0.12, b.mat(COL["gravel"], 1.0))
    sleeper, rail = b.mat(COL["sleeper"]), b.mat(COL["rail"], 0.3)
    for tx in (cx - 1.7, cx + 1.7):
        for y in periodic_steps(L, 0.9):
            b.box(tx, y - 0.45, 0.12, 2.4, 0.25, 0.1, sleeper)
        for rx in (tx - 0.72, tx + 0.72):
            b.box(rx, -L / 2, 0.22, 0.1, L, 0.12, rail)


def _hall(b, rng, cx, cy, sx, sy) -> None:
    """のこぎり屋根の大きな工場"""
    z = SLAB
    h = rng.uniform(6.0, 10.0)
    b.box(cx, cy, z, sx, sy, h, b.mat(rng.choice(COL["walls"])))
    roof = b.mat(rng.choice(COL["roofs"]), 0.5)
    # 歯は長い辺の向きに並べる
    if sy >= sx:
        teeth = max(2, round(sy / rng.uniform(3.0, 4.5)))
        b.sawtooth_roof(cx, cy, z + h, sx, sy, rng.uniform(1.2, 2.0), teeth, roof)
    else:
        teeth = max(2, round(sx / rng.uniform(3.0, 4.5)))
        b.sawtooth_roof(cx, cy, z + h, sy, sx, rng.uniform(1.2, 2.0), teeth, roof, rot=math.pi / 2)
    # 屋上の換気口
    vent = b.mat(COL["white"], 0.5)
    for _ in range(rng.randint(0, 4)):
        b.cylinder(cx + rng.uniform(-sx, sx) * 0.4, cy + rng.uniform(-sy, sy) * 0.4, z + h, 0.5, 2.6, vent, segments=8)


def _warehouse(b, rng, cx, cy, sx, sy) -> None:
    """倉庫（1〜3 棟、ゆるい切妻屋根）。長い辺の向きに並べる"""
    z = SLAB
    n = rng.randint(1, 3)
    along_y = sy >= sx
    gap = 2.0
    for i in range(n):
        if along_y:
            w, l = sx, (sy - gap * (n - 1)) / n
            bx, by = cx, cy + sy / 2 - l / 2 - i * (l + gap)
        else:
            w, l = (sx - gap * (n - 1)) / n, sy
            bx, by = cx - sx / 2 + w / 2 + i * (w + gap), cy
        h = rng.uniform(5.0, 8.0)
        b.box(bx, by, z, w, l, h, b.mat(rng.choice(COL["walls"])))
        roof = b.mat(rng.choice(COL["roofs"]), 0.5)
        # 棟は長い辺の向き（gable_roof の棟は x 方向なので、縦長なら 90 度回す）
        if l >= w:
            b.gable_roof(bx, by, z + h, l, w, rng.uniform(0.8, 1.4), roof, rot=math.pi / 2, overhang=0.2)
        else:
            b.gable_roof(bx, by, z + h, w, l, rng.uniform(0.8, 1.4), roof, overhang=0.2)


def _tanks(b, rng, cx, cy, sx, sy) -> None:
    """丸いタンクを格子に並べ、まわりを低い防油堤で囲む"""
    z = SLAB
    r = rng.uniform(2.6, 4.2)
    gap = 1.6
    nx = max(1, int((sx - gap) // (2 * r + gap)))
    ny = max(1, int((sy - gap) // (2 * r + gap)))
    r = min(r, (sx - gap) / nx / 2 - gap / 2, (sy - gap) / ny / 2 - gap / 2)
    col = b.mat(rng.choice(COL["tank"]), 0.35)
    h = rng.uniform(5.0, 9.0)
    for i in range(nx):
        for j in range(ny):
            tx = cx - sx / 2 + (i + 0.5) * sx / nx
            ty = cy - sy / 2 + (j + 0.5) * sy / ny
            b.cylinder(tx, ty, z, r, h, col, segments=20)
            b.sphere(tx, ty, z + h, r * 0.98, col, squash=0.18)
    dike = b.mat(COL["slab"], 0.9)
    for ox, oy, w, l in ((0, sy / 2, sx, 0.4), (0, -sy / 2, sx, 0.4), (sx / 2, 0, 0.4, sy), (-sx / 2, 0, 0.4, sy)):
        b.box(cx + ox, cy + oy, z, w, l, 0.8, dike)


def _chimney(b, rng, cx, cy, sx, sy) -> None:
    """煙突のある工場（紅白の煙突は影が長く伸びて、高さが分かりやすい）"""
    z = SLAB
    along_y = sy >= sx
    if along_y:
        bw, bl = sx, sy * 0.6
        bx, by = cx, cy + sy / 2 - bl / 2
        stack_area = (cx, cy - sy / 2 + sy * 0.2, sx * 0.8, sy * 0.3)
    else:
        bw, bl = sx * 0.6, sy
        bx, by = cx - sx / 2 + bw / 2, cy
        stack_area = (cx + sx / 2 - sx * 0.2, cy, sx * 0.3, sy * 0.8)
    h = rng.uniform(7.0, 11.0)
    b.box(bx, by, z, bw, bl, h, b.mat(rng.choice(COL["walls"])))
    b.box(bx, by, z + h, bw - 1.0, bl - 1.0, 0.3, b.mat(rng.choice(COL["roofs"]), 0.5))
    red, white = b.mat(COL["red"], 0.6), b.mat(COL["white"], 0.6)
    ax, ay, aw, al = stack_area
    n = rng.randint(1, 3)
    for i in range(n):
        t = (i + 0.5) / n - 0.5
        sx_, sy_ = (ax + t * aw, ay) if along_y else (ax, ay + t * al)
        rad = rng.uniform(0.9, 1.4)
        hgt = rng.uniform(20.0, 30.0)
        band = 4.0
        k = 0
        zz = z
        while zz < z + hgt:
            seg = min(band, z + hgt - zz)
            b.cylinder(sx_, sy_, zz, rad, seg, red if k % 2 else white, segments=12)
            zz += seg
            k += 1
    # 小さな付属の建物
    b.box(ax + rng.uniform(-1, 1), ay + rng.uniform(-1, 1), z, 3.0, 3.0, 3.0, b.mat(rng.choice(COL["walls"])))


def _containers(b, rng, cx, cy, sx, sy) -> None:
    """コンテナ置き場（6m のコンテナを列にして、1〜3 段に積む）"""
    z = SLAB
    cw, cl, ch = 2.5, 6.1, 2.6
    along_y = sy >= sx
    # コンテナの長い辺は区画の長い辺に合わせる
    span_w, span_l = (sx, sy) if along_y else (sy, sx)
    nw = max(1, int(span_w // (cw + 0.4)))
    nl = max(1, int(span_l // (cl + 1.2)))
    for i in range(nw):
        if rng.random() < 0.15:
            continue  # 空いた列
        for j in range(nl):
            if rng.random() < 0.12:
                continue
            u = -span_w / 2 + (i + 0.5) * span_w / nw
            v = -span_l / 2 + (j + 0.5) * span_l / nl
            px, py = (cx + u, cy + v) if along_y else (cx + v, cy + u)
            w, l = (cw, cl) if along_y else (cl, cw)
            for s in range(rng.choice((1, 1, 2, 2, 3))):
                b.box(px, py, z + s * ch, w, l, ch, b.mat(rng.choice(COL["containers"]), 0.6))


def _yard(b, rng, cx, cy, sx, sy) -> None:
    """資材置き場：配管の架台・小屋・トラック"""
    z = SLAB
    along_y = sy >= sx
    n = rng.randint(3, 6)
    zz = rng.uniform(3.0, 4.5)
    post = b.mat(COL["walls"][1])
    if along_y:
        px = cx + rng.uniform(-sx, sx) * 0.25
        for y in [cy - sy / 2 + k * 6 for k in range(int(sy // 6) + 1)]:
            b.box(px, y, z, n * 0.6 + 0.6, 0.3, zz, post)
        for i in range(n):
            x = px - (n - 1) * 0.3 + i * 0.6
            b.pipe((x, cy + sy / 2, z + zz + 0.25), (x, cy - sy / 2, z + zz + 0.25), 0.25, b.mat(rng.choice(COL["pipe"]), 0.4))
    else:
        py = cy + rng.uniform(-sy, sy) * 0.25
        for x in [cx - sx / 2 + k * 6 for k in range(int(sx // 6) + 1)]:
            b.box(x, py, z, 0.3, n * 0.6 + 0.6, zz, post)
        for i in range(n):
            y = py - (n - 1) * 0.3 + i * 0.6
            b.pipe((cx - sx / 2, y, z + zz + 0.25), (cx + sx / 2, y, z + zz + 0.25), 0.25, b.mat(rng.choice(COL["pipe"]), 0.4))
    # 小屋とトラック・資材の山
    for _ in range(rng.randint(1, 3)):
        b.box(cx + rng.uniform(-sx, sx) * 0.35, cy + rng.uniform(-sy, sy) * 0.35, z, rng.uniform(3, 5), rng.uniform(3, 5), rng.uniform(2.5, 3.5), b.mat(rng.choice(COL["walls"])))
    for _ in range(rng.randint(0, 3)):
        tx, ty = cx + rng.uniform(-sx, sx) * 0.4, cy + rng.uniform(-sy, sy) * 0.4
        rot = rng.choice((0.0, math.pi / 2))
        b.box(tx, ty, z, 2.2, 5.5, 2.4, b.mat(COL["truck"], 0.5), rot)
    for _ in range(rng.randint(0, 4)):
        b.box(cx + rng.uniform(-sx, sx) * 0.4, cy + rng.uniform(-sy, sy) * 0.4, z, rng.uniform(1, 2.5), rng.uniform(1, 2.5), rng.uniform(0.5, 1.2), b.mat(COL["gravel"], 1.0), rng.uniform(0, math.pi))


BUILDERS = {
    "hall": _hall,
    "warehouse": _warehouse,
    "tanks": _tanks,
    "chimney": _chimney,
    "containers": _containers,
    "yard": _yard,
}
