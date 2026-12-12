#!/usr/bin/env python3
"""Przyklad 1 (tylko odczyt): przeglad swiata, walidacja, WayNet i wyszukiwanie obiektow."""
import argparse
from zb_client import ZenBridge

ap = argparse.ArgumentParser()
ap.add_argument("--exe", required=True)
ap.add_argument("--world", required=True)
args = ap.parse_args()

with ZenBridge(args.exe) as zb:
    ses = zb.call("open_world", path=args.world)["session"]
    print("podsumowanie:", zb.call("world_summary", session=ses))
    valid = zb.call("validate_world", session=ses)
    print("walidacja ok:", valid["ok"], "problemy:", len(valid["issues"]))
    print("WayNet:", zb.call("waynet_summary", session=ses))
    found = zb.call("find_vobs", session=ses, limit=5)
    for o in found["objects"]:
        print(" -", o["id"], o["type"], o["name"])
    zb.call("close_world", session=ses)
