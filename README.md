# ZenGin ZenBridge

[English version](README.en.md)

**Przyszłe narzędzie do analizy, edycji i weryfikacji światów ZenGin (Gothic II) przez agentów AI.**

ZenBridge to niezależny projekt, którego celem jest umożliwienie agentom AI i modderom analizowania, edytowania i sprawdzania światów Gothica — plików ZEN — przez przewidywalny, udokumentowany interfejs, podobnie jak robi to edytor Spacer, ale z myślą o automatyzacji. Pierwszym celem jest Gothic II: Noc Kruka. Projekt nie jest forkiem Spacer.NET ani innego edytora.

## Stan projektu

**Etap przygotowawczy. ZenBridge nie zawiera jeszcze żadnej działającej funkcji** — nie ma edytora, interfejsu poleceń, parsera ani zapisu ZEN. Przygotowano środowisko programistyczne, dokumentację i materiały badawcze. Architektura, język implementacji i licencja nie zostały wybrane.

- Misja i kierunek: [PROJECT.md](PROJECT.md)
- Stan szczegółowy: [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md)
- Backlog: [docs/ROADMAP.md](docs/ROADMAP.md)
- Znane ograniczenia: [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md)

## Planowane możliwości

Docelowo: inspekcja struktury świata i VObów, wyszukiwanie, walidacja, edycja VObów i WayNet, porównywanie światów oraz bezpieczny zapis z kopią zapasową i możliwością wycofania zmian. **To plany, nie dostępne funkcje.** Zob. [docs/FEATURES.md](docs/FEATURES.md) i [zasady bezpieczeństwa](docs/SAFETY.md).

## ZenBridge i DevBridge

[ZenGin DevBridge](https://github.com/Scammers7531/ZenGin-DevBridge) służy do diagnostyki i testowania działającej gry; ZenBridge — do analizy i edycji światów. Projekty mogą się uzupełniać, ale żaden nie wymaga drugiego.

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
