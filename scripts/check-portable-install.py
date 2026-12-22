"""Test instalacji pakietu z prawdziwa gra w katalogu z polskimi znakami (ok. 1,5 GB wolnego miejsca, kilka minut).

Uzycie: build\\tools-python\\python.exe -I scripts\\check-portable-install.py <zenbridge-portable.zip> --game <katalog Gothic II> --union <katalog z plikami Union> [--keep]

Rozpakowuje pakiet do "...\\zb inst ąę <czas>", uruchamia Install-ZenBridge.ps1 (gra jest tylko czytana), potem z zainstalowanego pakietu:
-Recreate na kopii utworzonej przez ten test (nietknieta: odtworzona, w PowerShell 7, jesli jest; po uzyciu podgladu: odmowa bez zmian),
otwarcie wypakowanego OLDWORLD, podglad w prawdziwym Gothic II z kopii instalatora, dodanie obiektu i odczyt z silnika, zapis, ponowne otwarcie.
Sprawdza tez, ze oryginalna gra sie nie zmienila (sciezki, rozmiary, czasy modyfikacji wszystkich plikow i SHA-256 plikow System)."""
import argparse, hashlib, json, os, shutil, subprocess, sys, time, urllib.error, urllib.request, zipfile
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("zip"); parser.add_argument("--game", required=True); parser.add_argument("--union", required=True); parser.add_argument("--keep", action="store_true"); parser.add_argument("--dir-name", default="zb inst ąę", help="nazwa katalogu instalacji (domyślnie ze spacją i polskimi znakami)")
args = parser.parse_args()
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
game = Path(args.game).resolve()
base = Path(os.environ["LOCALAPPDATA"]) / "Temp" / (args.dir_name + " " + time.strftime("%H%M%S"))
base.mkdir(parents=True)
target = base.parent / ("zbgame-" + time.strftime("%H%M%S"))  # kopia gry: tylko ASCII
if target.exists():
    sys.exit(f"{target} juz istnieje; uruchom ponownie")  # na koncu usuwamy tylko katalog, ktory powstal w tym przebiegu
results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name, str(detail)[:300], flush=True)


def snapshot(folder, everything=False):
    out = {}
    for p in sorted(folder.rglob("*")):
        if p.is_file():
            st = p.stat()
            rel = p.relative_to(folder).as_posix()
            digest = hashlib.sha256(p.read_bytes()).hexdigest() if everything or rel.lower().startswith("system/") else ""
            out[rel] = (st.st_size, st.st_mtime_ns, digest)
    return out


server = None
try:
    before = snapshot(game)
    with zipfile.ZipFile(args.zip) as z:
        z.extractall(base)
    root = next(p for p in base.iterdir() if (p / "zenbridge.cmd").exists())
    pwsh = shutil.which("pwsh.exe") or next((str(p) for p in [Path(os.environ["ProgramFiles"]) / "PowerShell/7/pwsh.exe"] if p.is_file()), None)
    def run_installer(*extra, shell="powershell.exe"):
        return subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(root / "Install-ZenBridge.ps1"), "-GamePath", str(game), "-UnionFrom", str(Path(args.union).resolve()), *extra],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1500)

    # Union nie startuje z takiej sciezki: domyslna lokalizacja musi zostac odrzucona przed kopiowaniem, a -Target w ASCII przyjety.
    refused = run_installer()
    check("default_target_with_polish_characters_refused_before_copying", refused.returncode != 0 and "-Target" in (refused.stderr + refused.stdout) and not (root / "game-copy").exists(), refused.returncode)
    install = run_installer("-Target", str(target))
    check("installer_exit_0", install.returncode == 0, (install.stderr or install.stdout)[-300:])
    for rel in ("System/Gothic2.exe", "System/Union.patch", "System/Autorun/ZenBridgeNative.dll"):
        check("game_copy_" + rel, (target / rel).is_file())
    for rel in ("worlds/OLDWORLD.ZEN", "worlds/NEWWORLD.ZEN", "config/local.zenbridge.json"):
        check("installed_" + rel, (root / rel).is_file())
    MANIFEST = "ZENBRIDGE_GAME_COPY.txt"
    content = lambda files: {k: (v[0], v[2]) for k, v in files.items() if k != MANIFEST}
    first = snapshot(target, everything=True)
    check("manifest_written", MANIFEST in first and (root / "config/local.game-copies.json").is_file())
    again = run_installer("-Target", str(target), "-Recreate", shell=pwsh or "powershell.exe")
    check("recreate_untouched_copy" + ("_powershell7" if pwsh else ""), again.returncode == 0 and content(snapshot(target, everything=True)) == content(first), (again.stderr or again.stdout)[-300:])
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
    server = subprocess.Popen(["cmd.exe", "/c", str(root / "zenbridge.cmd"), "serve"], cwd=base, env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
    hello = json.loads(server.stdout.readline())

    def call(command, **params):
        request = urllib.request.Request(hello["url"].rstrip("/") + "/api", data=json.dumps({"command": command, "params": params}).encode(),
                                         headers={"Content-Type": "application/json", "X-ZenBridge-Token": hello["token"]})
        try:
            with urllib.request.urlopen(request, timeout=900) as response:
                payload = json.loads(response.read())
        except urllib.error.HTTPError as e:
            payload = json.loads(e.read())
        if not payload.get("ok"):
            raise RuntimeError(f"{command}: {payload.get('error')}")
        return payload["result"]

    call("open_world", path=str(root / "worlds" / "OLDWORLD.ZEN"))
    status = call("status")
    check("engine_uses_installed_copy", str(target).lower() == str(status.get("game_dir", "")).replace("/", "\\").lower(), status.get("game_dir"))
    preview = call("refresh_preview")
    check("preview_current_in_real_engine", preview["preview"]["current"] is True and preview["preview"]["binding"]["matched"] > 1000, json.dumps(preview["preview"])[:250])
    start = call("find_objects", type="zCVob", limit=1)["objects"][0]["position"]
    added = call("add_object", type="zCVob", name="ZB_INSTALL_TEST", position=start, visual="NW_HARBOUR_BARREL_01.3DS")["id"]
    call("refresh_preview")
    seen = call("engine_object", id=added)
    check("added_object_seen_by_engine", seen.get("status") == "matched", json.dumps(seen)[:250])
    shot = call("screenshot", name="install-test")
    check("screenshot_from_engine", Path(shot["path"]).stat().st_size > 20000, Path(shot["path"]).stat().st_size)
    saved = call("save_world", name="install_test")
    check("save_verified", saved["verified"] is True, json.dumps(saved.get("verification", {}))[:200])
    call("open_world", path=saved["path"])
    check("saved_world_reopens_with_object", call("find_objects", name_contains="ZB_INSTALL_TEST")["total_matches"] == 1)
    call("shutdown")
    server.wait(timeout=120)
    check("server_exits", server.returncode == 0, server.returncode)
    used = snapshot(target, everything=True)
    for shell in filter(None, ("powershell.exe", pwsh)):
        refused = run_installer("-Target", str(target), "-Recreate", shell=shell)
        text = "".join((refused.stderr + refused.stdout).split())
        check("recreate_after_preview_refused_nothing_changed_" + Path(shell).stem, refused.returncode != 0 and "[ZB-SAFE:" in text and snapshot(target, everything=True) == used, text[text.find("[ZB-SAFE:"):][:120])
except Exception as e:  # noqa: BLE001
    check("completed", False, f"{type(e).__name__}: {e}")
finally:
    if server is not None and server.poll() is None:
        subprocess.run(["taskkill.exe", "/PID", str(server.pid), "/T", "/F"], capture_output=True)
after = snapshot(game)
check("original_game_unchanged", before == after, [k for k in set(before) | set(after) if before.get(k) != after.get(k)][:5])
if not args.keep:
    time.sleep(3)
    shutil.rmtree(base, ignore_errors=True)
    subprocess.run(["cmd.exe", "/c", "rmdir", "/s", "/q", str(target)], capture_output=True)  # pliki tylko do odczytu z gry
failed = [n for n, ok in results if not ok]
print(f"{'PASSED' if not failed else 'FAILED'}: {len(results) - len(failed)}/{len(results)}")
sys.exit(1 if failed else 0)
