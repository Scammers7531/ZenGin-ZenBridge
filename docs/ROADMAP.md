# Backlog techniczny (ROADMAP)

[English version](ROADMAP.en.md)

**Plan kierunkowy, nie harmonogram.** Kolejność i zakres wymagają zatwierdzenia przez właściciela i mogą się zmienić po audycie. Kierunek ogólny opisuje [PROJECT.md](../PROJECT.md). Aktualny stan: [PROJECT_STATUS.md](PROJECT_STATUS.md).

## Etap 0 — przygotowanie środowiska (zakończony)

- [x] Struktura projektu, repozytorium, polityka językowa PL/EN.
- [x] Bajtowo zgodna kopia testowa Gothic II 2.6.
- [x] Lokalne kopie projektów referencyjnych i Gothic/Union API.
- [x] Współdzielony toolchain x86/x64 zweryfikowany (`scripts/verify-toolchain.ps1`).
- [x] Dokumentacja kierunkowa, zasady dla agentów, bezpieczeństwo, zależności, przenośność.
- [x] Pełne światy ZEN w `sandbox/worlds/` (GothicVDFS 2.6; SHA-256 i pochodzenie).
- [ ] ~~G2MDK w kopii testowej~~ — niepotrzebny do wypakowania światów; wróci przy testach w Spacerze.

## Etap 1 — audyt (w większości wykonany 2026-12-11)

- [x] Spis wariantów ZEN: pełne światy BIN_SAFE, prefaby ASCII.
- [x] ZenKit: odczyt potwierdzony na 6 światach; zapis stratny (zob. [badanie](research/2026-12-11-zenkit-worlds.md)).
- [x] Niezależny czytnik BIN_SAFE (`research/zenkit-probe/bsdump`) i porównanie z ZenKit.
- [x] Porównanie ZenKit / Union API / Spacer.NET i rekomendacja ([ARCHITECTURE.md](ARCHITECTURE.md)).
- [x] Przyczyny różnic zapisu ZenKit, analiza natywnego zapisu w SpacerNET_Union, wariant hybrydowy ([badanie](research/2026-12-11-native-save-spacernet.md)).
- [ ] Poprawki ZenKit w kopii badawczej i ponowny round-trip.
- [ ] Weryfikacja wyników round-trip w Spacerze i grze na osobnej kopii (wymaga zgody).
- [ ] Zapis ZenKit w ASCII/BINARY i światy z modów (opcjonalnie).

## Etap 2 — decyzja właściciela

- [ ] Wybór architektury, języka, systemu budowania i licencji, zapis w [DECISIONS.md](DECISIONS.md).
- [ ] Zatwierdzenie zależności i wpis do `THIRD_PARTY_NOTICES.md`.

## Etap 3 — analiza bez zapisu (proponowany pierwszy etap implementacji)

- [ ] Szkielet ZenBridge (CLI x64, wyjście JSON), ZenKit jako zależność przypięta do rewizji.
- [ ] Odczyt świata, eksport struktury, zapytania o VOby, statystyki.
- [ ] Testy automatyczne na kopiach rzeczywistych światów.

## Etap 4 — walidacja i porównywanie

- [ ] Walidacja struktury, referencji, WayNet i zgodności z wersją silnika.
- [ ] Diff dwóch światów.

## Etap 5 — bezpieczna edycja

- [ ] Wymagania z [SAFETY.md](SAFETY.md): kopia, zapis do osobnego pliku, raport, weryfikacja, wycofanie.
- [ ] Własna bezstratna warstwa zapisu na poziomie archiwum (kopiowanie niezmienionych fragmentów bajt w bajt) zamiast `World::save()`.
- [ ] Podstawowe operacje na VObach; test zapis→odczyt zachowujący niezmienione dane.
- [ ] Sprawdzenie wyniku w Spacerze i w grze na kopii testowej (za zgodą).

## Etap 6 i dalej

- Rozszerzona edycja (WayNet, klasy specjalne), operacje masowe, import/eksport fragmentów.
- Dystrybucja bez kompilatora, dokumentacja użytkownika, testy zgodności.
- Opcjonalna współpraca z DevBridge.
