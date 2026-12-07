"""場面（scene）の一覧。住宅街だけでなく、森・工場地帯・廃墟などを同じ仕組みで作る。

どの場面のモジュールも次を持つ:
    LABEL                       日本語の名前
    LIGHT                       光と空の色（省略可。generate.py の setup_light に渡す）
    generate(seed, width, length) -> 設計図（width・length・to_json() を持つ。Blender 不要）
    build(plan, collection)     設計図どおりにメッシュを作る（Blender が必要）

新しい場面を足すときは、モジュールを作ってここの SCENES に 1 行足す。
"""

from __future__ import annotations

import importlib

SCENES = {
    "town": "scenes.town",  # 住宅街（段階1）
    "forest": "scenes.forest",  # 森と川
    "factory": "scenes.factory",  # 工場地帯
    "ruins": "scenes.ruins",  # 廃墟の街
}


def get(name: str):
    return importlib.import_module(SCENES[name])
