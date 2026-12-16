#!/usr/bin/env python3
"""Sprawdzenie ZB-17 i ZB-18 na dzialajacej grze: klient Pythona (`native:`) -> prawdziwa ZenBridgeNative.dll.

Wywolywany przez Invoke-NativeClientTest.ps1, gdy gra z wtyczka dziala i ma otwarty swiat testowy.
  ZB-18: polecenia i bledy przechodza przez TextFileTransport do DLL i z powrotem.
  ZB-17: save_world daje ok tylko z plikiem na dysku; zajeta nazwa -> file_exists i plik bez zmian.
"""
import argparse
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "examples", "agent"))
from zenbridge_client import connect  # noqa: E402


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", required=True)
    ap.add_argument("--worlds", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--report", required=True)
    args = ap.parse_args()

    out = os.path.join(args.worlds, args.name)
    checks = []

    def check(name, passed, detail):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})
        print("PASS" if passed else "FAIL", name, "|", detail)

    if os.path.exists(out):
        sys.exit(f"plik wyjsciowy istnieje przed testem: {out}")

    with connect("native:" + args.system, timeout=240) as zb:
        ok, res = zb.try_call("ping")
        check("zb18_ping", ok, res)

        ok, res = zb.try_call("save_world", name=args.name)
        size = os.path.getsize(out) if os.path.exists(out) else None
        check("zb17_new_name_ok", ok, res)
        check("zb17_file_exists_after_ok", size is not None and size > 0, {"size": size})
        check("zb17_reported_bytes_match", ok and res.get("bytes") == size, {"reported": res.get("bytes"), "size": size})

        before = sha256(out) if size else None
        ok, res = zb.try_call("save_world", name=args.name)
        check("zb17_existing_name_refused", not ok and res.get("code") == "file_exists", res)
        check("zb17_existing_file_unchanged", before is not None and sha256(out) == before, {"sha256": before})

        for cmd in ("save_world_compiled", "save_world_nohero"):
            ok, res = zb.try_call(cmd, name=args.name)
            check(f"zb17_{cmd}_existing_name_refused", not ok and res.get("code") == "file_exists", res)
        check("zb17_existing_file_unchanged_after_all", before is not None and sha256(out) == before, {"sha256": before})

        ok, res = zb.try_call("save_world", name="..\\ZB_ESCAPE.ZEN")
        check("zb17_path_escape_refused", not ok and res.get("code") == "bad_name", res)
        check("zb17_no_file_outside", not os.path.exists(os.path.join(args.worlds, "..", "ZB_ESCAPE.ZEN")), {})

        ok, res = zb.try_call("ping")
        check("zb18_channel_usable_after_errors", ok, res)

    report = {"passed": all(c["passed"] for c in checks), "checks": checks}
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
