#!/usr/bin/env python3
"""Test G-07 na prawdziwym pliku (kopia): obiekty klas nieznanych ZenKit zachowują się bajt w bajt przy zapisie BIN_SAFE.

Tworzy KOPIĘ świata, w której nazwa klasy obiektów zostaje zmieniona na nazwę nieznaną ZenKit (ta sama długość,
więc struktura pliku się nie zmienia). Oryginał nie jest modyfikowany.

Sprawdza:
  1. otwarcie kopii zgłasza klasę w `unknown_classes` i ZenKit zgłasza pominięcie w `reader_errors`,
  2. zapis BIN_SAFE bez `allow_class_loss` przechodzi, a wynik zawiera przeniesione obiekty (`unknown_objects`),
  3. weryfikacja w osobnym procesie nie zgłasza różnic,
  4. ponowne otwarcie zapisu zgłasza tę samą klasę nieznaną (obiekty są w pliku).

Wynik: JSON (--report) i kod wyjścia 0 tylko gdy wszystkie sprawdzenia przechodzą.

Użycie:
  python scripts/offline/unknown_class_preservation_test.py --exe build/integration-x64/src/offline/Release/zenbridge-offline.exe \
      --source "<ścieżka do ZEN>" --out-dir sandbox/g07-world --report build/g07/result.json [--class zCVob]
"""
import argparse, json, os, subprocess, sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


class Cli:
    def __init__(self, exe):
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")

    def call(self, command, params):
        self.p.stdin.write(json.dumps({"protocol": 1, "command": command, "params": params}) + "\n")
        self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())

    def close(self):
        try:
            self.p.stdin.close()
        finally:
            self.p.wait()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True)
    ap.add_argument("--source", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--class", dest="cls", default="zCVob", help="nazwa klasy do zmiany (ta sama długość)")
    ap.add_argument("--structure", action="store_true",
                    help="przed zapisem dodaj jeden znany VOb i usuń jeden znany VOb (zmiana struktury, G-07)")
    ap.add_argument("--occurrence", type=int, default=-1,
                    help="w trybie --structure zamień tylko to wystąpienie klasy (0 = pierwsze); -1 = wszystkie")
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    with open(args.source, "rb") as f:
        data = f.read()
    old = args.cls.encode("ascii")
    new = old[:-1] + b"X"
    hits = data.count(old)
    if hits == 0:
        print(f"FAIL: klasa {args.cls} nie występuje w {args.source}")
        return 1
    copy = os.path.join(args.out_dir, "UNKNOWN_CLASS_COPY.ZEN")
    out = os.path.join(args.out_dir, "UNKNOWN_CLASS_PRESERVED.ZEN")
    for path in (copy, out):
        if os.path.exists(path):
            os.remove(path)
    if args.structure and args.occurrence >= 0:
        # Tylko jedno wystąpienie: reszta świata zostaje znana, a nieznany VOb jest jednostką pod znanym rodzicem.
        import re
        hits_at = [m.start() for m in re.finditer(re.escape(old), data)
                   if not (m.start() > 0 and chr(data[m.start() - 1]).isalpha())
                   and not (m.end() < len(data) and chr(data[m.end()]).isalpha())]
        if args.occurrence >= len(hits_at):
            print(f"FAIL: brak wystąpienia {args.occurrence} klasy {args.cls} (jest {len(hits_at)})")
            return 1
        at = hits_at[args.occurrence]
        mutated = bytearray(data)
        mutated[at + len(old) - 1:at + len(old)] = b"X"
        with open(copy, "wb") as f:
            f.write(bytes(mutated))
    else:
        with open(copy, "wb") as f:
            f.write(data.replace(old, new))

    checks = []

    def check(name, ok, detail=""):
        checks.append({"name": name, "passed": bool(ok), "detail": detail})
        print(("PASS" if ok else "FAIL"), name, detail)

    cli = Cli(args.exe)
    try:
        o = cli.call("open_world", {"path": os.path.abspath(copy)})
        res = o.get("result", {})
        unknown = res.get("unknown_classes", [])
        check("open_reports_unknown_class", any(new.decode() in c for c in unknown), f"unknown_classes={len(unknown)}")
        errors = res.get("reader_errors", [])
        check("reader_errors_present", any("Unknown object type" in e for e in errors), f"reader_errors={len(errors)}")
        sid = res.get("session")
        if args.structure:
            edit = cli.call("begin_edit", {"session": sid})
            check("begin_edit", edit.get("ok") is True, json.dumps(edit)[:160])
            added = cli.call("add_object", {"session": sid, "type": "zCVob", "name": "G07_STRUCT_NEW",
                                            "position": [1.0, 2.0, 3.0]})
            check("add_known_object", added.get("ok") is True, str((added.get("error") or {}).get("code", "")))
            removed_id = None
            for limit in (20, 200):
                # Znane liście (bez dzieci) z pustym filtrem nazwy; usuwamy bez poddrzewa.
                found = cli.call("find_vobs", {"session": sid, "name_contains": "", "limit": limit})
                for obj in (found.get("result") or {}).get("objects", []):
                    if obj.get("name") == "G07_STRUCT_NEW" or obj.get("children_count", 1) != 0:
                        continue
                    attempt = cli.call("remove_object", {"session": sid, "id": obj["id"], "recursive": False})
                    if attempt.get("ok") is True:
                        removed_id = obj["id"]
                        break
                if removed_id:
                    break
            check("remove_known_object", removed_id is not None, f"id={removed_id}")
            committed = cli.call("commit_edit", {"session": sid})
            check("commit_edit", committed.get("ok") is True, str((committed.get("error") or {}).get("code", "")))
        r = cli.call("save_experimental", {"session": sid, "output": os.path.abspath(out), "enabled": True, "format": "binsafe"})
        err = r.get("error")
        check("save_succeeds_without_class_loss", err is None, f"error={(err or {}).get('code')}")
        uo = (r.get("result") or {}).get("unknown_objects") or {}
        check("unknown_objects_preserved", uo.get("preserved") is not False and uo.get("unknown_objects", 0) >= 1,
              f"unknown_objects={uo.get('unknown_objects')} dependent={uo.get('dependent_references')}")
        diffs = ((r.get("result") or {}).get("verification") or {}).get("differences")
        check("verification_no_differences", diffs == 0, f"differences={diffs}")
        if args.structure:
            check("structure_spliced", uo.get("structure") == "spliced", f"structure={uo.get('structure')}")
        if err is None:
            o2 = cli.call("open_world", {"path": os.path.abspath(out)})
            unknown2 = o2.get("result", {}).get("unknown_classes", [])
            check("reopened_output_keeps_unknown_class", any(new.decode() in c for c in unknown2), f"unknown_classes={len(unknown2)}")
    finally:
        cli.close()

    passed = all(c["passed"] for c in checks)
    os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump({"source": args.source, "class": args.cls, "occurrences": hits, "structure": args.structure, "passed": passed, "checks": checks},
                  f, ensure_ascii=False, indent=2)
    print("RESULT", "PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
