"""Regresja bezpieczenstwa instalatora: -Recreate i pokrewne operacje nie moga skasowac cudzych danych (tylko Windows).

Wszystko dzieje sie w sztucznym katalogu tymczasowym z plikami-wartownikami; "gra" to kilka malych plikow tekstowych. Prawdziwe sciezki
(C:\\, Windows, profil uzytkownika) sprawdza wylacznie funkcja walidujaca Assert-ZbTargetAllowed, ktora niczego nie zmienia na dysku.

Uzycie: python tests/app/test_installer_safety.py [-v]
  ZB_TEST_SHELL      powershell.exe (domyslnie) albo pwsh.exe
  ZB_TEST_INSTALLER  inny plik instalatora (kontrola negatywna testow: stara, wadliwa wersja musi te testy oblac)
"""
import ctypes
import hashlib
import json
import os
import re
import shutil
import stat
import string
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHELL = os.environ.get("ZB_TEST_SHELL", "powershell.exe")
INSTALLER = Path(os.environ.get("ZB_TEST_INSTALLER", ROOT / "scripts/portable/Install-ZenBridge.ps1"))
GUARD = ROOT / "scripts/portable/ZenBridge-PathGuard.ps1"
UNION = ("Data/Union.vdf", "System/Union.patch", "System/shw32.dll", "System/vdfs32g.dll", "System/VDFS.CFG", "System/msvcp100.dll", "System/msvcr100.dll")
MANIFEST = "ZENBRIDGE_GAME_COPY.txt"


def write(path, text="x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def snapshot(folder, meta=False):
    """Sciezka -> skrot tresci (meta: takze czas zapisu i atrybuty pliku); linki tylko jako nazwy (bez wchodzenia)."""
    out = {}
    for base, dirs, files in os.walk(folder):
        for name in list(dirs):
            p = Path(base) / name
            out[str(p.relative_to(folder))] = "dir"
            if os.path.islink(p) or getattr(os.path, "isjunction", lambda _: False)(p):
                dirs.remove(name)
        for name in files:
            p = Path(base) / name
            out[str(p.relative_to(folder))] = hashlib.sha256(p.read_bytes()).hexdigest()
            if meta:
                info = p.stat()
                out[str(p.relative_to(folder))] += f" {info.st_mtime_ns} {info.st_file_attributes}"
    return out


def differences(before, after):
    return sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))


def force_rmtree(path):
    def retry(function, name, _):
        os.chmod(name, stat.S_IWRITE)
        function(name)
    shutil.rmtree(path, onerror=retry)


def quote(value):
    return "'" + str(value).replace("'", "''") + "'"


class Output(str):
    """Tekst z konsoli. PowerShell lamie dlugie wiersze w srodku slowa, wiec `in` porownuje bez bialych znakow (i bez ramek PowerShella 7)."""
    @staticmethod
    def squeeze(text):
        return re.sub(r"\s+|\x1b\[[0-9;]*m|\|", "", text)

    def __contains__(self, text):
        return self.squeeze(text) in self.squeeze(self)


def ps(script, cwd=None, env=None):
    done = subprocess.run([SHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], cwd=cwd, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=300)
    return done.returncode, Output(done.stdout + done.stderr)


@unittest.skipUnless(os.name == "nt", "instalator dziala tylko w Windows")
class Base(unittest.TestCase):
    def setUp(self):
        self.box = Path(os.path.realpath(tempfile.mkdtemp(prefix="zbsafe-")))
        self.addCleanup(force_rmtree, self.box)
        self.games = self.box / "Gry"
        self.game = self.games / "Gothic II"
        for rel in ("System/Gothic2.exe", "Data/Worlds_Addon.vdf", "_work/Data/Scripts/Startup.d", *UNION):
            write(self.game / rel, "oryginal " + rel)
        write(self.game / "System/Gothic.ini", "[GAME]\nplayLogoVideos=1\n")
        os.chmod(self.game / "Data/Worlds_Addon.vdf", stat.S_IREAD)  # w prawdziwej grze sa pliki tylko do odczytu
        write(self.game / "WARTOWNIK_GRY.txt", "nie wolno skasowac")
        write(self.games / "Inna gra/zapis.sav", "nie wolno skasowac")
        write(self.box / "Dokumenty/praca.txt", "nie wolno skasowac")
        self.pkg = self.make_package("ZenBridge")
        self.target = self.box / "kopia"
        (self.box / "Tymczasowe").mkdir()

    def environment(self, **extra):
        """TEMP w katalogu testowym (pozostawione pliki tez sa wykrywane); runner GitHuba przenosi plik podreczny PowerShella gdzie indziej, my nie."""
        env = dict(os.environ, TEMP=str(self.box / "Tymczasowe"), TMP=str(self.box / "Tymczasowe"), **extra)
        return {k: v for k, v in env.items() if k.upper() != "PSMODULEANALYSISCACHEPATH"}

    def make_package(self, name):
        pkg = self.box / name
        for rel in ("bin/zenbridge-offline.exe", "bin/ZenBridgeNative.dll", "src/app/zenbridge/__main__.py", "runtime/python/python.exe"):
            write(pkg / rel, "atrapa " + rel)
        shutil.copyfile(INSTALLER, pkg / "Install-ZenBridge.ps1")
        shutil.copyfile(GUARD, pkg / "ZenBridge-PathGuard.ps1")
        return pkg

    def install(self, *args, target=None, game=None, pkg=None, cwd=None, env=None):
        command = [SHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str((pkg or self.pkg) / "Install-ZenBridge.ps1"), "-GamePath", str(game or self.game), "-SkipWorlds"]
        if target is not False:
            command += ["-Target", str(target or self.target)]
        done = subprocess.run([*command, *args], cwd=cwd or self.box, env=env or self.environment(), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        return done.returncode, Output(done.stdout + done.stderr)

    def refused(self, code, *args, host_file=None, **kwargs):
        """Instalator odmawia z podanym kodem i w calym katalogu testowym nie zmienia sie nic: tresc, czas zapisu ani atrybuty zadnego pliku.
        host_file: jedyny, podany z nazwy plik, ktory moze zapisac sam proces PowerShella (patrz test_only_host_file_changes_in_real_profile)."""
        before = snapshot(self.box, meta=True)
        rc, out = self.install(*args, **kwargs)
        changed = [k for k in differences(before, snapshot(self.box, meta=True)) if k != host_file]
        self.assertEqual(changed, [], f"dane zmienione mimo odmowy: {out[-600:]}")
        self.assertNotEqual(rc, 0, out[-600:])
        self.assertIn(f"[ZB-SAFE:{code}]", out, out[-900:])
        return out

    def installed(self, **kwargs):
        rc, out = self.install(**kwargs)
        self.assertEqual(rc, 0, out[-900:])
        return out

    def junction(self, link, to):
        done = subprocess.run(["cmd.exe", "/c", "mklink", "/J", str(link), str(to)], capture_output=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.addCleanup(lambda: os.path.lexists(link) and os.rmdir(link))


class RelationToGame(Base):
    def test_target_parent_of_game(self):
        self.refused("overlaps_game", "-Recreate", target=self.games)

    def test_target_grandparent_of_game(self):
        self.refused("overlaps_game", "-Recreate", target=self.box)

    def test_target_equals_game(self):
        self.refused("overlaps_game", "-Recreate", target=self.game)

    def test_target_inside_game(self):
        self.refused("overlaps_game", "-Recreate", target=self.game / "_work")
        self.refused("overlaps_game", target=self.game / "nowy")

    def test_letter_case_slashes_and_dots(self):
        for text in (str(self.games).upper(), str(self.games).lower() + "\\", str(self.games).replace("\\", "/"), str(self.game) + "\\..", str(self.game / "System") + "\\..\\..\\"):
            with self.subTest(text):
                self.refused("overlaps_game", "-Recreate", target=text)

    def test_relative_paths(self):
        self.refused("overlaps_game", "-Recreate", target="Gry")
        self.refused("overlaps_game", "-Recreate", target="..", cwd=self.game)

    def test_relative_path_uses_powershell_location_not_process_directory(self):
        # Set-Location nie zmienia katalogu procesu: stara wersja sprawdzala inny katalog, niz kasowala.
        elsewhere = self.box / "gdzie indziej"; elsewhere.mkdir()
        before = snapshot(self.box)
        rc, out = ps(f"Set-Location -LiteralPath {quote(self.box)}; & {quote(self.pkg / 'Install-ZenBridge.ps1')} -GamePath {quote(self.game)} -Target Gry -SkipWorlds -Recreate", cwd=elsewhere)
        self.assertEqual(before, snapshot(self.box), out[-600:])
        self.assertIn("[ZB-SAFE:overlaps_game]", out)

    def test_junction_to_parent_of_game(self):
        self.junction(self.box / "link", self.games)
        self.refused("target_is_link", "-Recreate", target=self.box / "link")

    def test_path_through_junction(self):
        self.junction(self.box / "link", self.box)
        self.refused("overlaps_game", "-Recreate", target=self.box / "link" / "Gry")
        self.refused("overlaps_game", "-Recreate", target=self.box / "link" / "Gry" / "Gothic II")

    def test_game_given_through_junction(self):
        self.junction(self.box / "skrot", self.game)
        self.refused("overlaps_game", "-Recreate", target=self.games, game=self.box / "skrot")

    def test_symlink_to_parent_of_game(self):
        try:
            os.symlink(self.games, self.box / "sym", target_is_directory=True)
        except OSError:
            self.skipTest("brak uprawnien do tworzenia symlinkow")
        self.addCleanup(os.rmdir, self.box / "sym")
        self.refused("target_is_link", "-Recreate", target=self.box / "sym")

    def test_short_8_3_name(self):
        long_dir = self.box / "Bardzo dluga nazwa katalogu"
        os.rename(self.games, long_dir)
        buffer = ctypes.create_unicode_buffer(1024)
        ctypes.windll.kernel32.GetShortPathNameW(str(long_dir), buffer, 1024)
        if Path(buffer.value).name == long_dir.name:
            self.skipTest("wolumin nie tworzy nazw 8.3")
        self.refused("overlaps_game", "-Recreate", target=buffer.value, game=long_dir / "Gothic II")

    def test_subst_drive(self):
        letter = next((c for c in reversed(string.ascii_uppercase) if not os.path.exists(c + ":\\")), None)
        if not letter or subprocess.run(["subst.exe", f"{letter}:", str(self.box)], capture_output=True).returncode:
            self.skipTest("nie mozna utworzyc dysku subst")
        self.addCleanup(subprocess.run, ["subst.exe", f"{letter}:", "/D"], capture_output=True)
        self.refused("drive_root", "-Recreate", target=f"{letter}:\\")
        self.refused("overlaps_game", "-Recreate", target=f"{letter}:\\Gry")
        self.refused("overlaps_game", "-Recreate", target=self.games, game=f"{letter}:\\Gry\\Gothic II")

    def test_similar_name_is_not_a_parent(self):
        self.installed(target=self.box / "Gry2")  # granica katalogu: "Gry2" nie jest przodkiem ani czescia "Gry"
        self.assertTrue((self.box / "Gry2/System/Gothic2.exe").is_file())


class ProtectedPlaces(Base):
    def test_zenbridge_directory(self):
        self.refused("overlaps_zenbridge", "-Recreate", target=self.pkg)
        for inner in ("src", "bin", "worlds", "work", "config", "game-copy/nested"):
            with self.subTest(inner):
                self.refused("overlaps_zenbridge", "-Recreate", target=self.pkg / inner)

    def test_parent_of_zenbridge(self):
        pkg = self.make_package("Programy/ZenBridge")
        self.refused("overlaps_zenbridge", "-Recreate", target=self.box / "Programy", pkg=pkg)

    def test_union_source(self):
        union = self.box / "zrodla/Union"
        for rel in UNION:
            write(union / rel)
        for target in (union, union.parent, union / "Data"):
            with self.subTest(str(target)):
                self.refused("overlaps_source", "-Recreate", "-UnionFrom", str(union), target=target)

    def fake_profile(self):
        """Sztuczny profil z AppData jak u prawdziwego uzytkownika (bez niego PowerShell 5.1 nie ma gdzie pisac i test niczego by nie sprawdzal)."""
        profile = self.box / "Users/Ktos"
        write(profile / "Desktop/praca.txt")
        write(profile / "AppData/Local/praca.txt", "nie wolno skasowac")
        edition = "PowerShell" if "pwsh" in Path(SHELL).name.lower() else "Windows/PowerShell"
        return profile, profile / "AppData/Local/Microsoft" / edition / "StartupProfileData-NonInteractive"

    def test_user_profile(self):
        # Bez wyjatkow. Wlasny plik procesu PowerShella nie powstaje, bo jego nazwe zajmuje katalog; kazda inna zmiana jest bledem instalatora.
        profile, host_file = self.fake_profile()
        host_file.mkdir(parents=True)
        env = self.environment(USERPROFILE=str(profile))
        ps("exit", env=env)  # pierwszy start PowerShella tworzy w profilu puste katalogi
        for target in (profile, profile / "Desktop", profile.parent):
            with self.subTest(str(target)):
                self.refused("protected", "-Recreate", target=target, env=env)

    def test_only_host_file_changes_in_real_profile(self):
        # Jak u uzytkownika: plik procesu PowerShella nie jest zablokowany. Zapisuje go takze pusty skrypt, bez udzialu instalatora.
        profile, host_file = self.fake_profile()
        env = self.environment(USERPROFILE=str(profile))
        self.assertFalse(host_file.exists())
        ps("exit", env=env)
        self.assertTrue(host_file.is_file(), "kontrola: pusty skrypt powinien zapisac plik procesu PowerShella")
        first = host_file.stat().st_mtime_ns
        ps("exit", env=env)
        self.assertNotEqual(first, host_file.stat().st_mtime_ns, "kontrola: PowerShell zapisuje swoj plik przy kazdym starcie")
        self.refused("protected", "-Recreate", target=profile, env=env, host_file=str(host_file.relative_to(self.box)))

    def test_real_system_locations_validation_only(self):
        # Tylko walidacja: funkcja nie zapisuje i nie kasuje niczego.
        drive = os.environ["SystemDrive"] + "\\"
        profile = os.environ["USERPROFILE"]
        places = [drive, os.environ["SystemRoot"], os.environ["SystemRoot"] + "\\System32", os.environ["SystemRoot"] + "\\nowy", os.environ["ProgramFiles"], os.environ["ProgramData"],
                  profile, str(Path(profile).parent), profile + "\\Desktop", profile + "\\Documents", os.environ["LOCALAPPDATA"], os.environ["APPDATA"], drive + "$Recycle.Bin\\x"]
        script = f"$ErrorActionPreference='Stop'; . {quote(GUARD)}; " + "; ".join(
            f"try {{ [void](Assert-ZbTargetAllowed -Target {quote(p)} -GamePath {quote(self.game)} -PackageRoot {quote(self.pkg)}); 'ALLOWED={i};' }} catch {{ 'REFUSED={i}:' + $_ + ';' }}" for i, p in enumerate(places))
        _, out = ps(script)
        for i, place in enumerate(places):
            with self.subTest(place):
                self.assertRegex(Output.squeeze(out), rf"REFUSED={i}:\[ZB-SAFE:(protected|drive_root|overlaps_game)\]")
        self.assertNotIn("ALLOWED=", out)

    def test_malformed_paths(self):
        for target in ("Gry:x", "\\\\?\\" + str(self.games), "\\\\.\\C:\\", str(self.games) + ".", str(self.games) + " ", str(self.box / "Gr*"), str(self.box / "a:b"), "HKCU:\\Software", " "):
            with self.subTest(target):
                self.refused("path_invalid", "-Recreate", target=target)

    def test_target_is_a_file(self):
        self.refused("target_is_file", "-Recreate", target=self.box / "Dokumenty/praca.txt")


class Provenance(Base):
    def test_gothic_exe_alone_is_not_a_proof(self):
        other = self.box / "GO3"
        for rel in ("System/Gothic2.exe", "Data/Worlds_Addon.vdf", "System/Autorun/ZenBridgeNative.dll", "_work/Data/Worlds/moj.zen"):
            write(other / rel)
        self.refused("manifest_missing", "-Recreate", target=other)

    def test_existing_directory_without_recreate(self):
        before = snapshot(self.box)
        rc, _ = self.install(target=self.box / "Dokumenty")
        self.assertNotEqual(rc, 0)
        self.assertEqual(before, snapshot(self.box))

    def test_unrelated_directory(self):
        self.refused("manifest_missing", "-Recreate", target=self.box / "Dokumenty")

    def test_fabricated_manifest(self):
        write(self.box / "Dokumenty" / MANIFEST, "ZENBRIDGE-GAME-COPY 1\nEND\n")
        self.refused("receipt_missing", "-Recreate", target=self.box / "Dokumenty")

    def test_copy_moved_or_duplicated(self):
        self.installed()
        os.rename(self.target, self.box / "przeniesiona")
        self.refused("receipt_missing", "-Recreate", target=self.box / "przeniesiona")
        shutil.copytree(self.box / "przeniesiona", self.target)  # te same pliki pod stara sciezka, ale to inny katalog
        self.refused("manifest_location", "-Recreate")

    def test_manifest_removed_changed_truncated(self):
        self.installed()
        manifest = self.target / MANIFEST
        original = manifest.read_bytes()
        manifest.unlink()
        self.refused("manifest_missing", "-Recreate")
        manifest.write_bytes(original.replace(b"END\n", b"D dodane\nEND\n"))
        self.refused("manifest_invalid", "-Recreate")
        manifest.write_bytes(original[: len(original) // 2])
        self.refused("manifest_invalid", "-Recreate")

    def test_manifest_with_matching_receipt_but_bad_content(self):
        self.installed()
        manifest, receipts = self.target / MANIFEST, self.pkg / "config/local.game-copies.json"
        original = manifest.read_text(encoding="utf-8")
        entry = re.search(r"^F [0-9a-f]{64} \d+ .+$", original, re.M).group(0)
        bad = {"wyjscie poza katalog": original.replace(entry, entry.rsplit(" ", 1)[0] + " ..\\Gry\\Gothic II\\WARTOWNIK_GRY.txt"),
               "sciezka bezwzgledna": original.replace(entry, " ".join(entry.split(" ")[:3]) + f" {self.game}\\WARTOWNIK_GRY.txt"),
               "liczba plikow": re.sub(r"^files=\d+", "files=1", original, flags=re.M), "brak konca": original.replace("\nEND\n", "\n"),
               "obca wersja": original.replace("GAME-COPY 1", "GAME-COPY 9"), "powtorzony wpis": original.replace(entry, entry + "\n" + entry)}
        for name, text in bad.items():
            with self.subTest(name):
                self.assertNotEqual(text, original)
                manifest.write_bytes(text.encode("utf-8"))
                data = json.loads(receipts.read_text(encoding="utf-8"))
                data["game_copies"][0]["manifest_sha256"] = hashlib.sha256(manifest.read_bytes()).hexdigest()
                receipts.write_text(json.dumps(data), encoding="utf-8")
                self.refused("manifest_invalid", "-Recreate")

    def test_receipt_missing_or_damaged(self):
        self.installed()
        receipts = self.pkg / "config/local.game-copies.json"
        receipts.write_text("{uszkodzony", encoding="utf-8")
        self.refused("receipt_missing", "-Recreate")
        receipts.unlink()
        self.refused("receipt_missing", "-Recreate")
        self.refused("receipt_missing", "-Recreate", pkg=self.make_package("Drugi ZenBridge"))

    def test_unknown_user_content(self):
        self.installed()
        for rel in ("_work/Data/Worlds/moj_swiat.zen", "Saves/savegame1/SAVEDAT.SAV", "notatki.txt"):
            with self.subTest(rel):
                write(self.target / rel, "praca uzytkownika")
                self.assertIn(Path(rel).name.split(".")[0] if "Saves" not in rel else "Saves", self.refused("unknown_files", "-Recreate"))
                (self.target / rel).unlink()
                if rel.startswith("Saves"):
                    shutil.rmtree(self.target / "Saves")
        (self.target / "pusty katalog").mkdir()
        self.refused("unknown_files", "-Recreate")

    def test_hidden_unknown_file(self):
        self.installed()
        hidden = write(self.target / "ukryty.txt")
        ctypes.windll.kernel32.SetFileAttributesW(str(hidden), 0x2 | 0x4)
        self.refused("unknown_files", "-Recreate")

    def test_changed_or_missing_file(self):
        self.installed()
        script = self.target / "_work/Data/Scripts/Startup.d"
        original = script.read_text(encoding="utf-8")
        script.write_text("O" + original[1:], encoding="utf-8")  # ten sam rozmiar, inna tresc
        self.refused("file_changed", "-Recreate")
        script.unlink()
        self.refused("manifest_mismatch", "-Recreate")

    def test_junction_inside_copy(self):
        self.installed()
        self.junction(self.target / "link", self.box / "Dokumenty")
        self.refused("unknown_files", "-Recreate")
        os.rmdir(self.target / "link")
        shutil.rmtree(self.target / "_work")  # znany katalog podmieniony na link do cudzych danych
        self.junction(self.target / "_work", self.game / "_work")
        self.refused("unknown_files", "-Recreate")

    def test_hard_link(self):
        self.installed()
        os.link(self.target / "WARTOWNIK_GRY.txt", self.box / "drugie-dowiazanie.txt")
        self.refused("file_changed", "-Recreate")

    def test_file_in_use(self):
        self.installed()
        with open(self.target / "System/Gothic2.exe", "r+b"):
            before = {k: v for k, v in snapshot(self.box).items()}
            rc, out = self.install("-Recreate")
            self.assertNotEqual(rc, 0)
            self.assertIn("[ZB-SAFE:file_changed]", out)
            self.assertEqual(before, snapshot(self.box))


class CorrectUse(Base):
    def test_install_then_recreate(self):
        game_before = snapshot(self.game)
        self.installed()
        copy = snapshot(self.target)
        rest = {k: v for k, v in snapshot(self.box).items() if not k.startswith("kopia")}
        self.assertIn(MANIFEST, copy)
        rc, out = self.install("-Recreate")
        self.assertEqual(rc, 0, out[-900:])
        again = snapshot(self.target)
        copy.pop(MANIFEST), again.pop(MANIFEST)
        self.assertEqual(copy, again)
        self.assertEqual(game_before, snapshot(self.game))
        changed = {k for k, v in snapshot(self.box).items() if not k.startswith("kopia") and rest.get(k) != v}
        self.assertEqual(changed, {"ZenBridge\\config\\local.game-copies.json"})
        self.assertEqual(self.install("-Recreate")[0], 0)  # manifest po odtworzeniu tez jest wazny

    def test_default_target_and_config(self):
        self.installed(target=False)
        config = json.loads((self.pkg / "config/local.zenbridge.json").read_text(encoding="utf-8"))
        self.assertEqual(config["game_dir"], "game-copy")
        self.assertEqual(self.install("-Recreate", target=False)[0], 0)

    def test_empty_existing_directory_is_accepted(self):
        self.target.mkdir()
        self.installed()

    def test_new_directory_when_old_copy_has_user_files(self):
        self.installed()
        write(self.target / "_work/Data/Worlds/moj_swiat.zen", "praca uzytkownika")
        out = self.refused("unknown_files", "-Recreate")
        self.assertIn(str(self.target) + "-2", out)  # komunikat podaje bezpieczne polecenie
        self.installed(target=str(self.target) + "-2")
        self.assertEqual((self.target / "_work/Data/Worlds/moj_swiat.zen").read_text(encoding="utf-8"), "praca uzytkownika")
        config = json.loads((self.pkg / "config/local.zenbridge.json").read_text(encoding="utf-8"))
        self.assertEqual(Path(config["game_dir"]), Path(str(self.target) + "-2"))

    def test_missing_guard_file_stops_installer(self):
        (self.pkg / "ZenBridge-PathGuard.ps1").unlink()
        before = snapshot(self.box)
        rc, _ = self.install("-Recreate", target=self.games)
        self.assertNotEqual(rc, 0)
        self.assertEqual(before, snapshot(self.box))


class Races(Base):
    """Zmiana na dysku miedzy walidacja a operacja."""

    def clear(self, after_verify):
        receipt = self.pkg / "config/local.game-copies.json"
        return ps(f"$ErrorActionPreference='Stop'; . {quote(GUARD)}; $lock = Lock-ZbDirectory {quote(self.target)}; try {{ Clear-ZbGameCopy -RealPath {quote(self.target)} -ReceiptFile {quote(receipt)} "
                  f"-AfterVerify {{ {after_verify} }} }} finally {{ $lock.Dispose() }}", cwd=self.box)

    def test_target_cannot_be_swapped_while_locked(self):
        self.installed()
        rc, out = self.clear(f"try {{ [IO.Directory]::Move({quote(self.target)}, {quote(self.box / 'inna')}); 'PRZENIESIONO' }} catch {{ 'ZABLOKOWANE' }}; "
                             f"try {{ [IO.File]::WriteAllText({quote(self.target / 'WARTOWNIK_GRY.txt')}, 'nowa tresc'); 'NADPISANO' }} catch {{ 'PLIK-ZABLOKOWANY' }}")
        self.assertIn("ZABLOKOWANE", out)
        self.assertIn("PLIK-ZABLOKOWANY", out)
        self.assertNotIn("PRZENIESIONO", out)
        self.assertNotIn("NADPISANO", out)
        self.assertEqual(rc, 0, out[-600:])

    def test_file_created_after_verification_survives(self):
        self.installed()
        late = self.target / "_work/Data/Scripts/w ostatniej chwili.txt"
        rc, out = self.clear(f"[IO.File]::WriteAllText({quote(late)}, 'praca uzytkownika')")
        self.assertNotEqual(rc, 0)
        self.assertIn("[ZB-SAFE:appeared_during_removal]", out)
        self.assertEqual(late.read_text(encoding="utf-8"), "praca uzytkownika")

    def test_directory_replaced_by_junction_before_lock(self):
        self.installed()
        os.rename(self.target, self.box / "odsunieta")
        self.junction(self.target, self.games)
        before = snapshot(self.box)
        rc, out = ps(f"$ErrorActionPreference='Stop'; . {quote(GUARD)}; $l = Lock-ZbDirectory {quote(self.target)}")
        self.assertNotEqual(rc, 0)
        self.assertIn("[ZB-SAFE:target_changed]", out)
        self.assertEqual(before, snapshot(self.box))


class OtherScripts(Base):
    def test_no_recursive_removal_in_shipped_powershell(self):
        for path in (ROOT / "scripts/portable").glob("*.*"):
            if path.suffix.lower() in {".ps1", ".cmd"}:
                text = path.read_text(encoding="utf-8")
                self.assertNotRegex(text, r"(?i)Remove-Item[^\n]*-Recurse|\brd\s+/s|\brmdir\s+/s|robocopy[^\n]*/(MIR|PURGE|MOVE?)\b", path.name)

    def test_native_test_game_refuses_foreign_target(self):
        script = ROOT / "scripts/native/New-NativeTestGame.ps1"
        for extra in (["-Recreate"], ["-Restore", "Speech"]):
            before = snapshot(self.box)
            done = subprocess.run([SHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), "-Target", str(self.games), *extra], capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=120)
            self.assertNotEqual(done.returncode, 0)
            self.assertIn("[ZB-SAFE:outside]", Output(done.stdout + done.stderr))
            self.assertEqual(before, snapshot(self.box))

    def test_work_directory_removal(self):
        base = self.box / "projekt"
        write(base / "build/robocze/a/b.txt")
        run = lambda path: ps(f"$ErrorActionPreference='Stop'; . {quote(GUARD)}; Remove-ZbWorkDirectory -Path {quote(path)} -Within {quote(base)}")
        for path, code in ((self.games, "outside"), (base, "outside"), (self.box, "outside")):
            before = snapshot(self.box)
            self.assertIn(f"[ZB-SAFE:{code}]", run(path)[1])
            self.assertEqual(before, snapshot(self.box))
        self.junction(base / "build/robocze/link", self.games)
        before = snapshot(self.box)
        self.assertIn("[ZB-SAFE:link_in_copy]", run(base / "build/robocze")[1])
        self.assertEqual(before, snapshot(self.box))
        os.rmdir(base / "build/robocze/link")
        self.assertEqual(run(base / "build/robocze")[0], 0)
        self.assertFalse((base / "build/robocze").exists())

    def test_package_output_directory(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        self.addCleanup(sys.path.remove, str(ROOT / "scripts"))
        import package_output
        for name in ("..", "a/b", "a\\b", "C:", "", ".", "x."):
            with self.subTest(name), self.assertRaises(SystemExit):
                package_output.prepare(self.box / "out", name, "SHA256SUMS.txt")
        for out, name in ((self.box, "Gry"), (self.games, "Gothic II"), (ROOT.parent, ROOT.name)):
            before = snapshot(self.box)
            with self.subTest(name), self.assertRaises(SystemExit):
                package_output.prepare(out, name, "SHA256SUMS.txt")
            self.assertEqual(before, snapshot(self.box))
        built = package_output.prepare(self.box / "out", "paczka", "SHA256SUMS.txt")
        data = write(built / "bin/plik.txt", "tresc")
        write(built / "SHA256SUMS.txt", hashlib.sha256(data.read_bytes()).hexdigest() + "  bin/plik.txt\n")
        extra = write(built / "moje notatki.txt")
        with self.assertRaises(SystemExit):
            package_output.prepare(self.box / "out", "paczka", "SHA256SUMS.txt")
        self.assertTrue(extra.is_file() and data.is_file())
        extra.unlink()
        self.assertEqual(list(package_output.prepare(self.box / "out", "paczka", "SHA256SUMS.txt").iterdir()), [])
        self.junction(self.box / "out/link", self.games)
        with self.assertRaises(SystemExit):
            package_output.prepare(self.box / "out", "link", "SHA256SUMS.txt")

    def test_extract_worlds_keeps_user_files(self):
        sys.path.insert(0, str(ROOT / "scripts/portable"))
        self.addCleanup(sys.path.remove, str(ROOT / "scripts/portable"))
        import extract_worlds
        source, target = write(self.box / "nowy.zen", "oryginal"), write(self.box / "worlds/OLDWORLD.ZEN", "zmieniony przez uzytkownika")
        extract_worlds.place(source, target)
        self.assertEqual(target.read_text(encoding="utf-8"), "oryginal")
        kept = [p for p in target.parent.iterdir() if p != target]
        self.assertEqual([p.read_text(encoding="utf-8") for p in kept], ["zmieniony przez uzytkownika"])
        extract_worlds.place(write(self.box / "nowy.zen", "oryginal"), target)  # identyczny plik: bez kolejnej kopii
        self.assertEqual(len(list(target.parent.iterdir())), 2)


class Result(unittest.TextTestResult):
    """W GitHub Actions kazda porazka jest tez adnotacja przebiegu (widoczna bez logowania)."""

    def _annotate(self, test, err):
        if os.environ.get("GITHUB_ACTIONS"):
            text = re.sub(r"\x1b\[[0-9;]*m|\s+", " ", str(err[1]))
            print(f"\n::error title={SHELL} {str(test).split()[0]}::{text[:350]} [...] {text[-900:]}".replace("%", "%25"), flush=True)

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._annotate(test, err)

    def addError(self, test, err):
        super().addError(test, err)
        self._annotate(test, err)

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"\n::notice title={SHELL} {str(test).split()[0]}::pominiety: {reason}", flush=True)

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            self._annotate(subtest, err)


if __name__ == "__main__":
    unittest.main(testRunner=unittest.TextTestRunner(resultclass=Result))
