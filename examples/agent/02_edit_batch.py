#!/usr/bin/env python3
"""Przyklad 2: bezpieczna edycja - dry-run, atomowy wsad, undo/redo, zatwierdzenie.

Wzorzec dla agentow: begin_edit -> batch(dry_run) -> batch(atomic) -> sprawdz changes -> commit_edit albo rollback_edit.
"""
import argparse
from zb_client import ZenBridge

ap = argparse.ArgumentParser()
ap.add_argument("--exe", required=True)
ap.add_argument("--world", required=True)
args = ap.parse_args()

with ZenBridge(args.exe) as zb:
    ses = zb.call("open_world", path=args.world)["session"]
    zb.call("begin_edit", session=ses)
    cmds = [
        {"command": "add_object", "params": {"session": ses, "type": "zCVob", "name": "EXAMPLE_MARKER_1", "position": [0, 100, 0]}},
        {"command": "add_object", "params": {"session": ses, "type": "zCVobLight", "name": "EXAMPLE_LIGHT_1", "position": [0, 300, 0],
                                             "properties": {"range": 1500, "color": [255, 200, 120, 255]}}},
        {"command": "find_vobs", "params": {"session": ses, "name_contains": "EXAMPLE_"}},
    ]
    # 1) dry-run: tylko raport planowanych zmian, nic nie zostaje w swiecie.
    plan = zb.call("batch", session=ses, dry_run=True, commands=cmds)
    print("dry-run, planowane zmiany:", len(plan["planned_changes"]), "wycofano:", plan["rolled_back"])
    # 2) atomowo: wszystko albo nic (jeden blad cofa calosc).
    done = zb.call("batch", session=ses, atomic=True, commands=cmds)
    print("atomowo, wykonano:", done["executed"], "blad:", done["failed_index"])
    # 3) zmiana wlasciwosci z walidacja typu: zla wartosc daje kod bledu, nie awarie.
    light = done["results"][1]["result"]["id"]
    ok, err = zb.try_call("set_property", session=ses, id=light, field="range", value="duzo")
    print("zla wartosc odrzucona:", (not ok), err.get("code") if not ok else "")
    zb.call("set_property", session=ses, id=light, field="range", value=2000)
    # 4) undo/redo
    zb.call("undo", session=ses, steps=1)
    zb.call("redo", session=ses, steps=1)
    changes = zb.call("changes", session=ses)
    print("zmiany w sesji:", len(changes["changes"]))
    zb.call("commit_edit", session=ses)
    zb.call("close_world", session=ses)
