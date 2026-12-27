"""Scenariusze w grze muszą oddać kopii testowej podmienione pliki także wtedy, gdy serwer nie wystartuje (P3, audyt 2026-12-27).

Każdy skrypt, który przed podmianą odkłada kopię (`sa.keep_original`), jest tu uruchamiany naprawdę, ale na sztucznym drzewie
katalogów: skrypty liczą ścieżki od swojego położenia, więc prawdziwa kopia gry jest poza ich zasięgiem. Serwer to atrapa.
Dwie awarie: proces serwera kończy się od razu (brak wiersza z adresem) i samo uruchomienie procesu rzuca wyjątek.
"""
import concurrent.futures
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "scripts" / "app"
GAME = "sandbox/native-regression/game"
WORLDS = "sandbox/worlds/extracted-gothicvdfs/Worlds_Addon/_WORK/DATA/WORLDS"
DLL = GAME + "/System/Autorun/ZenBridgeNative.dll"
FILES = {DLL: b"poprzednia wtyczka", "build/integration-native-x86/Release/ZenBridgeNative.dll": b"nowa wtyczka",
         GAME + "/System/Gothic.ini": b"[GAME]\r\n", GAME + "/_work/Data/Scripts/_compiled/PARTICLEFX.DAT": b"skrypt",
         GAME + "/_work/Data/Presets/DialogCams.zen": b"kamery",
         WORLDS.replace("Worlds_Addon", "Worlds") + "/NEWWORLD/NEWWORLD.ZEN": b"swiat", WORLDS + "/OLDWORLD/OLDWORLD.ZEN": b"swiat", WORLDS + "/NEWWORLD/NEWWORLD.ZEN": b"swiat", WORLDS + "/ADDON/ADDONWORLD.ZEN": b"swiat"}
# po podmianie wtyczki korzysta najpierw z backendu offline, którego w sztucznym drzewie nie ma: pada przed startem serwera
BEFORE_SERVER = {"scenario_g07_engine.py"}
# atrapa serwera zapisuje, jaką wtyczkę zastała (dowód, że podmiana nastąpiła), i kończy się błędem
SERVER = f"""import pathlib, sys
root = pathlib.Path(__file__).resolve().parents[3]
(root / "seen").write_bytes((root / {DLL!r}).read_bytes())
sys.exit(3)
"""
# uruchomienie procesu serwera rzuca wyjątek; pozostałe polecenia (tasklist, taskkill) działają normalnie
NO_START = f"""import pathlib, runpy, subprocess, sys
root, script = pathlib.Path(sys.argv[1]), sys.argv[2]
real = subprocess.Popen
class Popen(real):
    def __init__(self, args, *rest, **options):
        if "zenbridge" in list(args):
            (root / "seen").write_bytes((root / {DLL!r}).read_bytes())
            raise OSError("symulowany brak startu serwera")
        super().__init__(args, *rest, **options)
subprocess.Popen = Popen
sys.argv = [script]
sys.path.insert(0, str(pathlib.Path(script).parent))
runpy.run_path(script, run_name="__main__")
"""


def swapping_scripts():
    return sorted(p.name for p in APP.glob("*.py") if re.search(r"^    sa\.keep_original\(", p.read_text(encoding="utf-8"), re.M))


def run_scenario(name):
    """Uruchamia skrypt w osobnym drzewie z obiema awariami; zwraca listę problemów."""
    problems = []
    with tempfile.TemporaryDirectory(prefix="zb-restore-", ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        for part in ("scripts/app", "examples", "src/app/zenbridge"):
            shutil.copytree(ROOT / part, root / part, ignore=shutil.ignore_patterns("__pycache__"))
        (root / "src/app/zenbridge/__main__.py").write_text(SERVER, encoding="utf-8")
        script = str(root / "scripts" / "app" / name)
        swaps_plugin = re.search(r"keep_original\((\w+\.)?GAME_DLL", (APP / name).read_text(encoding="utf-8"))
        for failure, command in (("serwer kończy się od razu", [sys.executable, script]), ("proces nie powstaje", [sys.executable, "-c", NO_START, str(root), script])):
            for rel, content in FILES.items():
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_bytes(content)
            seen = root / "seen"
            seen.unlink(missing_ok=True)
            for results in (root / "build").glob("app-*"):  # nazwa katalogu wyników to sekunda startu
                shutil.rmtree(results)
            done = subprocess.run(command, cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240,
                                  env=dict(os.environ, PYTHONIOENCODING="utf-8"))
            found = []
            if name in BEFORE_SERVER:
                pass
            elif not seen.is_file() or swaps_plugin and seen.read_bytes() != b"nowa wtyczka":
                found.append("scenariusz nie doszedł do startu serwera z podmienioną wtyczką")
            if done.returncode == 0:
                found.append("scenariusz zgłosił sukces mimo braku serwera")
            found += [f"nieprzywrócony plik: {rel}" for rel, content in FILES.items() if (root / rel).read_bytes() != content]
            problems += [f"{name} ({failure}): {p}\n{done.stderr[-600:]}" for p in found]
    return problems


@unittest.skipUnless(os.name == "nt", "scenariusze w grze działają tylko w Windows")
class RestoreAfterFailedStart(unittest.TestCase):
    def test_every_swapping_script_gives_the_files_back(self):
        names = swapping_scripts()
        self.assertGreaterEqual(len(names), 30)
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            problems = [p for found in pool.map(run_scenario, names) for p in found]
        self.assertFalse(problems, "\n".join(problems))


class KeepOriginal(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "plik").write_bytes(b"stary")

    def tearDown(self):
        self.tmp.cleanup()

    def run_code(self, code):
        return subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(APP)!r}); import scenario_agent as sa, pathlib, subprocess\n"
                               "p = pathlib.Path('plik')\n" + code], cwd=self.dir, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
                              env=dict(os.environ, PYTHONIOENCODING="utf-8"))

    def test_restores_when_cleanup_fails(self):
        done = self.run_code("try:\n    sa.keep_original(p, 'kopia'); p.write_bytes(b'nowy')\nfinally:\n    raise RuntimeError('awaria sprzatania')")
        self.assertNotEqual(done.returncode, 0)
        self.assertEqual((self.dir / "plik").read_bytes(), b"stary")

    def test_restores_deleted_file(self):
        self.run_code("sa.keep_original(p, 'kopia'); p.unlink()")
        self.assertEqual((self.dir / "plik").read_bytes(), b"stary")

    @unittest.skipUnless(os.name == "nt", "blokada pliku na wyłączność istnieje w Windows")
    def test_waits_for_a_file_held_by_another_process(self):
        holder = "import ctypes, time; k = ctypes.windll.kernel32; k.CreateFileW.restype = ctypes.c_void_p; h = k.CreateFileW('plik', 0x80000000, 0, None, 3, 0, None); print(h, flush=True); time.sleep(2)"
        self.run_code(f"sa.keep_original(p, 'kopia'); p.write_bytes(b'nowy')\nq = subprocess.Popen([sys.executable, '-c', {holder!r}], stdout=subprocess.PIPE)\nq.stdout.readline()")
        self.assertEqual((self.dir / "plik").read_bytes(), b"stary")

    def test_reports_where_the_original_is_when_it_cannot_restore(self):
        done = self.run_code("sa.keep_original(p, 'kopia', timeout=0.1); p.unlink(); p.mkdir()")
        self.assertIn("kopia", done.stderr)
        self.assertEqual((self.dir / "kopia").read_bytes(), b"stary")


if __name__ == "__main__":
    unittest.main()
