#!/usr/bin/env python3
"""Przyklad 3: WayNet (analiza, bliskie punkty, sciezka) oraz presety swiatel (tworzenie i zastosowanie)."""
import argparse
from zb_client import ZenBridge

ap = argparse.ArgumentParser()
ap.add_argument("--exe", required=True)
ap.add_argument("--world", required=True)
args = ap.parse_args()

with ZenBridge(args.exe) as zb:
    ses = zb.call("open_world", path=args.world)["session"]
    print("analiza WayNet:", zb.call("waynet_analysis", session=ses, limit=5))
    print("bliskie punkty:", zb.call("find_close_waypoints", session=ses, tolerance=2.0, limit=5))
    zb.call("begin_edit", session=ses)
    a = zb.call("add_waypoint", session=ses, name="WP_EXAMPLE_A", position=[0, 0, 0], direction=[1, 0, 0])
    b = zb.call("add_waypoint", session=ses, name="WP_EXAMPLE_B", position=[500, 0, 0], direction=[1, 0, 0])
    zb.call("connect_waypoints", session=ses, a="WP_EXAMPLE_A", b="WP_EXAMPLE_B")
    print("sciezka A->B:", zb.call("waypoint_path", session=ses, **{"from": "WP_EXAMPLE_A", "to": "WP_EXAMPLE_B"}))
    # Preset swiatla: biblioteka ZenBridge; zastosowanie ustawia pola swiatel jednym poleceniem.
    zb.call("light_preset_create", session=ses, name="EXAMPLE_TORCH", overrides={"range": 900, "color": [255, 160, 60, 255]})
    lights = [zb.call("add_object", session=ses, type="zCVobLight", name=f"EXAMPLE_L{i}", position=[i * 100, 200, 0])["id"] for i in range(3)]
    for lid in lights:
        zb.call("set_property", session=ses, id=lid, field="preset", value="EXAMPLE_TORCH")
    print("zastosowanie presetu:", zb.call("light_preset_apply", session=ses, name="EXAMPLE_TORCH"))
    zb.call("rollback_edit", session=ses)  # przyklad nie zmienia swiata
    zb.call("close_world", session=ses)
