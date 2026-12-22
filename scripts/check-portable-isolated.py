"""Test przenosnosci pakietu w izolowanym srodowisku (bez osobnego komputera).

Uzycie: build\\tools-python\\python.exe -I scripts\\check-portable-isolated.py <zenbridge-portable.zip>

Pakiet ZIP jest rozpakowywany poza repozytorium do katalogu ze spacja i polskimi znakami ("ąę"; profile uzytkownikow
z polskimi literami sa czeste), uruchamiany z oczyszczonym srodowiskiem (bez PYTHONPATH, minimalny PATH, przekierowany
profil) i bez dostepu do src/, build/ i narzedzi kompilacji repozytorium. Sprawdza: sumy SHA-256, brak plikow gry i
danych prywatnych (nazwa uzytkownika i sciezka repozytorium), polecenie describe, nowy swiat, dodanie obiektow, zapis z
weryfikacja i brak zaleznosci od repozytorium. Zmierzone 2026-12-20: katalog z "ąę" ujawnil blad, ktory naprawia manifest
UTF-8 programu zenbridge-offline (src/offline/zenbridge-utf8.manifest)."""
import hashlib, json, os, re, subprocess, sys, time, urllib.error, urllib.request, zipfile
from pathlib import Path

ZIP = Path(sys.argv[1])
base = Path(os.environ["LOCALAPPDATA"]) / "Temp" / ("zb iso ąę " + time.strftime("%H%M%S"))
pkg, home, tmp, work = base / "pkg", base / "home", base / "tmp", base / "cwd"
for d in (pkg, home, tmp, work):
    d.mkdir(parents=True)
with zipfile.ZipFile(ZIP) as z:
    z.extractall(pkg)
root = next(p for p in pkg.iterdir() if p.is_dir()) if not (pkg / "zenbridge.cmd").exists() else pkg
results = []
def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name, str(detail)[:300], flush=True)

# 1. sumy kontrolne
bad = []
for line in (root / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
    m = re.match(r"([0-9a-fA-F]{64})\s+\*?(.+)", line.strip())
    if not m:
        continue
    f = root / m.group(2).replace("/", os.sep)
    if not f.exists() or hashlib.sha256(f.read_bytes()).hexdigest() != m.group(1).lower():
        bad.append(m.group(2))
check("sha256sums_match", not bad, bad[:5])
# 1b. licencje: MIT projektu i tekst kazdego komponentu wymienionego w THIRD_PARTY_NOTICES.md
notices = (root / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
named = sorted(set(re.findall(r"`([A-Za-z0-9-]+\.txt)`", notices)))
absent = [n for n in named if not (root / "third_party/licenses" / n).is_file() or (root / "third_party/licenses" / n).stat().st_size < 300]
check("license_mit_present", (root / "LICENSE").read_text(encoding="utf-8").startswith("MIT License"))
check("third_party_license_texts_present", len(named) >= 11 and not absent and (root / "runtime/python/LICENSE.txt").is_file(), absent or len(named))
# 1c. instalator ma modul ochrony przed skasowaniem danych i nie zawiera rekurencyjnego kasowania
installer = (root / "Install-ZenBridge.ps1").read_text(encoding="utf-8")
check("installer_path_guard_present", (root / "ZenBridge-PathGuard.ps1").is_file() and "Assert-ZbTargetAllowed" in installer and not re.search(r"Remove-Item[^\n]*-Recurse", installer))
# 2. brak plikow gry i danych prywatnych
forbidden_ext = {".zen", ".vdf", ".mod", ".mds", ".mdl", ".mrm", ".tga", ".wav", ".mp3", ".bik", ".dat"}
files = [p for p in root.rglob("*") if p.is_file()]
check("no_game_files", not [p for p in files if p.suffix.lower() in forbidden_ext], [str(p.relative_to(root)) for p in files if p.suffix.lower() in forbidden_ext][:5])
repo = Path(__file__).resolve().parents[1]
user = os.environ.get("USERNAME", "").encode()
needles = [n for n in (user, str(repo).encode(), b"@gmail.") if n]
hits = []
for p in files:
    if p.suffix.lower() in {".exe", ".dll", ".pyd", ".zip"}:
        continue
    data = p.read_bytes()
    for n in needles:
        if n in data:
            hits.append((str(p.relative_to(root)), n.decode()))
check("no_private_paths_in_text_files", not hits, hits[:5])
binhits = []
for p in files:
    if p.suffix.lower() in {".exe", ".dll", ".pyd"}:
        data = p.read_bytes()
        for n in [user] if user else []:
            if n in data:
                binhits.append((str(p.relative_to(root)), n.decode()))
print("INFO binaries mentioning private strings (PDB paths etc.):", binhits)

# 3. uruchomienie z oczyszczonym srodowiskiem
sysroot = os.environ.get("SystemRoot", r"C:\Windows")
env = {"SystemRoot": sysroot, "ComSpec": sysroot + r"\System32\cmd.exe", "PATH": sysroot + r"\System32",
       "USERPROFILE": str(home), "HOME": str(home), "TEMP": str(tmp), "TMP": str(tmp), "LOCALAPPDATA": str(home), "APPDATA": str(home)}
# liczba polecen, ktorej oczekuje biezacy kod repozytorium (pakiet ze starszego kodu nie przejdzie)
reference = subprocess.run([sys.executable, "-m", "zenbridge", "stdio"], cwd=repo, env=dict(os.environ, PYTHONPATH=str(repo / "src/app"), PYTHONIOENCODING="utf-8"),
                           input='{"command": "describe"}\n{"command": "shutdown"}\n', capture_output=True, text=True, encoding="utf-8", timeout=60)
repo_count = json.loads(reference.stdout.splitlines()[0])["result"]["command_count"]
proc = subprocess.Popen([sysroot + r"\System32\cmd.exe", "/c", str(root / "zenbridge.cmd"), "stdio"], cwd=work, env=env,
                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
def call(command, **params):
    proc.stdin.write(json.dumps({"command": command, "params": params}) + "\n"); proc.stdin.flush()
    return json.loads(proc.stdout.readline())
try:
    d = call("describe")
    count = d.get("result", {}).get("command_count")
    check("describe_count_equals_repository", count == repo_count and count > 200, f"pakiet {count}, repozytorium {repo_count}")
    r = call("new_world", name="ISO_TEST"); check("new_world", r.get("ok"), r)
    r = call("add_object", type="zCVobStartpoint", name="START", position=[0, 100, 0]); check("add_object", r.get("ok"), r)
    r = call("add_object", type="zCVobLight", name="LIGHT_ISO", position=[0, 300, 0]); check("add_light", r.get("ok"), r)
    r = call("status"); check("status_unsaved_changes", r.get("ok"), json.dumps(r)[:200])
    r = call("save_world", name="iso_saved"); check("save_world_verified", r.get("ok"), json.dumps(r)[:300])
    r = call("close_world"); check("close_world", r.get("ok"), r)
    call("shutdown")
finally:
    try:
        proc.stdin.close(); proc.wait(timeout=30)
    except Exception:
        proc.kill()
err = proc.stderr.read()

# 4. HTTP i GUI z tego samego pakietu: strona, odmowa bez tokena, polecenia z tokenem, zapisany swiat otwarty ponownie, zakonczenie
server = subprocess.Popen([sysroot + r"\System32\cmd.exe", "/c", str(root / "zenbridge.cmd"), "serve"], cwd=work, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
try:
    hello = json.loads(server.stdout.readline())
    def http(path, body=None, token=None):
        request = urllib.request.Request(hello["url"].rstrip("/") + path, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json", **({"X-ZenBridge-Token": token} if token else {})})
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.status, response.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")
    status, page = http("/")
    check("gui_page_served_with_all_tabs", status == 200 and all(f'data-tab="{t}"' in page for t in ("changes", "assets", "geometry", "commands", "effects", "spawn")), status)
    status, body = http("/api", {"command": "status", "params": {}})
    check("http_without_token_refused", status == 401, status)
    status, body = http("/api", {"command": "describe", "params": {}}, hello["token"])
    check("http_describe", status == 200 and json.loads(body)["result"]["command_count"] == repo_count, status)
    saved_world = next(p for p in base.rglob("iso_saved.ZEN"))
    status, body = http("/api", {"command": "open_world", "params": {"path": str(saved_world)}}, hello["token"])
    check("http_open_saved_world_non_ascii_path", status == 200 and json.loads(body).get("ok") is True, body)
    status, body = http("/api", {"command": "find_objects", "params": {"name_contains": "LIGHT_ISO"}}, hello["token"])
    check("http_saved_world_has_the_light", json.loads(body)["result"]["total_matches"] == 1, body)
    http("/api", {"command": "shutdown", "params": {}}, hello["token"])
    server.wait(timeout=30)
    check("http_server_exits_after_shutdown", server.returncode == 0, server.returncode)
except Exception as e:  # noqa: BLE001
    check("http_part_completed", False, f"{type(e).__name__}: {e}")
finally:
    if server.poll() is None:
        subprocess.run([sysroot + r"\System32\taskkill.exe", "/PID", str(server.pid), "/T", "/F"], capture_output=True)
check("stderr_has_no_traceback", "Traceback" not in err, err[:300])
# gdzie powstaly pliki robocze (nie w repozytorium)
created = [str(p) for p in base.rglob("*") if p.is_file() and p.suffix.lower() == ".zen"]
check("saved_world_inside_isolated_tree", len(created) >= 1 and all(str(base) in c for c in created), created[:3])
check("no_dependency_on_repository", not any(str(repo).lower() in (l or "").lower() for l in err.splitlines()), err[:200])
failed = [n for n, ok in results if not ok]
print(f"{'PASSED' if not failed else 'FAILED'}: {len(results)-len(failed)}/{len(results)} -> {base}")
sys.exit(1 if failed else 0)
