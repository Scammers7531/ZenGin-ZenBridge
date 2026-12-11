# Lokalne środowisko testowe

[English version](TEST_ENVIRONMENT.en.md)

## Zasady separacji

- `game/` — kopia testowa gry, **tylko do odczytu**. Nie jest instalacją produkcyjną i nie jest powiązana z DevBridge, GO3 ani GO3 DEV.
- `sandbox/` — robocze kopie światów do eksperymentów; każdy eksperyment na własnej kopii.
- `backups/` — kopie zapasowe wykonywane przed każdym zapisem.
- `build/` — kompilacje robocze; `logs/` — raporty i wyniki.
- Wszystkie powyższe katalogi są ignorowane przez Git i nie mogą być publikowane.

## Kopia gry

Ignorowany przez Git katalog `game/` zawiera kopię testową Gothic II: Noc Kruka 2.6 PL. Porównanie z oryginałem potwierdziło zgodność bajt po bajcie: 435 plików i 3 993 244 597 bajtów. Metadane wskazują Gothic2.exe 2.6 (fix) i Spacer2.exe 2.6 (mod). Oryginał nie został zmieniony ani uruchomiony; użytkownik później usunął oryginał z pulpitu.

Kopia zawiera SystemPack oraz archiwa `Data/Worlds.vdf` (100 822 945 B) i `Data/Worlds_Addon.vdf` (135 671 400 B), w których znajdują się skompilowane światy. Katalog `_work/Data/Presets` zawiera `DialogCams.zen`, `Lensflare.zen` i `LIGHTPRESETS.ZEN`; to presety, nie pełne światy. Katalog `launcher/` zawiera launcher z modyfikacjami firm trzecich — nie jest potrzebny do testów ZenBridge i nie wolno go publikować. Union nie został wykryty.

**Pełnych światów ZEN nie wypakowano.** Uzyskanie ich (z VDF przez otwarte narzędzie lub z G2MDK) jest pierwszym zadaniem etapu audytu.

## G2MDK

Do ignorowanego `reference/installers/` pobrano instalatory G2MDK 2.6 (66 314 137 B) i aktualizacji 2.6a (183 790 B) z repozytorium GitHub GothicII/tools, rewizja `9ced374e729bb0bf276742c39f6b4335993be05f`. Pliki nie mają podpisu Authenticode; hash 2.6 odpowiada obiektowi GitHub, co potwierdza zgodność z repozytorium, a nie tożsamość wydawcy.

Instalacja G2MDK nie została ukończona. Oba pliki są instalatorami NSIS (`/S`, `/D=...`). Uruchomienie 2.6 w kopii `game/` zakończyło się komunikatem Windows „Operacja została anulowana przez użytkownika” (UAC). Porównanie kopii z manifestem hashy sprzed próby (`logs/game-pre-g2mdk-hashes.json`) wykazało 435 plików i 3 993 244 597 B bez zmian. Aktualizacji 2.6a nie uruchamiano. Nie omijano zabezpieczeń Windows. Użytkownik zaakceptował EULA MDK.

Instalacja G2MDK wymaga uprawnień administratora i zgody właściciela. Zalecenie: instalować do osobnej kopii (np. `sandbox/g2mdk-test/`), a nie bezpośrednio do `game/`, i porównać wynik z manifestem hashy.

## Testy wykonane

| Test | Rodzaj | Wynik |
|---|---|---|
| Zgodność kopii gry z oryginałem (SHA-256, 435 plików) | potwierdzone | zgodna |
| CMake 4.5.1 + Ninja 1.13.2, projekt bez języka (2026-12-10) | test statyczny | przeszedł; narzędzia później przeniesione |
| `scripts/verify-toolchain.ps1`: C++20, MSVC x86, SDK 10.0.22621, CMake 3.31.9, Ninja 1.12.1 (2026-12-11) | test środowiska | przeszedł; program uruchomiony, PE 0x14C |
| Odczyt światów ZEN istniejącymi narzędziami | — | niewykonany |
| Testy funkcji ZenBridge | — | brak implementacji |

Nie uruchomiono Gothica ani Spacera. Nie otwierano świata w Spacerze.

## Zasady przyszłych testów

- Każdy test pracuje na kopii świata w `sandbox/`, nigdy na `game/`.
- Wynik testu zapisu porównuj z wejściem (diff strukturalny i sumy kontrolne niezmienionych części).
- Testy oznaczaj jako statyczne lub potwierdzone (zob. [AGENTS.md](../AGENTS.md)).
- Testy uruchomieniowe w grze lub Spacerze wymagają zgody w zadaniu i odbywają się na kopii.
- Do publicznego repozytorium nie trafiają światy ani dane gry; testy publiczne mogą używać wyłącznie danych wygenerowanych lub o jasnej licencji.
