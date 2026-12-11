# Status projektu

**Etap: przygotowanie zakończone; gotowe do rozpoczęcia rozwoju (pierwszy etap: analiza tylko do odczytu).** Implementacja produktu nie rozpoczęta. Stan na 2026-12-11.

## Wykonano i zweryfikowano
- Przygotowano przekazanie do pracy w chmurze: [CLOUD_HANDOFF.md](CLOUD_HANDOFF.md) (stan, wyniki, referencje z rewizjami i licencjami w [REFERENCE_SOURCES.lock.json](REFERENCE_SOURCES.lock.json), zadania bez gry).
- Trzy próby testu natywnego w kopii gry: plugin się ładuje i instaluje hook, ale pętla gry nie jest obserwowana; OLDWORLD nie został wczytany. **Brak porównania natywnego z ZenKit** ([raport](research/2026-12-11-engine-test-attempt.md)).
- Historia Git zachowana; lokalny `main` zawiera prace przygotowawcze (fast-forward, bez push).
- Bajtowo zgodna kopia testowa Gothic II 2.6 (435 plików, 3 993 244 597 B; SHA-256).
- Współdzielony toolchain przeszedł `scripts/verify-toolchain.ps1` (VS Build Tools 17.14.46, MSVC 14.44.35207, SDK 10.0.22621, CMake 3.31.9, Ninja 1.12.1).
- **Światy testowe**: GothicVDFS 2.6 wypakował 10 plików ZEN (NK: NEWWORLD, OLDWORLD, ADDONWORLD; G2 klasyczny: NEWWORLD, OLDWORLD, DRAGONISLAND; 4 prefaby) do `sandbox/worlds/` z SHA-256 i pochodzeniem; `Worlds*.vdf` niezmienione.
- **Odczyt ZenKit 1.3.0** (MIT, x64) — 6/6 pełnych światów bez ostrzeżeń; liczby obiektów zgodne z niezależnym czytnikiem `bsdump`.
- **Zapis ZenKit** — sprawdzony round-trip: na Windows wymaga łatki (`strftime`), a po niej zmienia dane (klucze dźwięków/moverów, packed zCVob, `colorAniList`, wersje wizualizacji, indeksy wielokątów); uszkodzenia narastają z każdym zapisem. Szczegóły: [badanie](research/2026-12-11-zenkit-worlds.md).
- **Przyczyny różnic zapisu ZenKit** ustalone w kodzie (15 pozycji; rzeczywista utrata: indeksy wielokątów NK, bitpole zCVob, `colorAniList`, nieznane klasy, a dla silnika prawdopodobnie błędne klucze). Przeanalizowano natywny zapis i edycję w SpacerNET_Union oraz hybrydę ZenKit + ZenGin: [badanie](research/2026-12-11-native-save-spacernet.md).
- Rekomendacja architektury (hybryda, bez przesądzania o własnej warstwie zapisu): [ARCHITECTURE.md](ARCHITECTURE.md).
- Dokumentacja PL/EN, prototyp badawczy `research/zenkit-probe/`.

## Nie wykonano lub nie zweryfikowano
- Brak kodu produktu (CLI, parser, zapis ZEN).
- Wyniki zapisu nie były sprawdzane w Spacerze ani w grze (wymaga zgody; zakres w raporcie badania).
- Nie zbadano zapisu ZenKit w formacie ASCII/BINARY ani zachowania przy klasach spoza G2 (mody).
- Union runtime nie jest zainstalowany (wymagany dla natywnego backendu); brak wydania binarnego Spacer.NET.
- G2MDK nie jest zainstalowany (niepotrzebny do wypakowania światów).
- Architektura, język, system budowania i licencja czekają na decyzję właściciela.

## Ocena gotowości

Kierunek nadrzędny od 2026-12-11: [PROJECT_VISION.md](PROJECT_VISION.md) — edytor świata dla agentów AI z podglądem 3D przez ZenGin; sam odczyt i analiza ZEN nie realizują celu projektu. Badania renderowania i programowej kamery w ZenGin oraz sposobu uruchamiania środowiska natywnego są otwarte ([ROADMAP](ROADMAP.md), etap 1).

**GOTOWE** do rozpoczęcia prac nad backendem offline w zakresie tylko do odczytu (odczyt, zapytania, walidacja, diff) na ZenKit — jako element fundamentu, nie cel produktu. **WARUNKOWO GOTOWE** dla zapisu światów: wymaga decyzji o architekturze, poprawek zapisu ZenKit lub natywnego backendu ZenGin oraz testów w silniku. Szczegóły: [ROADMAP](ROADMAP.md).
