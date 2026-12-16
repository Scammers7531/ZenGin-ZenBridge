# ZenGin ZenBridge

[English version](README.en.md)

**Niezależny, publiczny edytor światów Gothica zaprojektowany przede wszystkim dla agentów AI (w przygotowaniu).**

ZenBridge ma być odpowiednikiem klasycznego Spacera, w którym operacje wykonuje się poleceniami programowymi zamiast myszą i klawiaturą. Ma graficzny podgląd świata 3D — preferencyjnie renderowany oryginalnym silnikiem ZenGin — ze sterowaną programowo kamerą, zrzutami ekranu i wizualizacją obiektów, a agentom zwraca także dane ustrukturyzowane. Integruje sprawdzone narzędzia modderskie (m.in. ZenKit, SpacerNET_Union, Union API) w jeden spójny program z jednolitym interfejsem. Pierwszym celem jest Gothic II: Noc Kruka.

ZenBridge nie jest wyłącznie parserem ZEN ani narzędziem konsolowym, nie jest wersją ZenKit, forkiem Spacer.NET ani rozszerzeniem DevBridge i nie zależy od konkretnego agenta AI. Wizja: [docs/PROJECT_VISION.md](docs/PROJECT_VISION.md).

## Stan projektu

**Działa backend offline (`zenbridge-offline`); wydanie 1.0 nie zostało ogłoszone.** Program edytuje pliki `.ZEN` Gothic II: Noc Kruka bez gry, przez interfejs JSON dla agentów AI (129 poleceń): zapytania, edycja z undo/redo i wsadami atomowymi, WayNet, nawigacja, rozmieszczanie proceduralne, zasoby VDF/MOD, skrypty Daedalus, prefaby, proste modele, zestawy zmian niezależne od zapisu ZEN, walidacja i naprawa. **Zapis światów jest eksperymentalny i domyślnie wyłączony** — nie potwierdzono go na prawdziwych światach (zob. [znane ograniczenia](docs/KNOWN_LIMITATIONS.md)). Podgląd 3D przez ZenGin (backend natywny) rozwija się na osobnych gałęziach agenta lokalnego i nie jest częścią tej gałęzi.

Wszystko oprócz odczytu i walidacji trzech światów Noc Kruka było testowane **wyłącznie na danych syntetycznych** (CI Linux/Windows, ASan). Szczegóły i rozróżnienie: [docs/HANDOVER_PL.md](docs/HANDOVER_PL.md).

- **Zacznij tutaj (przejęcie projektu):** [docs/HANDOVER_PL.md](docs/HANDOVER_PL.md) · integracja gałęzi: [docs/INTEGRACJA_GALEZI.md](docs/INTEGRACJA_GALEZI.md)
- Misja i kierunek: [PROJECT.md](PROJECT.md) · wizja: [docs/PROJECT_VISION.md](docs/PROJECT_VISION.md)
- Stan szczegółowy: [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md) · kolejka etapów: [docs/QUEUE_PL.md](docs/QUEUE_PL.md)
- Macierz zgodności ze Spacerem II: [docs/SPACER_PARITY_MATRIX.md](docs/SPACER_PARITY_MATRIX.md)
- Polecenia: [docs/COMMANDS_OFFLINE.md](docs/COMMANDS_OFFLINE.md) · dla agentów AI: [docs/AI_USAGE.md](docs/AI_USAGE.md)
- Znane ograniczenia: [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md)

## Szybki start (program ZenBridge)

Jeden program z GUI i jednym interfejsem dla agentów AI: edycja świata, WayNet, undo/redo, zapis z weryfikacją i podgląd 3D renderowany przez oryginalny silnik Gothic II. Sprawdzony w grze na kopii Khorinis. Wymagania i pełna instrukcja: [docs/APP.md](docs/APP.md).

```powershell
.\zenbridge.cmd
```

## Szybki start (backend offline)

```sh
scripts/fetch-zenkit.sh                       # ZenKit w pinowanej rewizji + łatki
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build --parallel
ctest --test-dir build --output-on-failure
build/src/offline/zenbridge-offline '{"command":"capabilities"}'
```
Gotowy pakiet Windows (program, dokumentacja, przykłady, źródła z zależnościami do kompilacji bez sieci, sumy kontrolne) buduje workflow `offline-portable-windows`. Instrukcja: [docs/INSTALLATION.md](docs/INSTALLATION.md).

## Możliwości docelowe (1.0)

Pełna równoważność funkcjonalna ze Spacerem II dla Gothic II NK, w pełni programowa: podgląd 3D z programową kamerą i zrzutami ekranu (ZenGin), kompilacja świata, edycja wszystkich klas, WayNet, zasoby i bezpieczny zapis z kopią zapasową. Część jest zrealizowana offline (syntetycznie), część wymaga backendu natywnego — zob. [macierz](docs/SPACER_PARITY_MATRIX.md) i [docs/FEATURES.md](docs/FEATURES.md).

## ZenBridge i DevBridge

[ZenGin DevBridge](https://github.com/Scammers7531/ZenGin-DevBridge) służy do diagnostyki i testowania działającej gry; ZenBridge — do tworzenia i edycji światów. ZenBridge może korzystać z doświadczeń DevBridge, ale nie jest jego rozszerzeniem; żaden z projektów nie wymaga drugiego.

## Wymagania

- **Użytkownik przyszłego wydania:** Gothic II: Noc Kruka 2.6, G2MDK 2.6 i aktualizacja 2.6a (założenie projektowe; brak wydania). Kompilator nie będzie potrzebny.
- **Deweloper backendu offline:** CMake ≥ 3.20, kompilator C++20 (GCC 13 lub MSVC 2022), Git, Python 3. Backend natywny (x86) dodatkowo: MSVC 32-bit, Union API, Gothic API ([docs/ENVIRONMENT.md](docs/ENVIRONMENT.md)).

## Struktura repozytorium

`src/offline/` backend offline · `tests/offline/` testy · `docs/` dokumentacja · `scripts/` budowanie, pakowanie, akceptacja · `patches/zenkit/` łatki ZenKit · `examples/agent/` przykłady dla agentów · `.github/workflows/` CI. `src/native/` (backend natywny) rozwija agent lokalny na osobnych gałęziach. Katalogi lokalne `game/`, `reference/`, `sandbox/`, `backups/`, `build/` i `logs/` są ignorowane przez Git i nigdy nie są publikowane.

## Pliki gry i przenośność

Korzystaj z własnej instalacji Gothica i nie modyfikuj oryginału — pracuj na kopiach. Ścieżki lokalne trzymaj w `config/local.*`. Repozytorium nie zawiera i nie może zawierać plików gry, światów ani modyfikacji.

## Współtworzenie

Przed pracą przeczytaj [AGENTS.md](AGENTS.md), [PROJECT.md](PROJECT.md), [CONTRIBUTING.md](CONTRIBUTING.md) i [zasady bezpieczeństwa](docs/SAFETY.md). Zależności i licencje: [docs/DEPENDENCIES.md](docs/DEPENDENCIES.md).

## Licencja

**Licencja projektu nie została wybrana.** Nie zakładaj prawa do używania, modyfikowania lub redystrybucji tego projektu ani materiałów referencyjnych.

## Język

Polski jest podstawowym językiem projektu; wersje angielskie (`*.en.md`) są tłumaczeniami. W razie rozbieżności obowiązuje wersja polska.
