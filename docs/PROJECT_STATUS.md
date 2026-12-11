# Status projektu

**Etap: środowisko przygotowane (warunkowo gotowe); implementacja nie rozpoczęta.** Stan na 2026-12-11.

## Wykonano i zweryfikowano
- Zachowano lokalną i zdalną historię Git bez destrukcyjnego resetu ani force push.
- Przygotowano bajtowo zgodną lokalną kopię testową Gothic II 2.6 (435 plików, 3 993 244 597 B; SHA-256).
- Współdzielony toolchain systemowy przeszedł test `scripts/verify-toolchain.ps1`: VS Build Tools 17.14.46, MSVC 14.44.35207 (Hostx64/x86), Windows SDK 10.0.22621, CMake 3.31.9, Ninja 1.12.1; zbudowano i uruchomiono program C++20, PE x86 (0x14C). To test środowiska, nie funkcji ZenBridge.
- Lokalne kopie projektów referencyjnych są kompletne na przypiętych rewizjach i niezmienione; Gothic API i Union API (z podmodułami) pobrano do `reference/apis/` — zob. [projekty referencyjne](REFERENCE_PROJECTS.md) i [zależności](DEPENDENCIES.md).
- Pobrano instalatory G2MDK 2.6 i 2.6a (niepodpisane, niezainstalowane).
- Przygotowano dokumentację kierunkową i organizacyjną PL/EN (PROJECT, AGENTS, README, ROADMAP, CHANGELOG, środowisko, zależności, testy, bezpieczeństwo).
- Usunięto z projektu (przeniesiono do `ZenBridge - DO USUNIĘCIA` na pulpicie) zbędne lokalne kopie narzędzi i instalatorów: 1 681 146 442 B.

## Nie wykonano lub nie zweryfikowano
- Brak edytora, interfejsu poleceń, parsera i zapisu ZEN — implementacja nie rozpoczęta.
- Pełne światy ZEN nie są dostępne w zestawie testowym (zawarte w `Worlds.vdf`/`Worlds_Addon.vdf`, niewypakowane).
- G2MDK 2.6/2.6a nie zainstalowane (próba zakończona na UAC).
- Nie zbudowano ani nie uruchomiono istniejących narzędzi open source (ZenKit, phoenix-studio) na danych testowych.
- Union nie jest zainstalowany jako runtime.
- Gothica ani Spacera nie uruchamiano.
- Architektura, język, system budowania i licencja projektu pozostają nierozstrzygnięte.

## Ocena gotowości

**WARUNKOWO GOTOWE** do rozpoczęcia prac — etapu audytu i analizy bez zapisu. Warunki przed pracą nad zapisem: dostęp do pełnych światów testowych i decyzja architektoniczna właściciela. Szczegóły: [ROADMAP](ROADMAP.md).
