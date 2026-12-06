"""仮の部品をプログラムで作る（古い版の部品 FBX がすぐには用意できないため）。

古い版は家ごとに FBX を読み込み→結合→書き出し、を 100 回くり返していたが、
ここでは 1 つのメッシュに全部の形を足していく（速い・マテリアルが増えない）。
マテリアルは色ごとに 1 つだけ作り、面ごとに番号で割り当てる。

座標は Blender の向き（x 右・y 奥・z 上）。地図の「行 0 が上」は y の大きい側に置く（真上から見て画像の上になる）。
"""

from __future__ import annotations

import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from townmap import LOT, Cell, TownMap

# 色（真上から見て形が分かるよう屋根ははっきり、地面は落ち着いた色。ゲーム側でさらに暗くする前提）
ROOF_COLORS = [
    (0.20, 0.27, 0.40),  # 青
    (0.45, 0.22, 0.20),  # 赤茶
    (0.22, 0.40, 0.26),  # 緑
    (0.30, 0.30, 0.32),  # 灰
    (0.62, 0.38, 0.30),  # サーモン（古い背景の塔の屋根）
    (0.42, 0.33, 0.20),  # こげ茶
]
WALL_COLORS = [
    (0.70, 0.66, 0.58),  # ベージュ
    (0.62, 0.62, 0.64),  # 明るい灰
    (0.55, 0.50, 0.46),  # 灰茶
    (0.72, 0.70, 0.66),  # 白っぽい
]
COLORS = {
    "road": (0.16, 0.17, 0.19),
    "lot": (0.55, 0.42, 0.37),  # 区画の地面（古い背景の赤茶の地面）
    "empty": (0.40, 0.33, 0.24),  # 空き地の土
    "grass": (0.20, 0.32, 0.18),
    "leaf": [(0.16, 0.34, 0.16), (0.22, 0.40, 0.18), (0.14, 0.28, 0.17)],
    "trunk": (0.30, 0.22, 0.15),
    "tank": (0.62, 0.62, 0.60),
    "path": (0.60, 0.55, 0.45),
}


class MeshBuilder:
    """形を 1 つの bmesh に足していく。mat(色) で色ごとのマテリアル番号を返す"""

    def __init__(self) -> None:
        self.bm = bmesh.new()
        self.materials: list[bpy.types.Material] = []
        self._mat_index: dict[tuple, int] = {}

    def mat(self, color: tuple[float, float, float], roughness: float = 0.8) -> int:
        key = (round(color[0], 3), round(color[1], 3), round(color[2], 3), roughness)
        if key not in self._mat_index:
            m = bpy.data.materials.new(f"col_{len(self.materials):02d}")
            m.use_nodes = True
            bsdf = m.node_tree.nodes.get("Principled BSDF")
            bsdf.inputs["Base Color"].default_value = (*color, 1.0)
            bsdf.inputs["Roughness"].default_value = roughness
            m.diffuse_color = (*color, 1.0)  # Workbench（素早い確認用）でも同じ色に見えるように
            self._mat_index[key] = len(self.materials)
            self.materials.append(m)
        return self._mat_index[key]

    def _assign(self, verts, mi: int) -> None:
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = mi

    def box(self, cx, cy, z0, sx, sy, sz, mi, rot=0.0) -> None:
        """底面の中心 (cx, cy, z0)、大きさ (sx, sy, sz) の箱"""
        m = Matrix.Translation((cx, cy, z0 + sz / 2)) @ Matrix.Rotation(rot, 4, "Z") @ Matrix.Diagonal((sx, sy, sz, 1))
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        self._assign(r["verts"], mi)

    def cylinder(self, cx, cy, z0, radius, height, mi, segments=12, radius_top=None) -> None:
        """底面の中心 (cx, cy, z0) の円柱（radius_top=0 で円すい）"""
        rt = radius if radius_top is None else radius_top
        m = Matrix.Translation((cx, cy, z0 + height / 2))
        r = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segments, radius1=radius, radius2=rt, depth=height, matrix=m
        )
        self._assign(r["verts"], mi)

    def sphere(self, cx, cy, cz, radius, mi, squash=1.0) -> None:
        m = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((radius, radius, radius * squash, 1))
        r = bmesh.ops.create_uvsphere(self.bm, u_segments=10, v_segments=6, radius=1.0, matrix=m)
        self._assign(r["verts"], mi)

    def gable_roof(self, cx, cy, z0, sx, sy, h, mi, rot=0.0, overhang=0.3) -> None:
        """切妻屋根（三角の屋根）。棟は x 方向"""
        hx, hy = sx / 2 + overhang, sy / 2 + overhang
        rm = Matrix.Rotation(rot, 4, "Z")
        pts = [(-hx, -hy, 0), (hx, -hy, 0), (hx, hy, 0), (-hx, hy, 0), (-hx, 0, h), (hx, 0, h)]
        v = [self.bm.verts.new(Vector((cx, cy, z0)) + rm @ Vector(p)) for p in pts]
        faces = [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)]
        for f in faces:
            self.bm.faces.new([v[i] for i in f]).material_index = mi

    def hip_roof(self, cx, cy, z0, sx, sy, h, mi, rot=0.0, overhang=0.3) -> None:
        """寄棟屋根（四方に傾いた屋根）。棟は x 方向で、長さは差の分だけ"""
        hx, hy = sx / 2 + overhang, sy / 2 + overhang
        ridge = max(hx - hy, 0.0)
        rm = Matrix.Rotation(rot, 4, "Z")
        pts = [(-hx, -hy, 0), (hx, -hy, 0), (hx, hy, 0), (-hx, hy, 0), (-ridge, 0, h), (ridge, 0, h)]
        v = [self.bm.verts.new(Vector((cx, cy, z0)) + rm @ Vector(p)) for p in pts]
        faces = [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)]
        for f in faces:
            try:
                self.bm.faces.new([v[i] for i in f]).material_index = mi
            except ValueError:
                pass  # 正方形で棟の長さが 0 のとき、つぶれた面は作らない

    def to_object(self, name: str, collection: bpy.types.Collection) -> bpy.types.Object:
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.materials:
            me.materials.append(m)
        ob = bpy.data.objects.new(name, me)
        collection.objects.link(ob)
        return ob


def build_town(tm: TownMap, collection: bpy.types.Collection) -> bpy.types.Object:
    """地図どおりに街を 1 つのメッシュとして作る。左上が (0, 0)、街は y の負の向きへ伸びる"""
    b = MeshBuilder()
    W, L = tm.width, tm.length
    # 道（全体の下地）
    b.box(W / 2, -L / 2, -0.1, W, L, 0.1, b.mat(COLORS["road"], 0.95))

    for r, row in enumerate(tm.cells):
        y_top = -tm.row_y(r)
        h = tm.row_heights[r]
        for c, cell in enumerate(row):
            if cell.kind == "road":
                continue
            x0 = tm.col_x(c)
            w = tm.col_widths[c]
            cx, cy = x0 + w / 2, y_top - h / 2
            _build_cell(b, cell, cx, cy)
    return b.to_object("Town", collection)


def _build_cell(b: MeshBuilder, cell: Cell, cx: float, cy: float) -> None:
    rng = random.Random(cell.seed)
    rot = cell.rot * math.pi / 2
    ground = {"empty": "empty", "park": "grass"}.get(cell.kind, "lot")
    # 区画の地面（道より少し高い）。マスいっぱいに敷いて、隣どうしでつながって見えるようにする
    b.box(cx, cy, 0.0, LOT, LOT, 0.12, b.mat(COLORS[ground]))
    z = 0.12

    if cell.kind in ("house", "shop"):
        big = cell.kind == "shop"
        sx = rng.uniform(4.6, 5.4) if big else rng.uniform(3.4, 4.6)
        sy = rng.uniform(4.0, 5.0) if big else rng.uniform(3.0, 4.0)
        hgt = cell.floors * 2.8
        # 少しずらして、きっちり並びすぎないようにする
        ox = rng.uniform(-0.3, 0.3)
        oy = rng.uniform(-0.3, 0.3)
        wall = b.mat(WALL_COLORS[cell.wall_color])
        roof = b.mat(ROOF_COLORS[cell.roof_color], 0.6)
        b.box(cx + ox, cy + oy, z, sx, sy, hgt, wall, rot)
        top = z + hgt
        if cell.roof == "gable":
            b.gable_roof(cx + ox, cy + oy, top, sx, sy, rng.uniform(1.2, 1.8), roof, rot)
        elif cell.roof == "hip":
            b.hip_roof(cx + ox, cy + oy, top, sx, sy, rng.uniform(1.0, 1.5), roof, rot)
        else:
            # 平らな屋上：屋根の色の板＋縁
            b.box(cx + ox, cy + oy, top, sx, sy, 0.25, wall, rot)
            b.box(cx + ox, cy + oy, top, sx - 0.5, sy - 0.5, 0.3, roof, rot)
            if big and rng.random() < 0.6:
                # 屋上の機械室
                b.box(cx + ox + rng.uniform(-1, 1), cy + oy + rng.uniform(-1, 1), top + 0.3, 1.4, 1.2, 1.0, wall, rot)
        if cell.tank:
            # 給水タンク（古い版の部品にあった）。建物の角の外側に置く
            tx = cx + (LOT / 2 - 0.8) * rng.choice((-1, 1))
            ty = cy + (LOT / 2 - 0.8) * rng.choice((-1, 1))
            tank = b.mat(COLORS["tank"], 0.4)
            b.cylinder(tx, ty, z, 0.6, 1.0, tank)
            b.sphere(tx, ty, z + 1.0, 0.6, tank, squash=0.5)

    elif cell.kind == "tower":
        rad = rng.uniform(1.6, 2.1)
        hgt = rng.uniform(6.0, 9.0)
        wall = b.mat(WALL_COLORS[cell.wall_color])
        b.box(cx, cy, z, rad * 2.4, rad * 2.4, 0.6, wall)  # 台座
        b.cylinder(cx, cy, z + 0.6, rad, hgt, wall, segments=10)
        b.cylinder(cx, cy, z + 0.6 + hgt, rad + 0.3, rad * 1.6, b.mat(ROOF_COLORS[cell.roof_color], 0.6), segments=10, radius_top=0.0)

    elif cell.kind == "tree":
        _tree(b, rng, cx, cy, z)

    elif cell.kind == "park":
        # 小道と木を数本
        b.box(cx, cy, z, LOT, 1.0, 0.03, b.mat(COLORS["path"]), rng.choice((0.0, math.pi / 2)))
        for _ in range(rng.randint(1, 3)):
            _tree(b, rng, cx + rng.uniform(-2, 2), cy + rng.uniform(-2, 2), z)

    elif cell.kind == "empty":
        # 空き地：がれきの小さな箱をいくつか
        for _ in range(rng.randint(0, 3)):
            b.box(cx + rng.uniform(-2, 2), cy + rng.uniform(-2, 2), z, rng.uniform(0.4, 1.0), rng.uniform(0.4, 1.0), rng.uniform(0.2, 0.5), b.mat(COLORS["path"]), rng.uniform(0, math.pi))


def _tree(b: MeshBuilder, rng: random.Random, x: float, y: float, z: float) -> None:
    r = rng.uniform(1.0, 1.6)
    b.cylinder(x, y, z, 0.18, 1.2, b.mat(COLORS["trunk"]), segments=6)
    b.sphere(x, y, z + 1.2 + r * 0.8, r, b.mat(rng.choice(COLORS["leaf"])), squash=0.85)
