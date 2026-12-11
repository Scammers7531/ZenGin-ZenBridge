# Architektura — rekomendacja i kryteria

**Status: rekomendacja do decyzji właściciela (aktualizacja 2026-12-11). Architektura nie jest jeszcze zatwierdzona.** Dowody: [badanie ZenKit i światów](research/2026-12-11-zenkit-worlds.md), [przyczyny różnic zapisu, natywny zapis i Spacer.NET](research/2026-12-11-native-save-spacernet.md).

## Cel nadrzędny

ZenBridge ma być pełnoprawnym odpowiednikiem Spacera dla agentów AI: otwieranie, przeglądanie, tworzenie i edycja VObów, WayNet, kompilacja świata i światła oraz bezpieczny zapis. Nie ma to być wyłącznie analizator plików ZEN.

## Preferencja właściciela

Preferowany kierunek: samodzielny program działający niezależnie od uruchomionego Gothica, obsługiwany przez agentów AI. ZenBridge nie musi być aplikacją x86 tylko dlatego, że DevBridge nią jest.

## Rekomendacja (hybryda)

1. **Rdzeń offline** — samodzielny program (x64) z interfejsem dla agentów (CLI z wyjściem JSON, schemat planu operacji). Odczyt, zapytania, walidacja, diff i raporty działają bez gry.
2. **Odczyt przez ZenKit** (MIT) — potwierdzony na 6 pełnych światach G2/NK bez ostrzeżeń.
3. **Zapis offline: ZenKit z poprawkami** — przyczyny różnic `World::save()` są zlokalizowane (kilkanaście małych błędów). Najpierw poprawki i ponowny test round-trip, najlepiej zgłoszone upstream. **Własna bezstratna warstwa zapisu nie jest przesądzona**; rozważymy ją dopiero, gdy poprawiony ZenKit i zapis natywny okażą się niewystarczające.
4. **Natywny backend ZenGin** — własny plugin Union ZenBridge (x86, w procesie Spacer2.exe 2.6). Korzysta z funkcji silnika używanych przez Spacer.NET: `oCGame::LoadGame`/`SaveWorld`, `zCArchiverFactory` z `zARC_MODE_ASCII_PROPS` do ogólnej edycji właściwości, `zCObject::CreateNewInstance`, `CompileWorld`, `GenerateStaticWorldLighting`. Odpowiada za kompilację, światło, edycję geometrii, zapis referencyjny i sprawdzenie, czy silnik czyta wynik. Wzorce z SpacerNET_Union (MIT) adaptujemy z atrybucją, **bez forka**.
5. **Weryfikacja niezależna** — każdy zapis porównujemy niezależnym czytnikiem (prototyp `bsdump`) z oryginałem i planem zmian.

## Odrzucone lub niezalecane

- **Sam `World::save()` ZenKit 1.3.0 bez poprawek** — wykazana utrata danych (geometria NK, bitpole zCVob, `colorAniList`, klucze).
- **Plugin Union jako jedyny rdzeń** — wymaga uruchomionego silnika i procesu x86, utrudnia testy; pozostaje backendem.
- **Fork Spacer.NET** — wykluczony założeniami projektu. Wariant „zastępcza DLL interfejsu” sterująca niezmienionym pluginem jest możliwy, ale wiąże ZenBridge z wewnętrznym ABI konkretnej wersji Spacer.NET.

## Kryteria oceny (bez zmian)

Poprawność dla wariantów ZEN Nocy Kruka; bezpieczny zapis, walidacja, kopia, wycofanie; prawa do ponownego użycia; przenośność; testowalność; niezależność od DevBridge i dostawców AI.

## Otwarte decyzje właściciela

Zatwierdzenie architektury (hybryda czy sam rdzeń offline), zgłaszanie poprawek do ZenKit, instalacja Union runtime w kopii testowej gry, język (C++20 naturalny przy ZenKit i Union), system budowania (CMake), licencja projektu.
