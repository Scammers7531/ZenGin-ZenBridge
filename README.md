# ZenGin ZenBridge — edytor światów ZEN Gothic II dla AI (1.0.0-rc.3)

**Polski** · [English version](README.en.md)

[![MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE) [![CI](https://github.com/Scammers7531/ZenGin-ZenBridge/actions/workflows/offline-ci.yml/badge.svg?branch=main)](https://github.com/Scammers7531/ZenGin-ZenBridge/actions/workflows/offline-ci.yml)

**Edytor światów Gothic II Noc Kruka, zaprojektowany przede wszystkim dla agentów AI.**

Agent otwiera świat, rozgląda się po nim, przestawia obiekty, sprawdza efekt w oryginalnym silniku gry i zapisuje wynik — przez jeden interfejs poleceń JSON, bez klikania i bez symulowania myszy. Człowiek może w tym czasie patrzeć, co agent robi, w opcjonalnym GUI.

> **To jest kandydat do wydania, [1.0.0-rc.3](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.3), a nie stabilna wersja 1.0.** Usuwa błąd RC1 i RC2, przez który gra mogła zatrzymać się przy wczytywaniu świata z nowymi obiektami `.3DS`. Światy edytowane w RC1 lub RC2 [sprawdź i napraw](docs/REPAIR_RC_WORLDS.md). Zapis światów jest eksperymentalny. Pracuj wyłącznie na kopiach. Zobacz [ograniczenia](#ograniczenia).

![GUI ZenBridge: drzewo obiektów Khorinis, podgląd 3D z oryginalnego silnika Gothic II i trzy beczki dodane przez API](docs/images/zenbridge-gui.jpg)

ZenBridge jest programową alternatywą dla Spacera II w modowaniu Gothica. [Jak zacząć](#jak-zacząć) · [Użycie przez AI](docs/AI_USAGE.md) · [API](docs/APP.md) · [Zgodność](docs/COMPATIBILITY.md)

## Co potrafi

| | |
|---|---|
| **Jednolite API** | 244 polecenia za jednym interfejsem (stdio albo HTTP na `127.0.0.1`). Agent odkrywa je sam poleceniem `describe`. |
| **Edycja świata** | VOby (dodawanie, usuwanie, przesuwanie, obracanie, właściwości, hierarchia, prefaby, operacje masowe) i WayNet (punkty, połączenia, analiza, ścieżki). |
| **Geometria poziomu** | Edycja ścian, materiałów, UV, portali i sektorów, scalanie światów i siatek; siatkę, BSP i oświetlenie kompiluje oryginalny silnik. |
| **Obiekty specjalne** | Triggery, movery, tory kamer, strefy, NPC i klasy tworzone przez sam silnik; składanie moda (`mod_build`). |
| **Podgląd 3D** | Renderuje oryginalny silnik Gothic II, nie przybliżenie. Zrzuty PNG z informacją, której rewizji świata dotyczą. |
| **Kamera** | Programowe ustawianie i ruch kamery, automatyczne kadrowanie na obiekt albo obszar. |
| **Rozpoznawanie obiektów na obrazie** | `observe` zwraca klatkę z listą widocznych obiektów i ich identyfikatorami, `pick` mówi, co jest pod pikselem, `object_visibility` — czy obiekt nie jest zasłonięty. |
| **Modele i rozmieszczanie** | Podgląd modelu przed wstawieniem, ocena miejsca (podłoże, nachylenie, kolizje, odstępy), stawianie obiektów na podłożu. |
| **Synchronizacja na żywo** | Przesunięcia, obroty, usunięcia i dodanie prostego obiektu trafiają do działającej gry w ułamku sekundy, bez przeładowania świata. |
| **Bezpieczeństwo pracy** | Praca na kopii, undo/redo, zapis do nowego pliku z kopią zapasową i weryfikacją przez ponowny odczyt, odtworzenie sesji po awarii programu lub gry. Świat odczytany z błędami nie zapisze się po cichu. |
| **GUI (opcjonalne)** | Strona w przeglądarce do obserwowania pracy agenta i ręcznego debugowania. Agent jej nie potrzebuje. |

Edycja, WayNet, zapytania i zapis działają **także bez gry**. Gothic II jest potrzebny do podglądu 3D i percepcji.

## Tak to wygląda

| Pięć beczek rozstawionych automatycznie przez `evaluate_placement`: na podłożu, bez przecięć | Klatka z `observe`: agent dostaje do niej identyfikator beczki, jej prostokąt w pikselach i odległość |
|---|---|
| ![Pięć beczek postawionych automatycznie na leśnej drodze pod Khorinis](docs/images/zenbridge-rozmieszczanie.jpg) | ![Beczka na rozstaju dróg w klatce z polecenia observe](docs/images/zenbridge-observe.jpg) |

Zrzuty pochodzą z działającego ZenBridge i kopii Gothic II Noc Kruka. Widoczna na nich grafika gry należy do jej właścicieli praw (Gothic II: Piranha Bytes / THQ Nordic) i jest pokazana wyłącznie w celu ilustracji działania narzędzia. Repozytorium nie zawiera plików gry. ZenBridge nie jest powiązany z twórcami ani wydawcą gry.

## Jak zacząć

**Najprościej: gotowa paczka (Windows 10 lub 11, x64).**

1. Pobierz `zenbridge-1.0.0-rc.3-windows-x64.zip` z [wydania v1.0.0-rc.3](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.3) i rozpakuj do dowolnego folderu.
2. Uruchom `Install-ZenBridge.cmd`. Instalator tworzy osobną kopię Twojej gry i nie zmienia oryginału. Do podglądu 3D potrzebny jest Union 1.0m.
3. Uruchom `zenbridge.cmd`.

Szczegóły: [instalacja](docs/INSTALLATION.md), [przewodnik użytkownika](docs/USER_GUIDE.md). Paczka nie zawiera plików gry ani Union.

**Poniższe kroki dotyczą budowania z repozytorium.**

Potrzebny jest Windows 10 lub 11. Są dwa etapy: **A** wystarcza do edycji światów, **B** dodaje podgląd 3D.

### A. Edycja światów (bez gry)

Zainstaluj: [Git](https://git-scm.com/download/win), [Python 3.10+](https://www.python.org/downloads/windows/) (dostępny jako `python`), [CMake 3.20+](https://cmake.org/download/) oraz [Visual Studio 2022 Build Tools](https://visualstudio.microsoft.com/downloads/) z pakietem „Desktop development with C++”.

W PowerShellu:

```powershell
git clone -c core.autocrlf=false https://github.com/Scammers7531/ZenGin-ZenBridge.git
```

```powershell
cd ZenGin-ZenBridge
```

```powershell
& "$env:ProgramFiles\Git\bin\bash.exe" scripts/fetch-zenkit.sh
```

```powershell
cmake -S . -B build -G "Visual Studio 17 2022" -A x64
```

```powershell
cmake --build build --config Release --parallel
```

Gotowe. Uruchom program:

```powershell
.\zenbridge.cmd
```

Otworzy się GUI w przeglądarce. Wpisz ścieżkę do **kopii** pliku `.ZEN` i kliknij „Otwórz”. Światy gry są spakowane w archiwach VDF; do ich wypakowania służy np. GothicVDFS.

> Bez kompilatora: workflow [offline-portable-windows](https://github.com/Scammers7531/ZenGin-ZenBridge/actions/workflows/offline-portable-windows.yml) buduje gotowy `zenbridge-offline.exe` (artefakt wymaga zalogowania do GitHuba). Rozpakuj go i przed uruchomieniem `zenbridge.cmd` wskaż zmienną `ZENBRIDGE_OFFLINE_EXE` na ten plik.

### B. Podgląd 3D w oryginalnym silniku

Z repozytorium ten etap wykonuje się ręcznie (w paczce robi to instalator). Jest przeznaczony dla osób obeznanych z moddingiem Gothica.

1. Przygotuj **osobną kopię** Gothic II Noc Kruka 2.6 z zainstalowanym Union 1.0m. Uruchom ją raz ręcznie, żeby gra zakończyła konfigurację pierwszego uruchomienia, i ustaw w jej `System\Gothic.ini` wartość `playLogoVideos=0`.
2. Zbuduj 32-bitową wtyczkę. Potrzebuje dwóch SDK (oba BSD-3-Clause), w przypiętych rewizjach:

   ```powershell
   git clone https://gitlab.com/union-framework/union-api.git reference/apis/union-api
   ```

   ```powershell
   git -C reference/apis/union-api checkout 167c5573653a8d89c1fee01865b1ac4502935e3f
   ```

   ```powershell
   git -C reference/apis/union-api submodule update --init --recursive
   ```

   ```powershell
   git clone https://gitlab.com/union-framework/gothic-api.git reference/apis/gothic-api
   ```

   ```powershell
   git -C reference/apis/gothic-api checkout 6e554b0acb199c9544037fb7136e07fad44a2fc4
   ```

   ```powershell
   cmake -S src/native -B build/integration-native-x86 -G "Visual Studio 17 2022" -A Win32
   ```

   ```powershell
   cmake --build build/integration-native-x86 --config Release
   ```

3. Wskaż kopię gry w pliku `config\local.zenbridge.json`:

   ```json
   { "game_dir": "C:/Games/Gothic2-Test" }
   ```

4. Uruchom `.\zenbridge.cmd`, otwórz świat i kliknij „Odśwież podgląd”. Program sam wgra wtyczkę do kopii gry i uruchomi ją w oknie. Pierwszy podgląd trwa około 45 sekund.

ZenBridge odmawia uruchomienia silnika z katalogu `game/` w repozytorium, który jest zarezerwowany na nietykalny oryginał. Kroki B są sprawdzone na komputerze deweloperskim; nie przeszły jeszcze niezależnego testu na czystej maszynie — jeśli coś się nie zgadza, [zgłoś to](https://github.com/Scammers7531/ZenGin-ZenBridge/issues).

## Jak podłączyć agenta AI

ZenBridge nie jest związany z żadnym modelem ani dostawcą. Wystarczy agent, który umie uruchomić program albo wysłać żądanie HTTP (np. Claude Code, Codex, Cursor albo własny skrypt).

**Najprościej:** otwórz agenta w katalogu `ZenGin-ZenBridge` i wklej mu:

```text
Masz do dyspozycji ZenBridge, edytor światów Gothic II. Uruchom `.\zenbridge.cmd stdio` jako proces
i rozmawiaj z nim: jedno polecenie JSON w wierszu na stdin, jedna odpowiedź JSON w wierszu na stdout.
Zacznij od {"command": "describe"}. Instrukcja: docs/APP.md.
Pracuj tylko na kopiach światów. Zadanie: <tu opisz, co ma zrobić>
```

Sam protokół:

```json
{"command": "describe"}
{"command": "open_world", "params": {"path": "C:/kopie/NEWWORLD.ZEN"}}
{"command": "find_objects", "params": {"name_contains": "BARREL", "limit": 5}}
{"command": "move_object", "params": {"id": "vob:12", "position": [0, 100, 0], "relative": true}}
{"command": "refresh_preview"}
{"command": "observe"}
{"command": "save_world", "params": {"name": "moja-zmiana"}}
{"command": "shutdown"}
```

Odpowiedź ma zawsze postać `{"ok": true, "result": {...}}` albo `{"ok": false, "error": {"code": "...", "message": "..."}}`.

**Przez HTTP:** `.\zenbridge.cmd serve` wypisuje w pierwszym wierszu `{"url": "...", "token": "..."}`; polecenia wysyła się jako `POST <url>api` z nagłówkiem `X-ZenBridge-Token`. Jeśli chcesz patrzeć w GUI na pracę agenta, uruchom `.\zenbridge.cmd` bez argumentów i podaj agentowi adres oraz token, które program wypisze.

ZenBridge nie ma trybu serwera MCP i nie trzeba go tak rejestrować.

## Wyniki testów

| Co sprawdzono | Jak | Wynik |
|---|---|---|
| Pełna regresja kandydata: 55 pozycji, m.in. kompilacja trzech oryginalnych światów, 100 podmian świata i awarie gry | Gothic II na kopii testowej, [raport RC](docs/RC_REPORT.md) | **55/55** |
| Niezależny audyt: 8 znalezisk | [odpowiedź na audyt](docs/AUDIT_RESPONSE_2026-12-25.md) | wszystkie zamknięte |
| Skutek każdego z 244 poleceń i odmowa złych danych | `scripts/app/command_coverage.py` | **244/244**, odmowy 238/238 |
| Podstawowy cykl pracy agenta: otwarcie, podgląd, edycja, WayNet, undo/redo, zapis, ponowne otwarcie, zabicie backendu i gry w trakcie sesji | Gothic II, kopia Khorinis, `scripts/app/scenario.py` | **54/54** |
| Percepcja, synchronizacja na żywo, zasłonięcia, automatyczne rozmieszczanie, symulacja | Gothic II, kopia Khorinis, `scripts/app/scenario_agent.py` | **68/68** |
| Zgodność piksel → punkt świata → piksel (1600×900, 4 kamery, 48 punktów) | tamże | mediana **0,00 px**, p95 0,01 px |
| Edycja → zapis → ponowne otwarcie w grze, pięć kolejnych cykli na trzech światach | `scripts/native/Invoke-EditCycle.ps1` | **19/19** w każdym cyklu |
| Testy automatyczne backendu i programu | CI: Linux GCC, Linux ASan/UBSan, Windows MSVC | [aktualny stan](https://github.com/Scammers7531/ZenGin-ZenBridge/actions) |

Scenariusze w grze wymagają Gothic II, więc uruchamia się je lokalnie, nie w CI.

## Wydajność

Khorinis (ponad 23 000 obiektów), jeden komputer deweloperski, pojedyncze przebiegi `scripts/app/benchmark.py`:

| Operacja | Czas |
|---|---|
| Odświeżenie podglądu po przesunięciu obiektu | **0,21 s** |
| Pełne wczytanie podglądu (zmiany, których nie da się nanieść na żywo) | 22,3 s |
| Pierwszy podgląd, z uruchomieniem gry | 42,2 s |
| Zapis świata z weryfikacją przez ponowny odczyt | 30,3 s |
| Pamięć backendu offline (praca / szczyt po zapisie) | 258 / 334 MB |

## Ograniczenia

- **Zapis światów jest eksperymentalny.** Każdy zapis powstaje jako nowy plik i jest weryfikowany, ale nie wszystkie klasy obiektów i nie wszystkie światy sprawdzono w grze. Trzymaj kopie zapasowe.
- **Próba RC1 na dużym modzie (GO3) wykryła blokadę zapisu.** RC2 ją usuwa ([raport](docs/RC1_GO3_REPORT.md)), ale na oryginalnym GO3 trzeba to jeszcze potwierdzić. Nie testowano na świeżym Windows 11.
- Kompilacja geometrii i światła wymaga podglądu 3D. Duży świat liczy się długo: NEWWORLD na słabym komputerze około godziny.
- Światło przeliczone tylko w regionie jest robocze i nie jest szybsze od pełnego. Przed końcowym zapisem program wymaga przeliczenia całego świata.
- Obiekty klas nieznanych ZenKit (np. z modów) są przenoszone bez zmian w domyślnym formacie zapisu. Gdy to niemożliwe, program odmawia zapisu, zamiast zgubić dane.
- Na żywo synchronizują się tylko proste zmiany; pozostałe wymagają pełnego wczytania podglądu (ok. 22 s na Khorinis).
- Około 0,3% obiektów Khorinis nie da się jednoznacznie powiązać z obiektem w silniku; `pick` nie zwraca dla nich identyfikatora.
- Jeden otwarty świat naraz. Historia `undo` przeżywa zapis.
- Podgląd 3D wymaga Windows, własnej gry i Union. Panel i komunikaty są po polsku.

Pełna lista: [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).

## Przed stabilnym 1.0

Został powtórny test na kopii moda (GO3), ewentualne poprawki po nim i decyzja o wydaniu. Kryteria: [GOAL.md](GOAL.md), porównanie ze Spacerem II: [macierz zgodności](docs/SPACER_PARITY_MATRIX.md).

## Jak to jest zbudowane

- `src/app/` — program ZenBridge: jednolite API, sesja, podgląd, percepcja (Python, tylko biblioteka standardowa);
- `src/offline/` — backend `zenbridge-offline`: odczyt, edycja i zapis plików ZEN (143 poleceń niskiego poziomu), C++20 i [ZenKit](https://github.com/GothicKit/ZenKit);
- `src/native/` — wtyczka do oryginalnego silnika (C++, Union API).

Agent rozmawia tylko z programem; pozostałych dwóch składników nie musi znać.

## Powiązany projekt

[ZenGin DevBridge](https://github.com/Scammers7531/ZenGin-DevBridge) steruje rozgrywką i automatyzuje testy modów w Gothic II. ZenBridge edytuje światy ZEN; DevBridge testuje rozgrywkę w osobno przygotowanej grze. Narzędzia są niezależne i nie wymagają siebie nawzajem. Razem mogą wspierać proces edycja → test → ocena przez agenta; nie jest to gotowy automatyczny system tworzenia całych modów.

## FAQ

**Czy AI może edytować świat Gothic II?** Tak: użyj jednolitego API JSON (`stdio` lub lokalne HTTP), zacznij od `describe` i otwórz kopię pliku ZEN.

**Czy ZenBridge zastępuje Spacera II?** W zakresie pracy agenta tak: wszystkie 25 obszarów ma dowód z gry, a różnice i świadome wyłączenia opisuje [macierz zgodności](docs/SPACER_PARITY_MATRIX.md). To nadal kandydat, nie stabilne wydanie.

**Czy potrzebuję Gothic II lub Union?** Nie do edycji offline; oba są potrzebne do podglądu 3D i kompilacji ([zgodność](docs/COMPATIBILITY.md)). Instalator jest w [paczce](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.3).

## Dokumentacja

- [Użycie przez AI](docs/AI_USAGE.md) · [zgodność](docs/COMPATIBILITY.md) · [współtworzenie](CONTRIBUTING.md) · [bezpieczeństwo](SECURITY.md)
- [Raport kandydata 1.0](docs/RC_REPORT.md) · [odpowiedź na audyt](docs/AUDIT_RESPONSE_2026-12-25.md)
- [Program ZenBridge i jego API](docs/APP.md)
- [Stan projektu](docs/PROJECT_STATUS.md) · [znane ograniczenia](docs/KNOWN_LIMITATIONS.md) · [historia zmian](CHANGELOG.md)
- [Macierz zgodności ze Spacerem II](docs/SPACER_PARITY_MATRIX.md)
- [Polecenia backendu offline](docs/COMMANDS_OFFLINE.md)
- [Zasady bezpieczeństwa](docs/SAFETY.md) · [współtworzenie](CONTRIBUTING.md) · [zależności](docs/DEPENDENCIES.md)

## Licencja

Kod projektu jest otwartym oprogramowaniem (open source) na liberalnej licencji [MIT](LICENSE).

Każdy może bezpłatnie korzystać z kodu, kopiować go, modyfikować, rozwijać, tworzyć forki, całkowicie zmieniać przeznaczenie projektu, łączyć go z innym oprogramowaniem oraz publikować, redystrybuować i sprzedawać własne wersje — także w zastosowaniach komercyjnych i zamkniętym oprogramowaniu. Nie trzeba uzyskiwać dodatkowej zgody autora ani publikować własnych zmian. Przy rozpowszechnianiu kodu lub jego istotnych fragmentów należy zachować notę o prawach autorskich i pełną treść licencji MIT.

Nie musisz trzymać się pierwotnej wizji projektu. Zachęcamy do eksperymentów i wykorzystywania tej technologii do własnych celów.

Licencja MIT nie obejmuje cudzych komponentów, znaków graficznych ani zasobów Gothic II; obowiązują ich własne warunki. Szczegóły: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Język

Polski jest podstawowym językiem projektu; wersje angielskie (`*.en.md`) są tłumaczeniami. W razie rozbieżności obowiązuje wersja polska.
