"""Pomiar bazowy Gothic.ini w scenariuszach (scripts/app/scenario_agent.py: ini_baseline).

Przyczyna porażki „gothic_ini_restored” w przebiegu 58/59 z 2026-12-21: po zabiciu poprzedniego przebiegu został plik
Gothic.ini.zenbridge-backup; następny start serwera przywracał go, więc skrót policzony przed startem serwera nie zgadzał się ze
stanem po przebiegu, choć przywracanie działało. Test odtwarza tę kolejność na plikach tymczasowych.
"""
import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "app"))
import scenario_agent as sa  # noqa: E402


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class IniBaseline(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.ini = Path(self.dir.name) / "Gothic.ini"
        self.backup = self.ini.with_name("Gothic.ini.zenbridge-backup")
        self.saved = (sa.INI, sa.INI_BACKUP)
        sa.INI, sa.INI_BACKUP = self.ini, self.backup

    def tearDown(self):
        sa.INI, sa.INI_BACKUP = self.saved
        self.dir.cleanup()

    def server_start_restores_leftover(self):
        # to samo, co EngineBackend._restore_ini przy starcie serwera
        if self.backup.is_file():
            os.replace(self.backup, self.ini)

    def test_without_leftover_baseline_is_current_file(self):
        self.ini.write_bytes(b"a=1\n")
        self.assertEqual(sa.ini_baseline(), digest(self.ini))

    def test_old_method_fails_with_leftover_and_new_baseline_survives_server_start(self):
        self.ini.write_bytes(b"gameAbnormalExit=0\n")        # plik po ręcznej poprawce
        self.backup.write_bytes(b"gameAbnormalExit=1\n")     # pozostałość po zabitym przebiegu
        old_method = digest(self.ini)
        self.server_start_restores_leftover()
        self.assertNotEqual(old_method, digest(self.ini), "stary pomiar: skrót sprzed startu serwera nie zgadza się ze stanem po nim")
        # nowy pomiar
        self.ini.write_bytes(b"gameAbnormalExit=0\n")
        self.backup.write_bytes(b"gameAbnormalExit=1\n")
        baseline = sa.ini_baseline()
        self.server_start_restores_leftover()
        self.assertEqual(baseline, digest(self.ini))
        self.assertFalse(self.backup.exists())


if __name__ == "__main__":
    unittest.main()
