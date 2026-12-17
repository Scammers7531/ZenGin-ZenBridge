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
- Kopia jest minimalna (ok. 1,2 GB): bez modów z launchera, nagrań dialogów i filmów. Dociągnięcie: `New-NativeTestGame.ps1 -Restore Speech,Video,Launcher`. Potwierdzone 2026-12-17: kopia zbudowana od zera tym skryptem uruchamia grę i przechodzi część `uncompiled` scenariusza geometrii.
- Polecenie `shot` wtyczki zapisuje TGA; po analizie skrypty zamieniają zrzuty bezstratnie na PNG (`Convert-Shots.ps1`), a TGA usuwają.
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

## Etap 3: widok, rzut, wybór, raycast, bounding box (2026-12-13)

Skrypt: `scripts/native/Invoke-Stage3Experiment.ps1` (kopia testowa, jeden zapis NEWWORLD z czterema VObami testowymi). Pomocniczo: `scripts/native/stage3_image_diff.py` (porównanie zrzutów ON/OFF z rzutem silnika). Wynik ostatniego przebiegu: `build/stage3/20261213-191107/result.json` — 39 sprawdzeń, 38 PASS, 1 FAIL (`image_projection_mapping`, patrz niżej).

Nowe polecenia wtyczki (odczyt i sterowanie; wszystkie działają w wątku silnika):
- `cam_own` — tworzy własny VOb kamery (uśpiony, bez AI, dodany do świata) i podpina go pod kamerę gry. Stary VOb gry nie jest usuwany. Wzór: AST-World-Editor `CEditCamera`.
- `cam_info` — pozycja kamery (`GetCamPos`), wektor patrzenia obiektu kamery, FOV i viewport.
- `cam_look px py pz tx ty tz` — ustawia VOb kamery w punkcie i kieruje patrzenie na cel, potem `Activate()`.
- `project x y z` — rzut punktu świata na ekran: `camMatrix * p` (przestrzeń kamery), dopiero potem `zCCamera::Project`; zwraca `screen`, `depth`, `in_view`.
- `pick px py maxdist` — wybór sceny pod pikselem (`PickScene`, raport `traceRayReport`).
- `raycast ox oy oz dx dy dz flags` — promień `origin → origin+dir` (`TraceRayNearestHit`); długość `dir` to zasięg. Flagi z `zWorld.h` (domyślnie w skrypcie `164` = VOB_BBOX + STAT_POLY + POLY_NORMAL).
- `pick_grid cols rows maxdist` — siatka pikseli po viewporcie; zlicza trafienia VObów (widoczność w sensie wyboru, nie renderowania).
- `vob_bbox <nazwa>` — lokalny bounding box (`GetBBox3DLocal`) i osiem naroznikow w świecie.
- `vob_place <nazwa> x y z` — ustawia pozycję VOba (test; wyłącza fizykę).
- `vob_add_named x y z <źródło> <nazwa>` — nowy VOb z wizualizacją VOba o nazwie `<źródło>`, dodany do świata (rejestracja w bieżącym sektorze).
- `shot` — od tej wersji renderuje dwie klatki przed kopią bufora przedniego (stabilność zrzutu: szum OFF/OFF2 = 0 px w przebiegu 191107).

Co potwierdzono w silniku (`potwierdzone`, wynik 191107):
- Kamera: `cam_look` + `cam_info` zgodne z zadaną pozycją (różnica 0,00004), po `cam_own`. Bez `cam_own` gra przesuwa kamerę między poleceniami (`camera_pose` FAIL, pozycja np. 30057, 4824, 5396 zamiast 37896, 6039, 32778).
- Rzut: punkt na osi patrzenia kamery (C + 400·at) trafia w środek viewportu (800, 450). Punkty przed kamerą mają `depth > 0`.
- Wybór po pikselu z rzutu zwraca właściwy VOb dla każdego z czterech obiektów testowych.
- Raycast z kamery w kierunku VOba trafia ten VOb (cztery obiekty, dystans 362–380 jedn.).
- Bounding box: osiem naroznikow w świecie zawiera środek VOba; rzut naroznikow daje ekranowy prostokąt, w którym leży rzut środka (cztery obiekty).
- Zrzut bez menu i nakładek: `suppress_menu` nie wystarcza — menu i HUD są widokami ekranu. Potrzebne jest `screen_clear` (jak w regresji). Po nim zrzut pokazuje świat (plik `build/stage3/20261213-175339/shot.png`).

Czego NIE potwierdzono:
- **Mapowanie obrazu na rzut** (`image_projection_mapping`, FAIL). Nowe VOby z wizualizacją `OW_MISC_WALL_TORCH_01.3DS` nie zmieniają obrazu: różnica ON−OFF w oknach obiektów = 0 px. Wyniki pick i raycast są spójne, ale obiektów nie widać na zrzucie. Przyczyna nieustalona. Hipotezy (do zbadania): (a) własny VOb kamery nie jest zarejestrowany w sektorze BSP kamery; (b) wizualizacja torcha nie jest rysowana przy tej kamerze; (c) bufor zrzutu 1440×900 przy viewporcie 1600×900 (`Gothic.ini`), rozbieżność nieudokumentowana. Kontrola z kamerą gry (`-GameCamera`) nie była możliwa, bo gra przesuwa kamerę.
- Zasłanianie: `pick_grid` liczy VOby, których nie widać na zrzucie (obiekty z pliku, przesunięte poza sektor, nadal są trafiane). Widoczność w sensie wyboru nie jest widocznością w renderze.

Ograniczenia znalezione przy okazji:
- Zapisana pozycja VOba po `vob_place` nie zawsze odpowiada żądanej (w przebiegach z fizyką różnica do kilkudziesięciu jednostek). Test używa odczytu `vob_info`, nie wartości żądanej.
- Ciemna bryła w środku kadru (przebieg 175339): sondy `pick` w pikselach, które ją pokrywają, zwróciły geometrię statyczną bez nazwy VOba (odległości 567 i 1218 jedn.). Nie ustalono, czy to ta bryła, ani czy jest to geometria wizualna bez kolizji.

## Kontrola renderowania VObów etapu 3 (2026-12-13)

Skrypt: `scripts/native/Invoke-Stage3RenderControl.ps1` (kopia testowa, jedno uruchomienie Gothica na przebieg). Każda faza: zrzut OFF, zrzut OFF2 (szum), `vob_in_front` lub `vob_add_named`, zrzut ON, `vob_remove_added` lub przesunięcie VOba poza kadr. Liczenie zmian: okno ±120 px wokół rzutu obiektu.

| Przebieg | Faza | Pozycja kamery | Dodanie | Zmiana w oknie (szum) |
|---|---|---|---|---|
| 192838 | A | kamera gry (start gracza) | `vob_in_front` 400, wizualizacja oCMobDoor | 16302 (94) |
| 192838 | B | własny VOb (`cam_own` + `cam_look` w pozę kamery gry) | `vob_in_front` 400, oCMobDoor | 37038 (281) |
| 193117 | C | własny VOb, poza B | `vob_add_named` 400 z `ZB_S3_A` (torch) | 1807 (73–159) |
| 193336 | C | poza etapu 3 (37896, 6039, 32778) | `vob_add_named` 400 z `ZB_S3_A` | 43 (136 w całym kadrze) |
| 193533 | C | poza etapu 3 | `vob_add_named` 150 z `ZB_S3_A` | 2 (2 w całym kadrze) |

Przebieg 192616 jest nieważny: `cam_own` tworzy VOb w punkcie (0,0,0), a bez `cam_look` kamera patrzyła na nieustabilizowaną scenę (szum OFF/OFF2 25672 px). Nie używać jako dowodu.

Wnioski (test kontrolny, potwierdzone na zrzutach):
- Kamera własna nie blokuje renderowania: obiekt dodany przez `vob_in_front` jest widoczny w pozie B (zrzut `ctrl_B_on.png` pokazuje blok skrzyń w środku kadru, którego nie ma na `ctrl_B_off.png`).
- Ścieżka `vob_add_named` z wizualizacją torcha rysuje obiekt (przebieg 193117).
- W pozie etapu 3 obiekt nie pojawia się ani w 400, ani w 150 jednostkach. Na zrzucie odniesienia (`ctrl_C_off.png`, przebieg 193336) w centrum kadru jest duża ciemna bryła, która zasłania punkt rzutu. Przy 150 jednostkach obiekt nadal nie jest widoczny, więc bryła musi być bliżej niż 150 jednostek. Tożsamość bryły nieustalona (nie zweryfikowano, czy to VOB z pliku, czy geometria wizualna).
- Wniosek: przyczyną braku obiektów w etapie 3 jest najpewniej zasłonięcie przez bliską bryłę, a nie działanie kamery ani ścieżki dodawania. Hipoteza sektora (VOB poza sektorem kamery) nie jest potrzebna do wyjaśnienia tych danych, ale nie została wykluczona. Do sprawdzenia: rzut z wyższym przesunięciem (ponad bryłą) lub identyfikacja bryły przez `pick` z poziomu bezpośrednio przed nią.

## Mapowanie obrazu na rzut etapu 3: potwierdzone w pozie bez zasłonięcia (2026-12-13)

Przyczyna poprzedniego FAIL: poza testowa (kotwica waypointa, kamera 900 jedn. od niej) leżała w skale. Ciemna bryła w centrum kadru to geometria statyczna bliżej niż 150 jedn. (najbliższy VOB z listy świata: 606 jedn.). Obiekty za nią nie były widoczne także w kontroli (`Invoke-Stage3RenderControl.ps1`, przebiegi 193336, 193533). Poza w pokoju startowym gracza (30057,5396,-15494) jest czysta; kontrola torcha rysuje tam obiekt (1807 px przy szumie do 159).

Wykonano: `Invoke-Stage3Experiment.ps1 -CameraPose '30057.5254 5396.3394 -15494.1543 29505.6 5272.3 -16318.7'` (przebieg `build/stage3/20261213-194905`, 39 sprawdzeń PASS).

Poprawka procedury (wykryta w tym przebiegu): zrzut OFF2 („szum”) był robiony po przywróceniu obiektów, więc był zrzutem ON. Przywrócenie przeniesiono za OFF2. Przebieg 194409 (błędna kolejność) nie jest dowodem.

Wynik (okna ±40 px wokół przewidywanego punktu, 6400 px):

| Obiekt | ON−OFF | OFF−OFF2 (szum) | Błąd środka (scaled), px |
|---|---|---|---|
| ZB_S3_C | 1188 | 0 | 3,36 |
| ZB_S3_A | 1368 | 0 | 5,95 |
| ZB_S3_B | 1469 | 0 | 5,21 |
| ZB_S3_D | 1277 | 0 | 5,88 |

- Hipoteza tożsamościowa (x_obrazu = x_widoku): 0 znalezionych obiektów.
- Hipoteza skali poziomej 1440/1600 (x_obrazu = 0,9·x_widoku, y bez zmian): 4 znalezione, błąd ≤ 6 px. Ta skala tłumaczy nierozstrzygnięte wcześniej „1440 vs 1600” (bufor zrzutu jest węższy od viewportu).
- Tolerancja w sprawdzeniu `image_projection_mapping`: 8 px, ustalona przed tym przebiegiem; nie była dopasowywana do wyniku.
- Zrzut `build/stage3/20261213-194905/on.png` pokazuje cztery obiekty (wizualizacja torcha) na ścianach w przewidywanych miejscach.

Status: **potwierdzone** (wynik na zrzutach w grze, procedura jak wyżej). Zakres: rzut poziomy ze skalą 0,9 w jednej pozie i na czterech obiektach; nie dowodzi mapowania dla innych pozycji ani rozdzielczości.
