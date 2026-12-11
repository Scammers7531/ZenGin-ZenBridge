# Status projektu

**Etap: przygotowanie środowiska; implementacja nie rozpoczęta.**

## Wykonano i zweryfikowano
- Zachowano lokalną i zdalną historię Git bez destrukcyjnego resetu ani force push.
- Przygotowano bajtowo zgodną lokalną kopię testową Gothica.
- Rozpoznano wymagania konfiguracji DevBridge: C++20, MSVC x86, CMake, Ninja i Windows SDK.
- Zainstalowano lokalnie CMake 4.5.1 i Ninja 1.13.2; sumy SHA-256 porównano z metadanymi oficjalnych wydań, a test konfiguracji CMake/Ninja zakończył się powodzeniem.
- Pobrano lokalnie instalatory G2MDK 2.6 i 2.6a; są niepodpisane, a G2MDK nie został zainstalowany.
- Istnieje sześć lokalnych projektów referencyjnych wymienionych w [wykazie](REFERENCE_PROJECTS.md); nie są zależnościami ZenBridge.

## Nie wykonano lub nie zweryfikowano
- Brak edytora, interfejsu poleceń, parsera i zapisu ZEN.
- Nie zainstalowano G2MDK ani 2.6a; nie wypakowano pełnych światów.
- Nie zainstalowano Union, SDK/API Union, CMake, Ninja, MSVC, MSBuild ani Windows SDK.
- Nie skompilowano testowego programu C++ x86 (brak MSVC i Windows SDK) ani nie otwierano świata w Spacerze.
- Architektura, język, system budowania i licencja projektu pozostają nierozstrzygnięte.
- Nie przetestowano zgodności ZenBridge z grą.
