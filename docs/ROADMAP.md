# Backlog techniczny (ROADMAP)

> Stan 2026-12-12: etapy backendu offline 4–11 zrealizowane w chmurze (zob. [QUEUE_PL.md](QUEUE_PL.md)); aktualna lista priorytetów do 1.0: [HANDOVER_PL.md](HANDOVER_PL.md) §11. Poniższy plan jest historyczny.

[English version](ROADMAP.en.md)

**Plan kierunkowy, nie harmonogram.** Kolejność i zakres wymagają zatwierdzenia przez właściciela i mogą się zmienić po badaniach. Kierunek nadrzędny: [PROJECT_VISION.md](PROJECT_VISION.md) (wizja z 2026-12-11) i [PROJECT.md](../PROJECT.md). Aktualny stan: [PROJECT_STATUS.md](PROJECT_STATUS.md).

**Cel pierwszej głównej wersji (1.0):** pełnoprawny edytor świata dla agentów AI z graficznym podglądem 3D (ZenGin), jednolitym interfejsem poleceń i integracją możliwie szerokiej funkcjonalności istniejących narzędzi. Etapy poniżej prowadzą do tego celu; **wcześniejsze wersje rozwojowe nie są zakresem 1.0**, a sam odczyt i analiza ZEN nie realizują celu projektu.

## Etap 0 — przygotowanie środowiska (zakończony)

- [x] Struktura projektu, repozytorium, polityka językowa PL/EN.
- [x] Bajtowo zgodna kopia testowa Gothic II 2.6.
- [x] Lokalne kopie projektów referencyjnych i Gothic/Union API.
- [x] Współdzielony toolchain x86/x64 zweryfikowany (`scripts/verify-toolchain.ps1`).
- [x] Dokumentacja kierunkowa, zasady dla agentów, bezpieczeństwo, zależności, przenośność.
- [x] Pełne światy ZEN w `sandbox/worlds/` (GothicVDFS 2.6; SHA-256 i pochodzenie).
- [ ] ~~G2MDK w kopii testowej~~ — niepotrzebny do wypakowania światów; wróci przy testach w Spacerze.

## Etap 1 — badania techniczne (w toku)

Zrealizowane:

- [x] Spis wariantów ZEN: pełne światy BIN_SAFE, prefaby ASCII.
- [x] ZenKit: odczyt potwierdzony na 6 światach; zapis stratny (zob. [badanie](research/2026-12-11-zenkit-worlds.md)).
- [x] Niezależny czytnik BIN_SAFE (`research/zenkit-probe/bsdump`) i porównanie z ZenKit.
- [x] Porównanie ZenKit / Union API / Spacer.NET i rekomendacja ([ARCHITECTURE.md](ARCHITECTURE.md)).
- [x] Przyczyny różnic zapisu ZenKit, analiza natywnego zapisu w SpacerNET_Union, wariant hybrydowy ([badanie](research/2026-12-11-native-save-spacernet.md)).
- [x] Poprawki ZenKit w kopii badawczej i ponowny round-trip; macierz eksportów SpacerNET_Union ([badanie](research/2026-12-11-zenkit-fixes-and-matrix.md)).

Do wykonania (zgodnie z wizją z 2026-12-11):

- [ ] Otwarte różnice zapisu ZenKit: `dataRaw`, `originalPose`, chunki B020/C000.
- [ ] Weryfikacja wyników round-trip w Spacerze i grze na osobnej kopii (wymaga zgody).
- [ ] **Renderowanie i podgląd 3D przez ZenGin:** sposób uruchomienia natywnego środowiska (Spacer2.exe / Gothic2.exe + Union), programowa kamera, zrzuty ekranu, podświetlanie, granice obiektów, wizualizacja WayNetu i freepointów.
- [ ] Komunikacja programu głównego z procesem natywnym; doświadczenia DevBridge.
- [ ] Audyt SpacerNET_Interface, Phoenix Studio i Gothic API pod kątem integracji (zakres, licencja).
- [ ] Dane ustrukturyzowane dla agentów: kolizje, powierzchnia pod obiektem, odległości — źródło (ZenKit vs. silnik).
- [ ] Instalacja Union runtime w kopii testowej gry (wymaga zgody).
- [ ] Zapis ZenKit w ASCII/BINARY i światy z modów (opcjonalnie).

## Etap 2 — decyzja właściciela

- [ ] Podział odpowiedzialności komponentów, sposób uruchamiania środowiska natywnego, język, system budowania i licencja — zapis w [DECISIONS.md](DECISIONS.md).
- [ ] Zatwierdzenie zależności i wpis do `THIRD_PARTY_NOTICES.md`.

## Etap 3 — fundament programu i interfejsu (wewnętrzne wersje rozwojowe)

- [ ] Szkielet głównego programu ZenBridge i jednolitego interfejsu poleceń (schemat, wyjście ustrukturyzowane).
- [ ] Backend offline (ZenKit przypięty do rewizji): odczyt, zapytania, statystyki, walidacja, diff.
- [ ] Backend natywny: uruchomienie silnika z pluginem, wczytanie świata, podstawowy podgląd 3D, kamera i zrzut ekranu.
- [ ] Testy automatyczne na kopiach rzeczywistych światów.

## Etap 4 — edycja i bezpieczny zapis

- [ ] Wymagania z [SAFETY.md](SAFETY.md): kopia, zapis do osobnego pliku, raport, weryfikacja, wycofanie.
- [ ] Operacje na VObach, dopasowanie do powierzchni, kolizje; podgląd zmian w 3D.
- [ ] Zapis przez poprawiony ZenKit i/lub natywnie; własna bezstratna warstwa zapisu tylko, jeśli oba okażą się niewystarczające.
- [ ] Sprawdzenie wyniku w Spacerze i w grze na kopii testowej (za zgodą).

## Etap 5 — pełny zakres 1.0

- [ ] WayNet i freepointy, klasy specjalne, kompilacja świata i światła, operacje masowe, import/eksport fragmentów.
- [ ] Pełny zestaw wizualizacji (podświetlenia, granice, WayNet, podgląd modeli), historia operacji, stan edytora.
- [ ] Scenariusz referencyjny z [AI_USAGE.md](AI_USAGE.md) wykonany end-to-end bez ręcznej obsługi.
- [ ] Dystrybucja bez kompilatora, dokumentacja użytkownika, testy zgodności, własne wersjonowanie.

## Po wersji 1.0

- Autorskie możliwości ZenBridge.
- Opcjonalna współpraca z DevBridge.
