#!/usr/bin/env python3
"""Test akceptacyjny ZenBridge offline na PRAWDZIWYCH światach Gothica (uruchamiany lokalnie).

Skrypt nie pobiera ani nie publikuje danych gry i nigdy nie zmienia plików wejściowych.
Dla każdego świata: otwarcie (z izolowanym odczytem), podsumowanie, walidacja, sprawdzenie
zasobów, opcjonalnie zapis eksperymentalny do NOWEGO pliku w katalogu wyjściowym wraz z weryfikacją
odcisku. Wynik: raport JSON (--report) i kod wyjścia 0 tylko gdy żaden świat nie zawiódł.

Użycie:
  python3 scripts/acceptance-real-worlds.py --exe build/src/offline/zenbridge-offline \
      --world "C:/Gothic II/_work/data/Worlds/NEWWORLD/NEWWORLD.ZEN" [--world ...] \
      [--vdf "C:/Gothic II/Data/Worlds.vdf" ...] [--save --out-dir C:/tmp/zb_acc] [--ascii] \
      [--report acceptance_report.json]
Światy można też podać jako katalog (--world-dir; szukane *.ZEN rekursywnie).
Status wyników: zapis niezweryfikowany na prawdziwych światach pozostaje eksperymentalny.
"""
import argparse, json, os, subprocess, sys, time, hashlib


class Cli:
    def __init__(self, exe):
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.n = 0

    def call(self, command, **params):
        self.n += 1
        self.p.stdin.write(json.dumps({"id": self.n, "command": command, "params": params}) + "\n")
        self.p.stdin.flush()
        line = self.p.stdout.readline()
        if not line:
            return {"ok": False, "error": {"code": "cli_died", "message": "proces CLI zakończył się"}}
        return json.loads(line)

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=10)
        except Exception:
            self.p.kill()


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_world(cli, path, args):
    r = {"world": path, "checks": {}, "ok": True}
    before = sha(path)
    t = time.time()
    o = cli.call("open_world", path=path)
    r["checks"]["open"] = {"ok": o.get("ok"), "seconds": round(time.time() - t, 2), "error": o.get("error")}
    if not o.get("ok"):
        r["ok"] = False
        return r
    sid = o["result"]["session"]
    summ = cli.call("world_summary", session=sid)
    r["summary"] = summ.get("result")
    unknown = (summ.get("result") or {}).get("unknown_classes")
    r["checks"]["unknown_classes"] = {"ok": not unknown, "classes": unknown}
    v = cli.call("validate_world", session=sid)
    issues = (v.get("result") or {}).get("issues", [])
    errors = [i for i in issues if i.get("severity") == "error"]
    r["checks"]["validate"] = {"ok": bool(v.get("ok")) and not errors, "errors": errors[:20], "warnings": sum(1 for i in issues if i.get("severity") != "error")}
    if args.vdf:
        a = cli.call("check_world_assets", session=sid, limit=50)
        r["checks"]["assets"] = {"ok": a.get("ok"), "result": a.get("result") if a.get("ok") else a.get("error")}
    if args.save:
        out = os.path.join(args.out_dir, os.path.basename(path) + (".ascii" if args.ascii else "") + ".zb.zen")
        if os.path.exists(out):
            os.remove(out)
        t = time.time()
        s = cli.call("save_experimental", session=sid, output=out, enabled=True,
                     backup_dir=os.path.join(args.out_dir, "backup"), format="ascii" if args.ascii else "binary")
        diffs = (s.get("result") or {}).get("verification", {}).get("differences")
        r["checks"]["save_roundtrip"] = {"ok": bool(s.get("ok")) and diffs == 0, "differences": diffs,
                                         "seconds": round(time.time() - t, 2), "error": s.get("error"),
                                         "output_bytes": os.path.getsize(out) if os.path.exists(out) else None}
    cli.call("close_world", session=sid)
    r["checks"]["input_unchanged"] = {"ok": sha(path) == before}
    r["ok"] = all(c.get("ok") for c in r["checks"].values())
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True)
    ap.add_argument("--world", action="append", default=[])
    ap.add_argument("--world-dir")
    ap.add_argument("--vdf", action="append", default=[])
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--ascii", action="store_true")
    ap.add_argument("--out-dir", default="zb_acceptance_out")
    ap.add_argument("--report", default="acceptance_report.json")
    args = ap.parse_args()
    worlds = list(args.world)
    if args.world_dir:
        for root, _, files in os.walk(args.world_dir):
            worlds += [os.path.join(root, f) for f in files if f.lower().endswith(".zen")]
    if not worlds:
        print("brak światów (--world / --world-dir)", file=sys.stderr)
        return 2
    os.makedirs(args.out_dir, exist_ok=True)
    cli = Cli(args.exe)
    for v in args.vdf:
        m = cli.call("asset_mount", path=v)
        if not m.get("ok"):
            print("nie zamontowano", v, m.get("error"), file=sys.stderr)
    results = [run_world(cli, w, args) for w in worlds]
    cli.close()
    report = {"worlds": results, "passed": sum(1 for r in results if r["ok"]), "total": len(results)}
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    for r in results:
        print(("OK   " if r["ok"] else "FAIL ") + r["world"])
    print(f"{report['passed']}/{report['total']} światów przeszło; raport: {args.report}")
    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    sys.exit(main())
