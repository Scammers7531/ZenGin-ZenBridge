#!/usr/bin/env python3
"""Przyklad 4: zapis eksperymentalny do NOWEGO pliku (kopia zapasowa obowiazkowa, weryfikacja w osobnym procesie).

Zapis jest domyslnie wylaczony (enabled=true wymagane) i nigdy nie nadpisuje pliku zrodlowego.
"""
import argparse
import os
from zb_client import ZenBridge

ap = argparse.ArgumentParser()
ap.add_argument("--exe", required=True)
ap.add_argument("--world", required=True)
ap.add_argument("--out", required=True, help="nowy plik .ZEN (nie moze istniec)")
args = ap.parse_args()

with ZenBridge(args.exe) as zb:
    ses = zb.call("open_world", path=args.world)["session"]
    zb.call("begin_edit", session=ses)
    zb.call("add_object", session=ses, type="zCVob", name="EXAMPLE_SAVED_MARKER", position=[0, 0, 0])
    zb.call("commit_edit", session=ses)
    ok, err = zb.try_call("save_experimental", session=ses, output=args.out, enabled=False)
    print("bez enabled=true:", err.get("code"))
    saved = zb.call("save_experimental", session=ses, output=args.out, enabled=True)
    print("zapisano:", args.out, "rozmiar:", os.path.getsize(args.out))
    print("kopia zapasowa:", saved["backup"])
    print("roznice po weryfikacji:", saved["verification"]["differences"])
    # Porownanie swiata zrodlowego z zapisanym.
    cmp_ = zb.call("compare_worlds", path_a=args.world, path_b=args.out)
    print("tylko w zapisanym:", [x["key"] for x in cmp_["only_in_b"]])
    zb.call("close_world", session=ses)
