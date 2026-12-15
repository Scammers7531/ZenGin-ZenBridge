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
import argparse, hashlib, json, os, queue, subprocess, sys, threading, time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


class Cli:
    """Proces CLI z limitem czasu odpowiedzi; po przekroczeniu proces jest zabijany i uruchamiany od nowa."""

    def __init__(self, exe, timeout=300):
        self.exe, self.timeout, self.n = exe, timeout, 0
        self.mounts = []
        self._start()

    def _start(self):
        self.p = subprocess.Popen([self.exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", bufsize=1)
        self.q = queue.Queue()
        threading.Thread(target=self._pump, args=(self.p, self.q), daemon=True).start()

    @staticmethod
    def _pump(p, q):
        for line in p.stdout:
            q.put(line)
        q.put(None)

    def restart(self):
        self.close()
        self._start()
        for v in self.mounts:
            self.call("asset_mount", path=v)

    def call(self, command, **params):
        self.n += 1
        try:
            self.p.stdin.write(json.dumps({"id": self.n, "command": command, "params": params}) + "\n")
            self.p.stdin.flush()
        except (BrokenPipeError, OSError):
            return {"ok": False, "error": {"code": "cli_died", "message": "proces CLI nie przyjmuje danych"}}
        try:
            line = self.q.get(timeout=self.timeout)
        except queue.Empty:
            self.p.kill()
            return {"ok": False, "error": {"code": "cli_timeout", "message": f"brak odpowiedzi w {self.timeout} s"}}
        if line is None:
            return {"ok": False, "error": {"code": "cli_died", "message": "proces CLI zakończył się"}}
        try:
            return json.loads(line)
        except ValueError:
            return {"ok": False, "error": {"code": "cli_bad_output", "message": line[:200]}}

    def alive(self):
        return self.p.poll() is None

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


def assets_check(a):
    """ZB-24: zasoby zaliczone tylko wtedy, gdy komenda się wykonała i nie brakuje żadnego pliku ani nieznane rozszerzenie.

    Samo `ok` komendy oznacza tylko, że sprawdzenie zostało wykonane; wynik mówi, ile wizualizacji nie znaleziono.
    """
    res = (a.get("result") or {}) if a.get("ok") else {}
    missing = res.get("missing", 0)
    unknown = res.get("unknown_extension", 0)
    return {"ok": bool(a.get("ok")) and missing == 0 and unknown == 0,
            "found": res.get("found"), "missing": missing, "unknown_extension": unknown,
            "missing_by_extension": res.get("missing_by_extension", {}),
            "result": res if a.get("ok") else a.get("error")}


def save_format(args):
    """Format zapisu jak w CLI: domyślnie binsafe (format oryginalnych światów)."""
    return "ascii" if args.ascii else args.format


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
    res = v.get("result") or {}
    # counts: liczba problemow wg kodu (pelna, bez limitu); informational: zjawiska zastane (puste nazwy, odchylenie macierzy obrotu).
    r["checks"]["validate"] = {"ok": bool(v.get("ok")) and not errors, "errors": errors[:20], "error_count": len(errors),
                               "warnings": sum(1 for i in issues if i.get("severity") != "error"), "counts": res.get("counts", {}),
                               "informational": res.get("informational", {})}
    if args.vdf:
        a = cli.call("check_world_assets", session=sid, limit=50)
        r["checks"]["assets"] = assets_check(a)
    if args.save:
        # Unikalna nazwa: skrót pełnej ścieżki, bo światy z różnych katalogów mogą mieć tę samą nazwę pliku.
        tag = hashlib.sha1(os.path.abspath(path).encode("utf-8")).hexdigest()[:10]
        out = os.path.join(args.out_dir, f"{tag}_{os.path.basename(path)}" + (".ascii" if args.ascii else "") + ".zb.zen")
        if os.path.exists(out):
            os.remove(out)
        t = time.time()
        s = cli.call("save_experimental", session=sid, output=out, enabled=True,
                     backup_dir=os.path.join(args.out_dir, "backup"), format=save_format(args))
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
    ap.add_argument("--ascii", action="store_true", help="skrót dla --format ascii")
    ap.add_argument("--format", default="binsafe", choices=["binsafe", "binary", "ascii"], help="format zapisu (domyślnie binsafe, jak CLI)")
    ap.add_argument("--out-dir", default="zb_acceptance_out")
    ap.add_argument("--report", default="acceptance_report.json")
    ap.add_argument("--timeout", type=int, default=300, help="limit czasu odpowiedzi CLI na jedno polecenie (s)")
    args = ap.parse_args()
    worlds = list(args.world)
    if args.world_dir:
        for root, _, files in os.walk(args.world_dir):
            worlds += [os.path.join(root, f) for f in files if f.lower().endswith(".zen")]
    if not worlds:
        print("brak światów (--world / --world-dir)", file=sys.stderr)
        return 2
    os.makedirs(args.out_dir, exist_ok=True)
    cli = Cli(args.exe, args.timeout)
    cli.mounts = list(args.vdf)
    for v in args.vdf:
        m = cli.call("asset_mount", path=v)
        if not m.get("ok"):
            print("nie zamontowano", v, m.get("error"), file=sys.stderr)
    results = []
    for w in worlds:
        results.append(run_world(cli, w, args))
        if not cli.alive() or any((c.get("error") or {}).get("code") in ("cli_timeout", "cli_died") for c in results[-1]["checks"].values()):
            cli.restart()
    # Raport: wyniki kluczowane pełną ścieżką; powtórzone ścieżki są liczone osobno (lista, nie słownik).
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
