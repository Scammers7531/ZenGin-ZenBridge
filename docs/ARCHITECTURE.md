# Architektura — rekomendacja i kryteria

**Status: rekomendacja do decyzji właściciela (2026-12-11). Architektura nie jest jeszcze zatwierdzona.** Dowody: [badanie ZenKit i światów](research/2026-12-11-zenkit-worlds.md).

## Preferencja właściciela

Preferowany kierunek: samodzielny program działający niezależnie od uruchomionego Gothica, obsługiwany przez agentów AI. ZenBridge nie musi być aplikacją x86 tylko dlatego, że DevBridge nią jest.

## Rekomendacja

1. **Rdzeń offline** — samodzielny program (x64 lub dowolna architektura) z interfejsem dla agentów (CLI z wyjściem JSON; schemat opisu operacji).
2. **Odczyt przez ZenKit** (MIT) — potwierdzony na 6 pełnych światach G2/NK bez ostrzeżeń; obejmuje geometrię, BSP, VOby, WayNet.
3. **Własny bezstratny zapis na poziomie archiwum** — `World::save()` ZenKit 1.3.0 zmienia dane (błędne klucze, przekodowane packed zCVob, uszkodzone `colorAniList`, dryf indeksów wielokątów). Zapis ZenBridge ma kopiować niezmienione fragmenty bajt w bajt i serializować tylko zmienione obiekty z oryginalnymi kluczami i wersjami; weryfikacja niezależnym czytnikiem i diffem.
4. **Opcjonalny backend silnikowy** (Union API, x86, w procesie Spacer2/Gothic2) — tylko dla kompilacji świata i światła, edycji geometrii oraz jako złoty wzorzec weryfikacji. Nie jest zależnością rdzenia.
5. **Poprawki upstream** do ZenKit — pożądane, ale ZenBridge nie zależy od ich przyjęcia.

## Odrzucone jako podstawa rdzenia

- **Sam `World::save()` ZenKit** — wykazana utrata i narastające uszkodzenie danych.
- **Plugin Union jako rdzeń** — wymaga uruchomionego silnika i procesu x86, utrudnia automatyzację i testy.
- **Spacer.NET** — edytor GUI w procesie Spacera, wymaga plików dostępnych tylko w wydaniu binarnym; użyteczny jako źródło wiedzy, nie jako baza.

## Kryteria oceny (bez zmian)

Poprawność dla wariantów ZEN Nocy Kruka; bezpieczny zapis, walidacja, kopia, wycofanie; prawa do ponownego użycia; przenośność; testowalność; niezależność od DevBridge i dostawców AI.

## Otwarte decyzje właściciela

Zatwierdzenie architektury, język (C++20 jest naturalny przy ZenKit, ale niewybrany), system budowania (CMake jest naturalny), licencja projektu.
