#!/usr/bin/env python3
"""Generuje plan wyspy bez gry i podaje raport: python research/worldbuilder/gen_check.py [ziarno ...]"""
import json
import sys
import time

from wb import island
from wb.assets import Models
from wb.client import ROOT, ZenBridge

GAME = json.loads((ROOT / "config/local.zenbridge.json").read_text(encoding="utf-8"))["game_dir"]

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    with ZenBridge() as zb:
        zb.call("new_world", name=f"wbcheck{int(time.time())}")
        zb.call("asset_mount_game", game_dir=GAME)
        models = Models(zb, ROOT / "sandbox/zenbridge/exports")
        for seed in map(int, sys.argv[1:] or ["11"]):
            started = time.perf_counter()
            plan = island.generate(seed, models)
            r = {k: v for k, v in plan.report.items() if k != "interaction_points"}
            print(json.dumps(r, ensure_ascii=False, default=dict), "| ściany", len(plan.mesh.faces), "| obiekty", len(plan.ops), "| WP", len(plan.points), len(plan.edges), "|", round(time.perf_counter() - started, 1), "s", flush=True)
