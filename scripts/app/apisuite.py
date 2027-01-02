"""Wspólny szkielet pakietów testów API (suite_*.py): program ZenBridge w procesie, prawdziwy zenbridge-offline, bez gry.

Każde sprawdzenie ma NIEZALEŻNĄ wyrocznię: wynik polecenia porównujemy z obliczeniem wykonanym tu z surowych danych świata
(odczytanych innymi poleceniami), z wartością znaną z konstrukcji danych albo z zachowaniem, które musi wynikać z polecenia
(np. cofnięcie przywraca stan). Samo „polecenie zwróciło ok” nie jest sprawdzeniem. Dla każdego sprawdzenia podajemy też
przypadek odwrotny (błędne dane muszą dać błąd), żeby pusty wynik albo brak walidacji nie zaliczał testu.

Pakiety nie uruchamiają gry. Efekt w silniku dla poleceń zmieniających świat potwierdza scenariusz scenario_api_engine.py.
"""
import json
import math
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from zenbridge.api import Dispatcher  # noqa: E402
from zenbridge.config import Config  # noqa: E402
from zenbridge.core import Core  # noqa: E402
from zenbridge.offline_backend import OfflineBackend  # noqa: E402

OFFLINE_EXE = Path(os.environ.get("ZENBRIDGE_OFFLINE_EXE") or ROOT / "build/integration-x64/src/offline/Release/zenbridge-offline.exe")
SAVES = ROOT / "sandbox/zenbridge/saves"


class NoEngine:
    running = False
    pid = None
    starts = 0

    def stop(self):
        pass


class ApiFail(Exception):
    def __init__(self, command, error):
        super().__init__(f"{command}: {error.get('code')}: {error.get('message')}")
        self.command, self.error, self.code = command, error, error.get("code")


def fixture_path():
    """Świat testowy: ZB_API_FIXTURE, potem api-fixture*.ZEN, potem najnowszy zapis g15-material-group (OLDWORLD z małą siatką)."""
    env = os.environ.get("ZB_API_FIXTURE")
    if env:
        return Path(env)
    for pattern in ("api-fixture*.ZEN", "g15-material-group-*.ZEN"):
        found = sorted(p for p in SAVES.glob(pattern) if not p.name.endswith(".zbids.json"))
        if found:
            return found[-1]
    raise SystemExit("brak świata testowego: ustaw ZB_API_FIXTURE albo uruchom najpierw scripts/app/scenario_material_group.py (tworzy g15-material-group-*.ZEN)")


class Suite:
    def __init__(self, name):
        self.name = name
        self.checks = []
        self.measurements = {}
        self.started = time.time()
        self.out_dir = ROOT / "build" / "api-suite" / f"{time.strftime('%Y%m%d-%H%M%S')}-{name}"
        self.out_dir.mkdir(parents=True)
        self.work = Path(tempfile.mkdtemp(prefix=f"zb-suite-{name}-"))
        self.exports = self.work / "work" / "exports"
        config = Config(root=ROOT, offline_exe=OFFLINE_EXE, game_dir=ROOT / "sandbox/native-regression/game", plugin_dll=self.work / "none",
                        work_dir=self.work / "work")
        self.core = Core(config, OfflineBackend(OFFLINE_EXE, timeout=300), NoEngine())
        self.api = Dispatcher(self.core)
        self.commands_called = set()
        self._since, self._refused = set(), set()  # polecenia od poprzedniego sprawdzenia (poziomy dowodów w command_coverage.py)

    # ---- wywołania
    def call(self, command, /, **params):
        self.commands_called.add(command)
        self._since.add(command)
        response = self.api.handle({"command": command, "params": params}, client="suite")
        if not response["ok"]:
            raise ApiFail(command, response["error"])
        return response["result"]

    def fails(self, command, /, **params):
        """Kod błędu polecenia albo None, gdy polecenie się udało (do przypadków odwrotnych)."""
        self.commands_called.add(command)
        response = self.api.handle({"command": command, "params": params}, client="suite")
        if not response["ok"]:
            self._refused.add(command)
        return None if response["ok"] else response["error"].get("code")

    # ---- sprawdzenia
    def check(self, name, passed, detail=""):
        self.checks.append({"name": name, "passed": bool(passed), "detail": str(detail)[:600], "after": sorted(self._since), "refused": sorted(self._refused)})
        self._since, self._refused = set(), set()
        print(f"  {'PASS' if passed else 'FAIL'}  {name}  {str(detail)[:200]}", flush=True)

    def step(self, title):
        print(f"[{time.time() - self.started:6.1f}s] {title}", flush=True)

    def guard(self, title, function):
        """Błąd w jednej części nie przerywa pozostałych; jest zapisywany jako porażka."""
        only = os.environ.get("ZB_SUITE_ONLY")  # tylko do iteracji nad jedną częścią; wynik takiego przebiegu nie jest zaliczeniem pakietu
        if only and only.lower() not in title.lower():
            return
        self.step(title)
        try:
            function()
        except Exception as e:  # noqa: BLE001
            import traceback
            self.check(f"{title}: bez wyjątku", False, f"{type(e).__name__}: {e} @ {traceback.format_exc().splitlines()[-3].strip()}")

    def open_fixture(self):
        path = fixture_path()
        self.call("open_world", path=str(path), discard=True)
        return path

    def all_objects(self, **filters):
        out, offset = [], 0
        while True:
            page = self.call("find_objects", limit=1000, offset=offset, **filters)
            out.extend(page["objects"])
            if not page["has_more"]:
                return out
            offset += len(page["objects"])

    def finish(self):
        failed = [c for c in self.checks if not c["passed"]]
        result = {"suite": self.name, "passed": not failed, "seconds": round(time.time() - self.started, 1),
                  "commands_called": sorted(self.commands_called), "measurements": self.measurements, "checks": self.checks}
        (self.out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        try:
            self.core.shutdown()
        except Exception:  # noqa: BLE001
            pass
        print(f"{'PASSED' if not failed else 'FAILED'}: {len(self.checks) - len(failed)}/{len(self.checks)} sprawdzeń, {result['seconds']} s, "
              f"poleceń użytych: {len(self.commands_called)} -> {(self.out_dir / 'result.json').relative_to(ROOT)}")
        return 1 if failed else 0


def dist(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def close(a, b, eps=1e-3):
    return all(abs(x - y) <= eps for x, y in zip(a, b))
