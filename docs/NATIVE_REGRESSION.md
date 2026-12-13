# Procedura regresji backendu natywnego (etap 5)

Wersja angielska: [NATIVE_REGRESSION.en.md](NATIVE_REGRESSION.en.md). Wersja polska jest obowiązująca.

Ten dokument opisuje powtarzalną procedurę: otwarcie świata, render, dodanie VOba, zrzuty przed i po dodaniu oraz po usunięciu, oraz to, co jest potwierdzone, a co nie.

## Stan na 2026-12-12

| Funkcja | Stan | Dowód |
|---|---|---|
| Otwarcie świata (OLDWORLD, NEWWORLD z Worlds_Addon) | potwierdzone | przebiegi 220427 i 220753, sprawdzenia `open_world`, `state_world_loaded` PASS |
| Render i zrzut ekranu (TGA 1600x900) | potwierdzone | `render`, `shot_world`, `world_image_structured` PASS |
| Dodanie VOba przed kamerą (`vob_in_front`) | potwierdzone | `vob_in_front` PASS, pozycja w odpowiedzi, `visual_set` true |
| Przyrost liczby VObów w tym samym takcie | potwierdzone | `total_before` / `total_after` (+1), `vob_count_plus_one` PASS |
| Usunięcie dodanego VOba (`vob_remove_added`) | potwierdzone | `total_after` = przed dodaniem, `vob_removed` PASS |
| Obecność obiektu na zrzucie (ocena ręczna) | potwierdzone ręcznie | zrzuty `*_02_added.png` z przebiegów 220427 (OLDWORLD) i 220753 (NEWWORLD): obiekt widoczny w kadrze |
| Metryka obrazu (`added_vob_visible`, `control_repeatable`, `control_without_object_matches_baseline`) | **niepotwierdzona** | przebiegi dały BŁĄD (patrz niżej); nie służy jako dowód |
| `freeze_world on|off` | zaimplementowane, **nie** jest pełnym zamrożeniem | wstrzymuje `oCWorldTimer::Timer`; zrzuty kontrolne nadal się różnią |
| Bbox VOba w odpowiedzi | **nie zaimplementowane** | plugin raportuje pozycję i `visual_set`, bez bbox |

### Dlaczego metryka obrazu jest niepotwierdzona

- Przebieg OLDWORLD 220427: dwa zrzuty kontrolne zrobione przy zamrożonym świecie różnią się w 1,45 % pikseli, rozrzuconych po całym kadrze. Zrzut po usunięciu VOba różni się od kontroli w 3,05 %.
- Przebieg NEWWORLD 220753: dwa zrzuty kontrolne są powtarzalne (0,24 %), ale zrzut po usunięciu różni się od kontroli w 46 %. Stan sceny (położenie NPC i kamery) był inny niż w kontrolach.
- Metryka `added_vob_visible` w przebiegu OLDWORLD zwróciła PASS, ale zmiana obejmowała cały kadr, więc nie dowodzi obecności obiektu.
- Dlatego sprawdzenia obrazowe są zapisane w logu jako wyniki (PASS/FAIL), ale ich wynik nie jest traktowany jako potwierdzenie. Nie dostrajano progów po przebiegu.

Źródło różnic: stan sceny nie zależy wyłącznie od `oCWorldTimer` (prawdopodobnie też od zegara silnika, animacji i logiki gry). Zgodnie z decyzją właściciela nie ingerowano w `zCTimer` ani nie dodawano hooków wyłącznie dla tej metryki.

## Kolejność poleceń (zalecana sekwencja)

Każdy świat uruchamiany osobno (`-Worlds` jednym światem na wywołanie):

1. `ping` (czekaj na odpowiedź; start Union i menu może trwać kilka minut)
2. `open <nazwa>.ZEN`
3. `state` (sprawdź `world_name` i `camera`)
4. `suppress_menu on`
5. `screen_views`, `screen_clear` (usuwa widoki menu)
6. `list_vobs` (zapis `vobs-before.txt`; indeks pierwszego `oCMobDoor` jako obiekt do dodania)
7. `render`
8. `freeze_world on` (częściowe; patrz wyżej)
9. `shot <NAME>_01_ctrl_a.tga`, `shot <NAME>_01b_ctrl_b.tga`
10. `vob_in_front <dystans> <indeks>` (dystans 400; odpowiedź: `pos`, `visual_set`, `total_before`, `total_after`)
11. `shot <NAME>_02_added.tga`
12. `vob_remove_added` (odpowiedź: `total_before`, `total_after`)
13. `shot <NAME>_03_removed.tga`
14. `freeze_world off`
15. `state`, `list_vobs`

Skrypt: `scripts/native/Invoke-NativeRegression.ps1 -Worlds <NAZWA>.ZEN` (przed uruchomieniem `scripts/native/New-NativeTestGame.ps1` buduje kopię testową).

## Kopia testowa i jej ograniczenia

- Źródło gry `game\` jest tylko do odczytu. Kopia: `sandbox\native-regression\game` (ignorowana przez git).
- Nakładka Union: `sandbox\union-overlay` (sumy SHA-256 w `sandbox\union-overlay.sha256`).
- Wtyczka: `build\integration-native-x86\Release\ZenBridgeNative.dll` kopiowana do `System\Autorun`.
- Ustawienia `Gothic.ini` w kopii: `playLogoVideos=0`, `gameAbnormalExit=0`, `idComputerName` i `idUserName` zgodne z tym komputerem (bez tego gra blokuje się na dialogu „Pierwsze uruchomienie”).
- **Uwaga:** obecna kopia testowa była częściowo edytowana ręcznie (Gothic.ini) przed napisaniem `New-NativeTestGame.ps1`. Powtórzenie kopii od zera tym skryptem nie zostało jeszcze wykonane.
- Świat NEWWORLD: `Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN` (SHA-256 `b4dac867…`).

## Wyniki przebiegów (2026-12-12)

| Przebieg | Świat | Wynik ogólny | Uwagi |
|---|---|---|---|
| 220427 | OLDWORLD | BŁĄD | `control_repeatable` 1,45 %, `control_without_object_matches_baseline` 3,05 % (metryka obrazu) |
| 220753 | NEWWORLD | BŁĄD | `world_image_not_white` FAIL (średnia jasność 27,3 przy progu 30), `control_without_object_matches_baseline` 46 % |

Wszystkie sprawdzenia strukturalne (ping, otwarcie, dodanie, przyrost liczby VObów, usunięcie, zrzuty, stan silnika) przeszły w obu przebiegach.

## Podział kryteriów (od 2026-12-13)

Werdykt przebiegu (`passed`) opiera się wyłącznie na sprawdzeniach stanu silnika: `Assert-Check` (otwarcie świata,
odczyt właściwości VOba i waypointu, liczba VObów, brak okien modalnych). Metryki obrazu są **diagnostyczne**
(`Add-Diagnostic`, pole `diagnostics` w `result.json`, linie `DIAG` w logu). Nie wpływają na werdykt.

Diagnostyczne są: `world_image_not_white`, `world_image_structured`, `control_repeatable`,
`control_without_object_matches_baseline`, `added_vob_visible`, `added_image_not_white`.

Progi (0,5 %, 1 %, luma) pozostają bez zmian i nie są dostrajane po przebiegu. Wiarygodny test wizualny wymaga
kontrolowanej kamery i danych geometrycznych (bbox VOba, rzutowanie na ekran); do tego czasu obraz nie jest dowodem.

## Co dalej

- Zdecydować, czy metryka obrazu ma być oparta na obszarze przewidywanym z pozycji i wymiaru obiektu (wymaga rzutowania na ekran i bbox z wtyczki), czy pozostać przy weryfikacji strukturalnej i ocenie ręcznej.
- Dodać do wtyczki bbox VOba.
- Powtórzyć kopię testową od zera skryptem.
