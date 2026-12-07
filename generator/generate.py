"""街を自動生成して、真上から撮った縦長の背景画像を出力する（段階1）。

使い方（画面なし）:
    blender -b --factory-startup -P generator/generate.py -- --seed 42 --out out
    blender -b --factory-startup -P generator/generate.py -- --scene forest --seed 3

主な指定:
    --scene S       場面: town（住宅街、既定）/ forest（森と川）/ factory（工場地帯）/ ruins（廃墟の街）
    --seed N        乱数の種（同じ種なら同じ街）。既定 1
    --width M       街の幅のめやす（m）。既定 72
    --length M      街の長さのめやす（m）。既定 288
    --ppm N         1m を何ピクセルで撮るか。既定 15（幅 72m なら約 1080px）
    --engine E      eevee（既定）/ workbench（素早い確認用）/ cycles
    --samples N     eevee・cycles のサンプル数。既定 32
    --out DIR       出力先。既定 out
    --name NAME     出力ファイル名の頭。既定 <scene>_<seed>
    --save-blend    確認用に .blend も保存する

出力:
    <name>.png       背景画像（上端と下端がつながる＝縦にループできる）
    <name>.map.json  設計図（区画・道・何をどこに置いたか）
    <name>.meta.json 画像の大きさ・街の大きさ（m）・種など

Blender 4.4 と 5.0 のどちらでも動くように書いている（Eevee の名前が版で違うところだけ吸収）。
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time

import bpy

# このファイルと同じフォルダの townmap.py・parts.py を読めるようにする（-P で実行すると自動では入らない）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import scenes  # noqa: E402


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="街の背景画像を生成する")
    p.add_argument("--scene", choices=list(scenes.SCENES), default="town")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--width", type=float, default=72.0)
    p.add_argument("--length", type=float, default=288.0)
    p.add_argument("--ppm", type=float, default=15.0)
    p.add_argument("--engine", choices=["eevee", "workbench", "cycles"], default="eevee")
    p.add_argument("--samples", type=int, default=32)
    p.add_argument("--out", default="out")
    p.add_argument("--name", default=None)
    p.add_argument("--save-blend", action="store_true")
    return p.parse_args(argv)


def clear_scene() -> bpy.types.Scene:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def setup_tiling(scene: bpy.types.Scene, tile: bpy.types.Collection, length: float) -> None:
    """同じ街を上下にもう 1 つずつ並べる（コレクションのインスタンス）。
    端の家の影がとなりにかかる分まで同じになるので、撮った画像の上端と下端がぴったりつながる"""
    for i, dy in enumerate((length, -length)):
        inst = bpy.data.objects.new(f"TownCopy{i}", None)
        inst.instance_type = "COLLECTION"
        inst.instance_collection = tile
        inst.location = (0.0, dy, 0.0)
        scene.collection.objects.link(inst)


def setup_camera(scene: bpy.types.Scene, width: float, length: float, ppm: float) -> None:
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.type = "ORTHO"
    cam_data.sensor_fit = "VERTICAL"
    cam_data.ortho_scale = length
    cam_data.clip_start = 1.0
    cam_data.clip_end = 500.0
    cam = bpy.data.objects.new("Camera", cam_data)
    # 回転なしのカメラは真下（-Z）を向き、画像の上が +Y になる
    cam.location = (width / 2, -length / 2, 200.0)
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.resolution_x = round(width * ppm)
    scene.render.resolution_y = round(length * ppm)
    scene.render.resolution_percentage = 100


def setup_light(scene: bpy.types.Scene, light: dict | None = None) -> None:
    """光と空の色。light は場面ごとの指定（world・world_strength・sun・sun_color、省略したものは既定）"""
    light = light or {}
    sun_data = bpy.data.lights.new("Sun", "SUN")
    sun_data.energy = light.get("sun", 2.2)
    sun_data.color = light.get("sun_color", (1.0, 1.0, 1.0))
    sun_data.angle = math.radians(3)  # 影の輪郭を少しやわらかく
    sun = bpy.data.objects.new("Sun", sun_data)
    # 左上から照らして、影が右下に落ちる（真上視点で建物の高さが分かる）
    sun.rotation_euler = (math.radians(-35), math.radians(20), math.radians(-30))
    scene.collection.objects.link(sun)

    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    # 空の照り返し（影の中が真っ黒にならないように）
    bg.inputs["Color"].default_value = (*light.get("world", (0.55, 0.60, 0.70)), 1.0)
    bg.inputs["Strength"].default_value = light.get("world_strength", 0.45)
    scene.world = world


def setup_render(scene: bpy.types.Scene, engine: str, samples: int) -> None:
    if engine == "eevee":
        # 4.2〜4.x は BLENDER_EEVEE_NEXT、5.0 は BLENDER_EEVEE
        for ident in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
            try:
                scene.render.engine = ident
                break
            except TypeError:
                continue
        scene.eevee.taa_render_samples = samples
    elif engine == "cycles":
        scene.render.engine = "CYCLES"
        scene.cycles.samples = samples
    else:
        scene.render.engine = "BLENDER_WORKBENCH"
        sh = scene.display.shading
        sh.light = "STUDIO"
        sh.color_type = "MATERIAL"
        sh.show_shadows = True
    # 色が設定どおりに出るように（AgX は色が淡くなる）
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False


def main() -> None:
    args = parse_args()
    t0 = time.time()
    name = args.name or f"{args.scene}_{args.seed}"
    mod = scenes.get(args.scene)
    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)

    tm = mod.generate(args.seed, args.width, args.length)
    scene = clear_scene()
    tile = bpy.data.collections.new("TownTile")
    scene.collection.children.link(tile)
    mod.build(tm, tile)
    setup_tiling(scene, tile, tm.length)
    setup_camera(scene, tm.width, tm.length, args.ppm)
    setup_light(scene, getattr(mod, "LIGHT", None))
    setup_render(scene, args.engine, args.samples)

    png = os.path.join(out_dir, f"{name}.png")
    scene.render.filepath = png
    bpy.ops.render.render(write_still=True)

    with open(os.path.join(out_dir, f"{name}.map.json"), "w", encoding="utf-8") as f:
        f.write(tm.to_json())
    meta = {
        "scene": args.scene,
        "seed": args.seed,
        "engine": args.engine,
        "blender": bpy.app.version_string,
        "width_m": tm.width,
        "length_m": tm.length,
        "ppm": args.ppm,
        "image_w": scene.render.resolution_x,
        "image_h": scene.render.resolution_y,
        "loop_vertical": True,
    }
    with open(os.path.join(out_dir, f"{name}.meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    if args.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, f"{name}.blend"))

    print(f"[town] {png} を出力（{meta['image_w']}x{meta['image_h']}、{tm.width}m x {tm.length}m、{time.time() - t0:.1f} 秒）")


if __name__ == "__main__":
    main()
