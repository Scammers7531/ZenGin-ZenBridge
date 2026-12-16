# Przekazanie projektu do pracy w chmurze

> **Dokument historyczny.** Opisuje wcześniejszy etap projektu i nie jest aktualną instrukcją. Aktualny stan: [README](../README.md), [PROJECT_STATUS.md](PROJECT_STATUS.md), [APP.md](APP.md).

[English version](CLOUD_HANDOFF.en.md)

> **Dokument historyczny (2026-12-11), poprzedza implementację backendu offline.** Aktualne przekazanie: [HANDOVER_PL.md](HANDOVER_PL.md).

Stan na 2026-12-11. Dokument ma pozwolić agentowi, który zna tylko to repozytorium GitHub, kontynuować ZenBridge bez dostępu do lokalnego komputera i bez powtarzania badań. Najpierw przeczytaj [AGENTS.md](../AGENTS.md), [PROJECT.md](../PROJECT.md) i [PROJECT_VISION.md](PROJECT_VISION.md).

## 1. Cel i obowiązująca wizja

ZenBridge to **niezależny, publiczny edytor światów Gothica zaprojektowany przede wszystkim dla agentów AI**: programowy odpowiednik Spacera. Nie jest tylko parserem ZEN, narzędziem konsolowym, wersją ZenKit, forkiem Spacer.NET ani rozszerzeniem DevBridge.

Wymagania fundamentalne, które muszą być zachowane:
- **Podgląd 3D** renderowany preferencyjnie przez ZenGin; kamera, zaznaczanie i zrzuty ekranu dostępne programowo.
- Każda istotna funkcja dostępna programowo; podstawowe operacje działają także bez analizy obrazu.
- Jeden interfejs dla agenta; backendy (offline, natywny) są wewnętrznym szczegółem.
- Integracja istniejących, sprawdzonych i licencyjnie zgodnych rozwiązań zamiast implementacji od podstaw.

Pełny opis: [PROJECT_VISION.md](PROJECT_VISION.md). Architektura hybrydowa jest preferowana, ale **nie została przesądzona** ([ARCHITECTURE.md](ARCHITECTURE.md), [DECISIONS.md](DECISIONS.md)).

**Nie rozpoczynać nowej implementacji** bez zgody właściciela. Obecny etap to przygotowanie i badania.

## 2. Stan repozytorium

- Repozytorium: `https://github.com/Scammers7531/ZenGin-ZenBridge`
- Gałąź do pracy agenta: `claude/project-thread-05y4en` (wymagana przez zasady pracy w tym projekcie).
- `origin/main` do tej pory zawierał rewizję `2ab2604`. Prace przygotowawcze są na gałęzi wskazanej w historii commitów od `cd98f54`. Identyfikator ostatniego commita znajdziesz przez `git log` na gałęzi.
- Pliki gry, światy, kopie zapasowe, logi i wyniki ze `sandbox/` są w `.gitignore` i **nie są w repozytorium**. Nie wolno ich dodawać.

Ważne commity (od najstarszego):

| Commit | Zawartość |
|---|---|
| `cd98f54` | Środowisko przygotowawcze i porządki |
| `d01f5c8` | Światy testowe (opis pochodzenia, bez plików) i badanie odczytu ZenKit |
| `ffc95f4` | Analiza przyczyn zapisu ZenKit i natywnego zapisu w SpacerNET_Union |
| `4f5bc9a` | Poprawki zapisu ZenKit jako patch, eksporty SpacerNET, macierz funkcji |
| `b7e27b0` | Dokumentacja wizji (PL/EN) |
| `365d16b`, `c605278`, `8c92209`, `7dd7410` | Trzy próby testu w silniku (wynik negatywny) |

## 3. Wyniki badań (potwierdzone i testy statyczne)

Każde twierdzenie jest oznaczone jako **potwierdzone** (wynik na rzeczywistych danych), **test statyczny** (analiza kodu, dokumentacji, build) lub **hipoteza** (bez testu).

### 3.1 Odczyt ZenKit
- **Potwierdzone:** ZenKit 1.3.0 (MIT) odczytuje 6 pełnych światów Gothic II (NK: NEWWORLD, OLDWORLD, ADDONWORLD; G2: NEWWORLD, OLDWORLD, DRAGONISLAND) bez ostrzeżeń. Liczby obiektów zgodne z niezależnym czytnikiem `bsdump` (`research/zenkit-probe/bsdump.cc`).
- Szczegóły: [docs/research/2026-12-11-zenkit-worlds.md](research/2026-12-11-zenkit-worlds.md).

### 3.2 Zapis ZenKit i poprawki
- **Potwierdzone:** zapis `World::save()` bez poprawek zmienia dane. Na Windows wymagana łatka `strftime` (MSVC).
- Siedem błędów zapisu naprawiono w kopii badawczej. Łatki do nałożenia (`git am`, format `git format-patch`, dwie części: MSVC strftime i siedem poprawek zapisu): [patches/zenkit/](../patches/zenkit/), z licencją MIT ZenKit i opisem w [README](../patches/zenkit/README.md). Starsze łatki `research/zenkit-probe/*.patch` (`diff -ruN`) zostają dla historii i nie nakładają się przez `git apply`.
- **Potwierdzone:** po poprawkach liczba różniących się linii zrzutu spadła z 15 158 do 63 (NK OLDWORLD), z 20 249 do 73 (NK ADDONWORLD), z 43 148 do 235 (NK NEWWORLD). Dla G2: OLDWORLD 63, NEWWORLD 219, DRAGONISLAND 110.
- **Otwarte:** rekordy `dataRaw` (14–49 rekordów), `originalPose` i wersja nagłówka `zCCamTrj_KeyFrame`, chunk `B020` (ostrzeżenie o 1 bajcie i długość nagłówka), `C000` (hash BSP), reprezentacja bool (`0xFFFFFFFF` → `1`), różnica między przebiegami 1 i 2. Szczegóły: [docs/research/2026-12-11-zenkit-fixes-and-matrix.md](research/2026-12-11-zenkit-fixes-and-matrix.md), sekcja 3.
- **Test statyczny:** patch przechodzi `patch -p1 --dry-run` na czystej kopii `reference/ZenKit` (pełne drzewo `src/` i `include/`).

### 3.3 SpacerNET_Union i natywny zapis
- **Test statyczny:** 180 eksportów `Extern_*` i 104 wywołania zwrotne UI (`GetProcAddress`) zgrupowano według funkcji. Mechanizm `ASCII_PROPS` opisano jako uniwersalny interfejs edycji właściwości.
- Analiza natywnego zapisu i adaptacji bez forka: [docs/research/2026-12-11-native-save-spacernet.md](research/2026-12-11-native-save-spacernet.md).
- SpacerNET_Union wymaga `v140_xp` (brak w systemie) i plików z wydania binarnego (`zwe_controller.dll`, `SpacerNET.patch`), których nie ma w repozytorium. Nie instalować starych zestawów kompilatora tylko po to, by zbudować cały Spacer.NET.

### 3.4 Próba natywna w silniku (negatywna)
- **Potwierdzone:** Union API zbudowano out-of-tree (x86, MSVC 14.44, CMake 3.31.9, Ninja 1.12.1; 65 kroków bez błędów). Nic nie zapisano w `reference/`.
- **Potwierdzone:** w kopii testowej gry plugin testowy załadował się i zainstalował hook (Detours), ale **ani razu nie zaobserwowano pętli gry** w trzech próbach (w tym z wyłączonymi filmami intro). Nie wczytano OLDWORLD i nie wykonano zapisu natywnego, więc **nie ma porównania z ZenKit**.
- Przyczyna nieznana (hipotezy: blokada przed pętlą gry, zła funkcja hooka). Szczegóły i kroki: [docs/research/2026-12-11-engine-test-attempt.md](research/2026-12-11-engine-test-attempt.md).

### 3.5 Macierz funkcji i podział operacji
- Macierz istniejących projektów, podział operacji (offline, natywne, oba) i plan wersji v1 (M0–M6): [docs/research/2026-12-11-zenkit-fixes-and-matrix.md](research/2026-12-11-zenkit-fixes-and-matrix.md), sekcje 8–10.

## 4. Projekty referencyjne i zależności

Pełna lista z rewizjami i licencjami: [docs/REFERENCE_SOURCES.lock.json](REFERENCE_SOURCES.lock.json). Opis: [docs/REFERENCE_PROJECTS.md](REFERENCE_PROJECTS.md).

| Projekt | Repozytorium | Commit | Licencja (obserwowana) | Uwagi |
|---|---|---|---|---|
| ZenKit | https://github.com/GothicKit/ZenKit | `b2fb9e190ba81fa7bc8a2ac6cefe8083623d8d89` | MIT | Brakuje zadeklarowanego `vendor/mio` w kopii referencyjnej |
| SpacerNET_Union | https://github.com/postm1/SpacerNET_Union | `5b83682d65c322ad6478383aed7670026f9ba881` | MIT | Wymaga `v140_xp` i plików binarnych z wydania |
| SpacerNET_Interface | https://github.com/postm1/SpacerNET_Interface | `d5dac5bbf858b69cb69c82be35c41a27e4d5f08e` | MIT | Frontend C# |
| phoenix-studio | https://github.com/GothicKit/phoenix-studio | `016bef00bcb1717eee8882b5990efce9129cd186` | MIT | Narzędzia CLI na ZenKit; podmoduły CLI11, fmt, json, phoenix, stb |
| gothic-api | https://gitlab.com/union-framework/gothic-api.git | `6e554b0acb199c9544037fb7136e07fad44a2fc4` | BSD-3-Clause | Adresy i nagłówki Gothic II NotR; nie kopiować do `src/` bez audytu |
| union-api | https://gitlab.com/union-framework/union-api.git | `167c5573653a8d89c1fee01865b1ac4502935e3f` | BSD-3-Clause | Źródło do zbudowania; w repozytorium brak DLL i loadera |
| Detours | https://github.com/microsoft/Detours.git | `e4bfd6b03e50de46b47abfbd1e46b384f0c5f833` | MIT | Podmoduł union-api |
| zlib | https://github.com/madler/zlib.git | `51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf` | zlib | Podmoduł union-api |
| ogg | https://github.com/xiph/ogg.git | `e1774cd77f471443541596e09078e78fdc342e4f` | BSD-3-Clause (Xiph.org) | Podmoduł union-api |
| vorbis | https://github.com/xiph/vorbis.git | `bb4047de4c05712bf1fd49b9584c360b8e4e0adf` | BSD-3-Clause (Xiph.org) | Podmoduł union-api |
| AST-World-Editor | https://github.com/Siemekk/AST-World-Editor | `dfb5e3aeeb841cc2cf0245fa0dfd3f4aa974ca05` | **brak licencji** | Nie reużywać ani nie redystrybuować bez zgody |
| UnionProject | https://github.com/Gratt-5r2/UnionProject | `4ae1fc51bd962e72ed2a0b1d3da92084517db996` | **brak licencji** | Szablon, nie oficjalny SDK; nie reużywać |

Narzędzia lokalne (do odtworzenia, nie do zapisu w repozytorium): Visual Studio Build Tools 2022 (MSVC 14.44.35207, SDK 10.0.22621), CMake 3.31.9, Ninja 1.12.1. Wersje opisuje [docs/ENVIRONMENT.md](ENVIRONMENT.md).

Pliki w `reference/` są ignorowane przez Git. Kopie pobierz z podanych adresów na podanych rewizjach.

## 5. Czego nie wolno publikować

- Plików gry (`game/`, `Worlds*.vdf`, pliki `.ZEN` wypakowane z gry), kopii zapasowych, logów z danymi gry, zrzutów ekranu z gry.
- **G2MDK** i instalatorów Gothic II (`reference/installers/`).
- Prywatnych ścieżek, nazwisk, adresów e-mail i danych logowania.
- Kodu referencyjnego do `src/` bez audytu licencji.
- Materiałów bez licencji (AST-World-Editor, UnionProject).

Przed każdym push: sprawdź `git diff --stat` i przeszukaj zmiany pod kątem ścieżek `C:\`, `game/`, `sandbox/`, `*.vdf`, `*.ZEN`, `*.exe`, `*.dll`.

## 6. Zadania możliwe bez lokalnej instalacji Gothica

Poniższe zadania nie wymagają `game/` ani uruchamiania gry. **Żadne z nich nie zostało jeszcze rozpoczęte.** Wymagają zatwierdzenia właściciela przed implementacją.

1. **Schemat danych świata w JSON** (projekt, bez kodu): opis VObów, WayNet i materiałów na podstawie klas z `gothic-api` i dokumentacji ZenKit.
2. **Zbudowanie ZenKit z patchem** w chmurze (x64): sklonować ZenKit w rewizji `b2fb9e19`, nałożyć `patches/zenkit/*.patch` (`git am`), uruchomić testy ZenKit. To tylko weryfikacja budowy, bez danych gry.
3. **Generator syntetycznych światów testowych** (ZEN tworzony od zera) do testów regresji zapisu, bez użycia plików gry.
4. **Przegląd licencji** zależności i aktualizacja `THIRD_PARTY_NOTICES.md` na podstawie `REFERENCE_SOURCES.lock.json`.
5. **Szkielet dokumentacji API dla agentów** (opisy poleceń, nie implementacja) zgodnie z [AI_USAGE.md](AI_USAGE.md).
6. **Przegląd i uzupełnienie macierzy funkcji** (sekcja 10 raportu) o zakresy, których nie zbadano.

Zadania wymagające gry (potwierdzenie zapisu w silniku, test podglądu 3D, round-trip na prawdziwych światach) wymagają lokalnego komputera właściciela i zgody. Nie wykonywać ich w chmurze.

## 7. Otwarte decyzje właściciela

- Zgoda na kolejną próbę testu w silniku (z ustaloną przyczyną blokady) albo zakończenie tego toru.
- Zgłoszenie poprawek ZenKit upstream (PR w cudzym repozytorium).
- Architektura, język, system budowania i licencja ZenBridge (M0 w raporcie).
- Źródło i prawa do Union SDK (nie ustalono).

## 8. Jak zacząć w chmurze

1. `git fetch origin && git checkout claude/project-thread-05y4en`.
2. Przeczytaj [AGENTS.md](../AGENTS.md), [PROJECT_STATUS.md](PROJECT_STATUS.md), [CHANGELOG.md](../CHANGELOG.md) i ten dokument.
3. Sprawdź, czy zadanie mieści się w bieżącym etapie. Jeśli nie, zapytaj właściciela.
4. Pracuj tylko na gałęzi `claude/project-thread-05y4en`. Nie pushuj do `main` bez zgody.
5. Oznaczaj twierdzenia jako hipoteza, test statyczny lub potwierdzone. Sam build nie potwierdza działania funkcji.
