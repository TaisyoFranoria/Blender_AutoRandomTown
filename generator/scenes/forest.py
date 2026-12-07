"""森と川。

- 川は上下につながるように左右にうねらせる（幅も少しずつ変わる）。岸は砂地
- 木は「茂り具合のノイズ」で林と草地（開けた所）に分ける。川べりは茂りやすい
- 針葉樹と広葉樹は別のノイズで混ぜ具合を決めるので、場所によってまとまって生える
"""

from __future__ import annotations

import random

from .common import LoopNoise, Meander, ScenePlan, jitter_points

LABEL = "森と川"
LIGHT = {"world": (0.55, 0.62, 0.70), "world_strength": 0.5, "sun": 2.4}

COL = {
    "ground": (0.17, 0.26, 0.13),
    "patch": [(0.21, 0.31, 0.15), (0.14, 0.22, 0.12), (0.25, 0.30, 0.17), (0.30, 0.27, 0.18)],
    "sand": (0.46, 0.41, 0.31),
    "water": (0.08, 0.17, 0.21),
    "rock": [(0.40, 0.40, 0.38), (0.33, 0.33, 0.32), (0.46, 0.44, 0.40)],
    "trunk": (0.28, 0.20, 0.13),
    "conifer": [(0.08, 0.20, 0.13), (0.10, 0.24, 0.15), (0.07, 0.17, 0.12)],
    "broad": [(0.18, 0.34, 0.14), (0.24, 0.39, 0.16), (0.15, 0.29, 0.13), (0.32, 0.38, 0.15)],
    "bush": (0.20, 0.33, 0.15),
}


def generate(seed: int, width: float, length: float) -> ScenePlan:
    rng = random.Random(seed)
    river = Meander(rng, length, x0=width * rng.uniform(0.35, 0.65), amp=width * rng.uniform(0.12, 0.2), width=rng.uniform(6.0, 9.0))
    dens = LoopNoise(rng, length, scale=50)
    sort = LoopNoise(rng, length, scale=80)

    trees, rocks, bushes = [], [], []
    for x, y in jitter_points(rng, width, length, 2.6):
        d = abs(x - river.x(y)) - river.w(y) / 2  # 川岸からの距離（負なら川の中）
        if d < 1.2:
            if d < -1.5 and rng.random() < 0.03:
                rocks.append({"x": round(x, 2), "y": round(y, 2), "r": round(rng.uniform(0.4, 0.9), 2), "c": rng.randrange(3)})
            continue
        n = dens(x, y) + (0.8 if d < 3.5 else 0.0)
        if n < -0.3:
            # 開けた草地：ときどき岩と茂み
            p = rng.random()
            if p < 0.04:
                rocks.append({"x": round(x, 2), "y": round(y, 2), "r": round(rng.uniform(0.5, 1.3), 2), "c": rng.randrange(3)})
            elif p < 0.12:
                bushes.append({"x": round(x, 2), "y": round(y, 2), "r": round(rng.uniform(0.6, 1.0), 2)})
            continue
        conifer = sort(x, y) + rng.gauss(0, 0.5) > 0.2
        trees.append(
            {
                "t": "conifer" if conifer else "broad",
                "x": round(x, 2),
                "y": round(y, 2),
                "r": round(rng.uniform(1.1, 1.7) if conifer else rng.uniform(1.4, 2.3), 2),
                "h": round(rng.uniform(5.0, 8.0) if conifer else rng.uniform(1.6, 2.6), 2),
                "c": rng.randrange(4),
            }
        )
    patches = [
        {"x": round(x, 2), "y": round(y, 2), "r": round(rng.uniform(3, 7), 2), "c": rng.randrange(len(COL["patch"]))}
        for x, y in jitter_points(rng, width, length, 10)
        if rng.random() < 0.6
    ]
    return ScenePlan(
        "forest",
        seed,
        width,
        length,
        {"river": river.to_dict(), "trees": trees, "rocks": rocks, "bushes": bushes, "patches": patches},
        {"river": river},
    )


def build(plan: ScenePlan, collection) -> None:
    from parts import MeshBuilder

    b = MeshBuilder()
    W, L = plan.width, plan.length
    d = plan.data
    b.box(W / 2, -L / 2, -0.1, W, L, 0.1, b.mat(COL["ground"], 0.95))
    # 草の濃淡（平たい円を少しずつ高さを変えて重ねる）
    for i, p in enumerate(d["patches"]):
        b.cylinder(p["x"], p["y"], 0.0, p["r"], 0.01 + 0.0005 * i, b.mat(COL["patch"][p["c"]], 0.95), segments=12)

    river = plan.objs["river"]
    l, r = river.edges(extra=1.4)
    b.strip(l, r, 0.06, b.mat(COL["sand"], 0.9))
    l, r = river.edges()
    b.strip(l, r, 0.08, b.mat(COL["water"], 0.12))

    for k in d["rocks"]:
        b.sphere(k["x"], k["y"], 0.0, k["r"], b.mat(COL["rock"][k["c"]], 0.8), squash=0.55)
    for k in d["bushes"]:
        b.sphere(k["x"], k["y"], k["r"] * 0.5, k["r"], b.mat(COL["bush"]), squash=0.7)
    trunk = b.mat(COL["trunk"])
    for t in d["trees"]:
        x, y, rad, h = t["x"], t["y"], t["r"], t["h"]
        if t["t"] == "conifer":
            mi = b.mat(COL["conifer"][t["c"] % 3])
            b.cylinder(x, y, 0.0, 0.2, 0.8, trunk, segments=6)
            b.cylinder(x, y, 0.6, rad, h * 0.6, mi, segments=8, radius_top=0.0)
            b.cylinder(x, y, 0.6 + h * 0.35, rad * 0.7, h * 0.6, mi, segments=8, radius_top=0.0)
        else:
            mi = b.mat(COL["broad"][t["c"]])
            b.cylinder(x, y, 0.0, 0.22, h, trunk, segments=6)
            b.sphere(x, y, h + rad * 0.7, rad, mi, squash=0.8)
    b.to_object("Forest", collection)
