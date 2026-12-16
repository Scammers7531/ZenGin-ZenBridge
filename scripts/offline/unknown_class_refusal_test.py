#!/usr/bin/env python3
"""Test regresji ZB-11 na poziomie świata ZEN (prawdziwy plik, kopia).

Tworzy KOPIĘ świata, w której nazwa klasy obiektów zostaje zmieniona na nazwę nieznaną ZenKit
(ta sama długość, więc struktura pliku się nie zmienia). Oryginał nie jest modyfikowany.

Sprawdza:
  1. otwarcie kopii zgłasza klasę w `unknown_classes` i ma w `reader_errors` komunikaty ZenKit,
  2. zapis bez `allow_class_loss` jest ODRZUCONY kodem `unknown_classes_would_be_lost`,
  3. przy odrzuceniu nie powstaje plik wyjściowy.

Wynik: JSON (--report) i kod wyjścia 0 tylko gdy wszystkie sprawdzenia przechodzą.

Użycie:
  python scripts/offline/unknown_class_refusal_test.py --exe build/integration-x64/src/offline/Release/zenbridge-offline.exe \
      --source "<ścieżka do ZEN>" --out-dir sandbox/zb11-world --report build/zb11/result.json [--class zCVobSound]
"""
import argparse, json, os, shutil, subprocess, sys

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
    ap.add_argument("--class", dest="cls", default="zCVobSound", help="nazwa klasy do zmiany (ta sama długość)")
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
    out = os.path.join(args.out_dir, "UNKNOWN_CLASS_REFUSED.ZEN")
    for path in (copy, out):
        if os.path.exists(path):
            os.remove(path)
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
        r = cli.call("save_experimental", {"session": sid, "output": os.path.abspath(out), "enabled": True, "format": "binsafe"})
        code = (r.get("error") or {}).get("code")
        check("save_refused_without_permission", code == "unknown_classes_would_be_lost", f"code={code}")
        check("no_output_written_on_refusal", not os.path.exists(out))
    finally:
        cli.close()

    passed = all(c["passed"] for c in checks)
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump({"source": args.source, "class": args.cls, "occurrences": hits, "passed": passed, "checks": checks}, f, ensure_ascii=False, indent=2)
    print("RESULT", "PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
