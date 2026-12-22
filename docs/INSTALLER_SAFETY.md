# Bezpieczeństwo instalatora

[English version](INSTALLER_SAFETY.en.md)

Raport z naprawy blokera P1 (2026-12-22) i opis obowiązujących zasad.

## Problem

`Install-ZenBridge.ps1 -Recreate` mógł skasować oryginalną grę i inne dane użytkownika. Wszystkie wcześniejsze paczki z `-Recreate` mają ten błąd i nie wolno ich używać.

1. **Brak kontroli przodka.** Instalator odrzucał `-Target` równy grze albo leżący w niej, ale nie katalog, który ją zawiera (np. `-Target D:\Gry` przy grze w `D:\Gry\Gothic II`). Potem `Remove-Item -Recurse -Force` usuwał cały katalog bez sprawdzenia, skąd pochodzi.
2. **Sprawdzany mógł być inny katalog niż kasowany.** Ścieżkę względną walidacja liczyła od katalogu procesu, a kasowanie od bieżącego katalogu PowerShella (znalezione przy naprawie).
3. **Podobne operacje w innych skryptach** (tabela niżej).

## Zasady po naprawie

Kod: `scripts/portable/ZenBridge-PathGuard.ps1` (w paczce obok instalatora; bez niego instalator nie działa).

- **Porównywane są rzeczywiste katalogi.** Windows rozwiązuje junction, symlink, `subst`, nazwy 8.3 i wielkość liter; dodatkowo porównywany jest numer katalogu na dysku. Kontrola działa w obie strony: cel nie może być grą, jej przodkiem ani potomkiem. Tak samo traktowane są pliki Union.
- **Miejsca chronione:** katalog główny dysku, Windows, Program Files, ProgramData, profile użytkowników i ich główne foldery (Pulpit, Dokumenty, AppData…), OneDrive, katalog tymczasowy, katalog ZenBridge. Wewnątrz ZenBridge dozwolone są tylko `game-copy` i `game-copy-<nazwa>`.
- **`-Recreate` wymaga dowodu pochodzenia:** manifestu `ZENBRIDGE_GAME_COPY.txt` (każdy plik z rozmiarem i SHA-256, położenie i numer katalogu) oraz zgodnego zapisu w `config\local.game-copies.json` tej samej instalacji ZenBridge. Sam `Gothic2.exe` niczego nie dowodzi.
- **Jeden nieznany, zmieniony, brakujący lub używany plik oznacza odmowę.** Najpierw sprawdzane jest wszystko, dopiero potem cokolwiek jest usuwane.
- **Nie ma rekurencyjnego kasowania.** Każdy plik jest blokowany, sprawdzany i usuwany przez ten sam uchwyt, więc nie da się go podmienić po sprawdzeniu. Katalogi usuwane są tylko puste; plik dodany w ostatniej chwili zostaje. Katalog celu jest zablokowany do końca instalacji.
- **Przerwana instalacja** nie zapisuje manifestu. Instalator nie usunie niedokończonej kopii i mówi, gdzie leży.

**Skutek dla użytkownika:** po pierwszym użyciu podglądu w kopii są nowe pliki (m.in. światy podglądu), więc `-Recreate` zwykle odmówi. To celowe. Bezpieczna droga to nowy katalog: `-Target "C:\ZenBridge-gra-2"`. Kopie utworzone przez starsze wersje nie mają manifestu i także nie będą odtwarzane.

## Kody odmowy

| Kod | Znaczenie |
|---|---|
| `overlaps_game`, `overlaps_source`, `overlaps_zenbridge` | cel pokrywa się z grą, plikami Union albo ZenBridge (w dowolną stronę) |
| `drive_root`, `protected` | katalog główny dysku, systemowy albo profil użytkownika |
| `target_is_link`, `target_is_file`, `path_invalid`, `path_ambiguous` | cel jest linkiem lub plikiem, ścieżka jest niepoprawna albo nie da się ustalić, na co wskazuje |
| `manifest_missing`, `manifest_invalid`, `manifest_location`, `manifest_mismatch`, `receipt_missing` | brak dowodu, że to nietknięta kopia z tej instalacji |
| `unknown_files`, `file_changed` | w kopii jest coś, czego instalator nie utworzył, albo plik zmieniono lub jest używany |
| `target_busy`, `target_changed` | katalogu nie da się zablokować albo zmienił się w trakcie; nic nie usunięto |
| `appeared_during_removal` | plik pojawił się już w trakcie usuwania: został zachowany, ale sprawdzone pliki starej kopii mogły zostać usunięte |

## Pozostałe skrypty

| Skrypt | Było | Jest |
|---|---|---|
| `scripts/native/New-NativeTestGame.ps1` | `-Target X -Recreate` kasował dowolny katalog | cel tylko wewnątrz `sandbox\`; stara kopia jest odsuwana (zmiana nazwy), nie kasowana |
| `scripts/package-portable-app.py`, `scripts/package-portable.py` | kasowały `--out/--name` bez sprawdzenia | usuwają tylko niezmienioną paczkę zgodną z jej sumami; `--name` musi być zwykłą nazwą |
| `scripts/portable/extract_worlds.py` | nadpisywał `worlds\*.ZEN` i kasował `worlds\extracted` | zmieniony świat zostaje obok jako `*.zachowany-…`; usuwany jest tylko własny katalog tymczasowy |
| `New-LocalPython.ps1`, `verify-toolchain.ps1 -Clean`, `Invoke-NativeRegression.ps1`, `Invoke-MeshSaveTest.ps1`, `Invoke-ReparentIdTest.ps1` | stała ścieżka, ale kasowana także przez link | odmowa, gdy ścieżka lub coś w drzewie jest linkiem albo leży poza projektem |
| `scripts/check-portable-install.py` | mógł na końcu usunąć katalog istniejący przed testem | przerywa, jeśli katalog już istnieje |
| `scripts/ensure_worlds.py`, `scripts/tools/Clear-TestArtifacts.ps1` | — | bez zmian: pierwszy usuwa tylko własny katalog tymczasowy, drugi przenosi do `DO_USUNIECIA` |

Kod programu (`src/`) usuwa tylko pojedyncze pliki o ustalonych nazwach; nie ma w nim rekurencyjnego kasowania.

## Weryfikacja

`tests/app/test_installer_safety.py` uruchamia prawdziwy instalator na sztucznej grze z plikami-wartownikami w katalogu tymczasowym. Po każdej odmowie porównuje treść, czas zapisu i atrybuty wszystkich plików przed i po, także w katalogu TEMP. Prawdziwe katalogi systemowe sprawdza wyłącznie funkcja walidująca, która niczego nie zmienia. Test działa w CI (`offline-ci`, Windows) w PowerShell 5.1 i 7.

| Przebieg (2026-12-22) | Wynik |
|---|---|
| CI `offline-ci`, Windows, PowerShell 5.1 i 7 (commit `cb37c60`) | 48/48 w obu wersjach, bez pominiętych; test profilu był wtedy zbyt łagodny (niżej) |
| Komputer deweloperski, PowerShell 5.1 (commit `1b136d3`) | 47 zaliczonych, 1 pominięty (brak uprawnień do symlinków; CI go wykonuje) |
| **CI `offline-ci` po poprawce profilu, PowerShell 5.1 i 7 (commit `4ed4fd6`)** | **49/49 w obu wersjach, bez pominiętych; całe CI zielone** |
| Komputer deweloperski po poprawce profilu, PowerShell 5.1 i 7.7.1 | 49 testów w każdej wersji: 48 zaliczonych, 1 pominięty (symlinki) |
| Kontrola negatywna poprawki profilu: poprzedni instalator w PowerShell 7 | test wykrywa utworzony `ModuleAnalysisCache-…` |
| Kontrola negatywna: 19 z tych testów na instalatorze sprzed naprawy (`bfbaac5`) | 18 przypadków utraty lub zmiany sztucznych danych, w tym katalogu nadrzędnego gry i katalogu udającego inną instalację |

Testy znalazły też błąd w pierwszej wersji naprawy: moduł blokował sobie odczyt manifestu i `-Recreate` odmawiał zawsze (bez utraty danych).

## Zmiana pliku w profilu mimo odmowy (CI #51073384029)

W PowerShell 7 `test_user_profile` nie przeszedł trzech podprób: instalator odmówił (`protected`), ale w sztucznym profilu zmienił się plik. Pierwsza poprawka (`cb37c60`) tylko pomijała w teście katalogi podręczne PowerShella. To było za szerokie: ukrywało także zmianę powodowaną przez instalator. Zdarzenia na dysku, procesy i czas zmierzono osobno (PowerShell 5.1 i 7.7.1):

| Plik w `AppData\Local\Microsoft\…` | Kto i kiedy zapisuje | Wniosek |
|---|---|---|
| `StartupProfileData-NonInteractive` (ten zmienił się w CI) | Sam proces PowerShella (środowisko .NET), przy każdym starcie, także dla pustego skryptu. W 5.1 tuż przed zamknięciem procesu, już po odmowie. W 7 kilkanaście sekund po starcie albo przy zamknięciu. | Nie zależy od instalatora. W 7 zapis znika po wyłączeniu go w .NET (`DOTNET_MultiCoreJitNoProfileGather=1`), co potwierdza źródło. |
| `ModuleAnalysisCache-…` (tylko PowerShell 7) | Proces PowerShella, ale dopiero gdy skrypt użyje poleceń. Pusty skrypt go nie tworzy, instalator tworzył. | **Udział instalatora. Naprawione:** instalator wyłącza ten plik na czas swojego pierwszego polecenia i przywraca ustawienie. |

- **Dlaczego 5.1 przechodził:** przypadkiem. Sztuczny profil nie miał `AppData`, więc PowerShell 5.1 nie miał gdzie pisać. Z `AppData`, jak u prawdziwego użytkownika, 5.1 też zmienia swój plik.
- **Czy test sam zmienia dane:** nie. Bez uruchamiania PowerShella nic się nie zmienia.
- **Test po zmianie nie pomija żadnego katalogu.** W `test_user_profile` nazwę pliku procesu zajmuje katalog, więc PowerShell go nie zapisze, a każda inna zmiana jest błędem. Drugi test (`test_only_host_file_changes_in_real_profile`) sprawdza zwykły profil: pusty skrypt zapisuje ten plik, a odmowa instalatora nie zmienia niczego poza nim.
- **Co zostaje:** PowerShell nadal zapisuje własny `StartupProfileData-…` przy każdym uruchomieniu. Skrypt nie może temu zapobiec, bo robi to program, który go wykonuje. Ten plik nie zawiera danych użytkownika i powstaje także bez ZenBridge.

## Ograniczenia

- Ochrona dotyczy pomyłek, linków i zmian w trakcie pracy. Nie chroni przed programem działającym na koncie użytkownika, który celowo sfałszuje manifest i zapis w `config`; taki program może skasować te dane sam.
- Kopia gry wymaga dysku lokalnego z literą. Ścieżki sieciowe jako cel są odrzucane.
- Na dyskach FAT/exFAT numer katalogu może się zmienić; `-Recreate` wtedy odmówi.
