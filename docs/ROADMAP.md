# Backlog techniczny (ROADMAP)

[English version](ROADMAP.en.md)

**Plan kierunkowy, nie harmonogram.** Kolejność i zakres wymagają zatwierdzenia przez właściciela i mogą się zmienić po audycie. Kierunek ogólny opisuje [PROJECT.md](../PROJECT.md). Aktualny stan: [PROJECT_STATUS.md](PROJECT_STATUS.md).

## Etap 0 — przygotowanie środowiska (zakończony warunkowo)

- [x] Struktura projektu, repozytorium, polityka językowa PL/EN.
- [x] Bajtowo zgodna kopia testowa Gothic II 2.6.
- [x] Lokalne kopie projektów referencyjnych i Gothic/Union API.
- [x] Współdzielony toolchain x86 zweryfikowany (`scripts/verify-toolchain.ps1`).
- [x] Dokumentacja kierunkowa, zasady dla agentów, bezpieczeństwo, zależności, przenośność.
- [ ] Pełne światy ZEN dostępne w zestawie testowym (wypakowanie z VDF lub G2MDK).
- [ ] G2MDK 2.6 + 2.6a zainstalowane w osobnej kopii testowej (wymaga UAC i zgody właściciela).

## Etap 1 — audyt (proponowany pierwszy etap właściwych prac)

- [ ] Wypakowanie światów z `Worlds.vdf`/`Worlds_Addon.vdf` do `sandbox/` narzędziem open source (np. zbudowanym poza drzewem ZenKit/phoenix-studio) i spis wariantów ZEN (ASCII, binarny, binsafe).
- [ ] Ocena ZenKit: zakres odczytu i zapisu ZEN, obsługiwane klasy VObów, wersje, jakość, licencja podmodułów.
- [ ] Ocena Spacer.NET (Union + C#): architektura, interfejs, możliwość sterowania przez agenta.
- [ ] Ocena Gothic API / Union API dla wariantu natywnego pluginu.
- [ ] Test statyczny: odczyt świata dwoma niezależnymi narzędziami i porównanie wyników.
- [ ] Raport z rekomendacją architektury (offline / plugin / hybryda), języka, systemu budowania i licencji.

## Etap 2 — decyzja właściciela

- [ ] Wybór architektury, języka, systemu budowania i licencji, zapis w [DECISIONS.md](DECISIONS.md).
- [ ] Zatwierdzenie zależności i wpis do `THIRD_PARTY_NOTICES.md`.

## Etap 3 — analiza bez zapisu

- [ ] Szkielet ZenBridge i interfejs dla agentów (np. CLI z wyjściem JSON).
- [ ] Odczyt świata, eksport struktury, zapytania o VOby, statystyki.
- [ ] Testy automatyczne na kopiach rzeczywistych światów.

## Etap 4 — walidacja i porównywanie

- [ ] Walidacja struktury, referencji, WayNet i zgodności z wersją silnika.
- [ ] Diff dwóch światów.

## Etap 5 — bezpieczna edycja

- [ ] Wymagania z [SAFETY.md](SAFETY.md): kopia, zapis do osobnego pliku, raport, weryfikacja, wycofanie.
- [ ] Podstawowe operacje na VObach; test zapis→odczyt zachowujący niezmienione dane.
- [ ] Sprawdzenie wyniku w Spacerze i w grze na kopii testowej (za zgodą).

## Etap 6 i dalej

- Rozszerzona edycja (WayNet, klasy specjalne), operacje masowe, import/eksport fragmentów.
- Dystrybucja bez kompilatora, dokumentacja użytkownika, testy zgodności.
- Opcjonalna współpraca z DevBridge.
