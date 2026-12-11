# ZenGin ZenBridge

[English version](README.en.md)

**Niezależny, publiczny edytor światów Gothica zaprojektowany przede wszystkim dla agentów AI (w przygotowaniu).**

ZenBridge ma być odpowiednikiem klasycznego Spacera, w którym operacje wykonuje się poleceniami programowymi zamiast myszą i klawiaturą. Ma graficzny podgląd świata 3D — preferencyjnie renderowany oryginalnym silnikiem ZenGin — ze sterowaną programowo kamerą, zrzutami ekranu i wizualizacją obiektów, a agentom zwraca także dane ustrukturyzowane. Integruje sprawdzone narzędzia modderskie (m.in. ZenKit, SpacerNET_Union, Union API) w jeden spójny program z jednolitym interfejsem. Pierwszym celem jest Gothic II: Noc Kruka.

ZenBridge nie jest wyłącznie parserem ZEN ani narzędziem konsolowym, nie jest wersją ZenKit, forkiem Spacer.NET ani rozszerzeniem DevBridge i nie zależy od konkretnego agenta AI. Wizja: [docs/PROJECT_VISION.md](docs/PROJECT_VISION.md).

## Stan projektu

**Etap przygotowawczy. ZenBridge nie zawiera jeszcze żadnej działającej funkcji** — nie ma edytora, interfejsu poleceń, parsera ani zapisu ZEN. Przygotowano środowisko programistyczne, dokumentację i materiały badawcze. Preferowany jest kierunek hybrydowy (decyzja właściciela z 2026-12-11); szczegóły architektury, język implementacji i licencja nie zostały wybrane.

- Misja i kierunek: [PROJECT.md](PROJECT.md)
- Stan szczegółowy: [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md)
- Backlog: [docs/ROADMAP.md](docs/ROADMAP.md)
- Znane ograniczenia: [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md)

## Planowane możliwości

Docelowo: podgląd 3D świata z programową kamerą, zrzutami ekranu, podświetlaniem obiektów i wizualizacją WayNetu; inspekcja struktury świata i VObów, wyszukiwanie, walidacja, edycja VObów, WayNet i klas specjalnych, dopasowanie do powierzchni i kolizje, kompilacja świata, porównywanie światów oraz bezpieczny zapis z kopią zapasową i możliwością wycofania zmian — wszystko dostępne programowo dla agentów AI. **To plany, nie dostępne funkcje.** Zob. [docs/FEATURES.md](docs/FEATURES.md), [docs/AI_USAGE.md](docs/AI_USAGE.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) i [zasady bezpieczeństwa](docs/SAFETY.md).

## ZenBridge i DevBridge

[ZenGin DevBridge](https://github.com/Scammers7531/ZenGin-DevBridge) służy do diagnostyki i testowania działającej gry; ZenBridge — do tworzenia i edycji światów. ZenBridge może korzystać z doświadczeń DevBridge, ale nie jest jego rozszerzeniem; żaden z projektów nie wymaga drugiego.

## Wymagania

- **Użytkownik przyszłego wydania:** Gothic II: Noc Kruka 2.6, G2MDK 2.6 i aktualizacja 2.6a (założenie projektowe; brak wydania). Kompilator nie będzie potrzebny.
- **Deweloper:** Windows, Visual Studio Build Tools 2022 (MSVC x86/x64, Windows SDK), CMake ≥ 3.24, Ninja, Git, PowerShell 7. Konfiguracja i test toolchainu: [docs/ENVIRONMENT.md](docs/ENVIRONMENT.md).

## Struktura repozytorium

`docs/` dokumentacja · `scripts/` skrypty środowiska · `src/`, `tests/`, `tools/`, `examples/`, `third_party/` — przygotowane, puste do czasu decyzji architektonicznej. Katalogi lokalne `game/`, `reference/`, `sandbox/`, `backups/`, `build/` i `logs/` są ignorowane przez Git i nigdy nie są publikowane.

## Pliki gry i przenośność

Korzystaj z własnej instalacji Gothica i nie modyfikuj oryginału — pracuj na kopiach. Ścieżki lokalne trzymaj w `config/local.*`. Repozytorium nie zawiera i nie może zawierać plików gry, światów ani modyfikacji.

## Współtworzenie

Przed pracą przeczytaj [AGENTS.md](AGENTS.md), [PROJECT.md](PROJECT.md), [CONTRIBUTING.md](CONTRIBUTING.md) i [zasady bezpieczeństwa](docs/SAFETY.md). Zależności i licencje: [docs/DEPENDENCIES.md](docs/DEPENDENCIES.md).

## Licencja

**Licencja projektu nie została wybrana.** Nie zakładaj prawa do używania, modyfikowania lub redystrybucji tego projektu ani materiałów referencyjnych.

## Język

Polski jest podstawowym językiem projektu; wersje angielskie (`*.en.md`) są tłumaczeniami. W razie rozbieżności obowiązuje wersja polska.
