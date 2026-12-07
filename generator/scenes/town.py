"""住宅街（段階1 で作った townmap.py・parts.py をそのまま使う）"""

from __future__ import annotations

import parts
import townmap

LABEL = "住宅街"


def generate(seed: int, width: float, length: float) -> townmap.TownMap:
    return townmap.generate(seed, width, length)


def build(plan: townmap.TownMap, collection) -> None:
    parts.build_town(plan, collection)
