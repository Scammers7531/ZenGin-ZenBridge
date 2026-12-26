# Audyt GUI względem API i Spacera II

[English version](GUI_AUDIT.en.md)

Stan: 2026-12-22, audyt zakończony. Sekcje 1–3 opisują stan z 2026-12-19. Od tego czasu doszły zakładka **Spawn** i ekran importu 3DS/OBJ w zakładce Geometria, a poleceń jest 214. Wyniki praktyczne: sekcja 4 i „Dokończenie audytu”.

## 0. Stan 2026-12-25 (odpowiedź na A-05)

Sekcje 1–4 opisują wcześniejszy stan i zostają jako historia. Aktualnie:

| Zbiór | Liczba |
|---|---|
| polecenia własne programu (`api.ZENBRIDGE`) | 105 |
| polecenia działającego silnika (`catalog.ENGINE`) | 31 |
| polecenia offline udostępnione przez API | 107 |
| **razem w `describe`** | **243** |

**Nowa zakładka „Narzędzia”** (`src/app/zenbridge/web/tools.js`) ma 65 formularzy w 10 grupach: geometria (tworzenie, zmiana, UV), oświetlenie, edycja wielu obiektów, obiekty silnika, movery i triggery, kamera fabularna, świat w podglądzie, światy i mody. Żaden nie wymaga nazwy polecenia ani JSON:

- pole współrzędnych można wypełnić punktem, na który patrzy kamera, albo pozycją zaznaczonego obiektu,
- zakres zmiany (obiekty według warunków, ściany według materiału, numerów lub obszaru) można obejrzeć przed wykonaniem przyciskiem „Pokaż, co obejmie”; obiekty są wtedy obrysowane na podglądzie,
- błędna wartość jest odrzucana z nazwą pola, pusty zakres nie obejmie przypadkiem całego świata, a operacja bez skutku mówi, że nic nie zmieniła,
- po awarii programu w nagłówku pojawia się „Odzyskaj przerwaną pracę”.

**Sprawdzone w przeglądarce 2026-12-25** na zadaniu z reprodukcji audytora: pusty warsztat, pokój, portal między sektorami, przesunięcie ścian z podglądem zakresu, UV z błędną i poprawną wartością, cofnięcie; przesunięcie wielu obiektów i dokładne cofnięcie; konflikt nazw przy scalaniu i scalenie z przedrostkiem. Ani razu nie trzeba było wpisać polecenia ani JSON. **2026-12-26, na programie z pakietu RC:** cztery formularze „Obiekty silnika” (utworzenie teleportu, lista 7 obiektów, zmiana pola z polskimi literami, usunięcie, cofnięcie, odmowa złego numeru); zapisany plik sprawdzono osobno. Znalezione błędy (mylny komunikat po usunięciu, ucięta lista, ścieżka z repozytorium w polu świata) naprawiono. Dla każdego formularza porównano wysyłane parametry z API; tę zgodność pilnuje też test `PanelTools` w CI.

**Sprawdzone z działającą grą (Khorinis, 2026-12-25):** zrzut z bryłami i WayNetem, podgląd zakresu (4 obiekty obrysowane na klatce), przesunięcie ich o 60 jednostek, odświeżenie podglądu i cofnięcie. Raport różnic pokazał dokładnie te 4 obiekty, a po cofnięciu żadnej różnicy.

**Nie sprawdzono:** użyteczności z udziałem osoby, która nie zna programu.

## 1. Skąd biorą się liczby poleceń

Liczby w tym dokumencie pochodzą z kodu, a nie z pamięci. Są różne, bo mierzą różne zbiory:

| Zbiór | Liczba | Co zawiera |
|---|---|---|
| `api.ZENBRIDGE` (`src/app/zenbridge/api.py`) | 75 | publiczna specyfikacja API: polecenia z opisem i parametrami, w 7 grupach |
| `catalog.ENGINE` (`src/app/zenbridge/catalog.py`) | 27 | polecenia symulacji w działającym silniku Gothic II (czas, deszcz, PFX, kamera gracza, NPC, waypointy) |
| polecenia offline z `backends.offline_exposed()` | 101 | polecenia backendu offline (`zenbridge-offline.exe`) udostępnione przez API: odczyt, edycja, geometria, eksport |
| **`describe` (razem)** | **203** | suma trzech powyższych; tyle widzi zakładka Polecenia w GUI |

Poprzednio podawana liczba „201” była sumą sprzed dodania dwóch poleceń pośredniej intensywności deszczu (`engine_rain_hold`, `engine_rain_hold_off`). Liczba „75” nie jest błędna: to rozmiar publicznej specyfikacji, a nie liczba poleceń w GUI.

Zakładka **Polecenia** w GUI (`src/app/zenbridge/web/index.html`, funkcja `ensureCommands`) pobiera przez `describe` wszystkie grupy i buduje formularz z opisu parametrów. Dzięki temu każde z 203 poleceń jest dostępne z GUI, nawet bez osobnego ekranu.

## 2. Pokrycie: dedykowane ekrany a formularz ogólny

GUI ma pięć zakładek i pasek kamery: **Zmiany** (dziennik zmian świata), **Zasoby** (drzewo zasobów, podgląd w silniku), **Geometria** (warsztat geometrii, kompilacja, stan), **Polecenia** (formularz dla każdego polecenia API), **Efekty** (podgląd PFX).

Statyczne porównanie nazw wywoływanych w `index.html` (`call("…")`) z `api.ZENBRIDGE`:

- nazw wywoływanych bezpośrednio przez dedykowane ekrany: 44;
- polecenia z `api.ZENBRIDGE` bez dedykowanego wywołania: 39 z 75 (dostępne przez zakładkę Polecenia);
- wywoływane przez GUI, a nieobecne w `ZENBRIDGE`: `asset_info`, `asset_list`, `asset_mount_game`, `asset_mounts` (obsługiwane przez zasoby z katalogu offline) oraz `engine_pfx_preview`, `engine_pfx_preview_stop`, `engine_pfx_preview_state`, `engine_pfx_emitter` (katalog silnika).

Luki wg grup (polecenia bez dedykowanego ekranu, nadal dostępne w formularzu ogólnym):

| Grupa | Liczba bez ekranu | Polecenia |
|---|---|---|
| geometria | 17 | `geometry_add_box`, `geometry_add_faces`, `geometry_add_portal`, `geometry_discard`, `geometry_export_obj`, `geometry_faces`, `geometry_import_3ds`, `geometry_import_obj`, `geometry_move_vertices`, `geometry_remove`, `geometry_set_material`, `geometry_set_uv`, `geometry_transform` i pozostałe z tej grupy; `compile_cancel`, `compile_progress` |
| percepcja | 6 | `evaluate_placement`, `frame_view`, `measure_object`, `object_visibility`, `observe`, `project_points` |
| obiekty | 6 | `check_world_textures`, `container_set_items`, `copy_from_world`, `light_presets_export_engine`, `light_presets_import_engine`, `mover_key` |
| silnik (stan) | 4 | `engine_find`, `engine_live_find`, `engine_spawn_state`, `engine_waypoint` |
| sesja | 3 | `close_world`, `compare_with`, `new_world` |
| podgląd | 2 | `set_camera`, `set_resolution` |
| WayNet | 1 | `set_waypoint` |

Najważniejsza luka dla moddera to **geometria**: warsztat ma kompilację i stan, ale import i eksport 3DS/OBJ, dodawanie pudeł i portali oraz przekształcenia są dostępne tylko przez formularz ogólny. Ekran importu 3DS/OBJ dodano 2026-12-21; pozostałe operacje nadal są w formularzu ogólnym.

## 3. Porównanie z Spacerem II

Pełna lista funkcji Spacera II i ich statusów jest w [SPACER_PARITY_AUDIT.md](SPACER_PARITY_AUDIT.md) (143 pozycje, sekcje A–K). Dla części dotyczącej GUI obowiązuje to samo kryterium: funkcja liczy się jako pokryta, gdy da się ją wykonać z GUI (dedykowany ekran albo formularz ogólny) i gdy wynik jest sprawdzony w grze lub w przeglądarce.

Braki wskazane 2026-12-19 i ich stan:

- import 3DS z pliku (G-20 sprawdzone w grze przez API): **zrobione**, ekran sprawdzony w przeglądarce 2026-12-21,
- przeglądanie i wybór polecenia przez grupę z opisem (sekcja 4): **sprawdzone**,
- wizualne potwierdzenie cząsteczek PFX w zakładce Efekty (w GUI sprawdzono ustawienie pól): widok cząsteczek potwierdza `scenario_pfx_preview.py` (22/22), a nie sesja GUI.

Pozycje świadomie poza GUI (➖ w audycie Spacera II): ustawienia okien, dźwięk, filtry materiałów `.pml`, pliki pomocnicze `SpacerNet_Locations.txt`, `HideList.txt`, `WindObjects.txt`.

## 4. Praktyczne testy w przeglądarce

Status: **wykonane 2026-12-21** (dokończenie na końcu dokumentu); część 2026-12-20 (w przeglądarce wbudowanej, serwer lokalny na 127.0.0.1, świat NEWWORLD z kopii roboczej `sandbox/worlds`, bez zapisu na dysk). Silnik nie biegł równolegle z innym przebiegiem; wyniki poniżej.

Zakres testów:

1. Zakładka Polecenia: wybór każdej grupy, każde polecenie ma formularz z opisem parametrów; wykonanie 5 poleceń z różnych grup (odczyt, zapis, błąd parametru).
2. Zakładka Efekty: podgląd PFX z nadpisaniem pola, zatrzymanie z przywróceniem presetu, zrzut ekranu z widocznymi cząsteczkami.
3. Zakładka Zasoby: wyszukiwanie, podgląd modelu w silniku.
4. Zakładka Geometria: warsztat z bieżącego świata, stan, kompilacja `vertex`.
5. Zakładka Zmiany: dziennik po edycji i jego zawartość.

Wyniki (2026-12-20):

- **1. Polecenia: zrealizowane.** `status` (grupa session) zwraca świat, 23288 obiektów i 2959 punktów WayNet. `open_world` bez `path` zwraca czytelny błąd „brak wymaganego parametru: path”. `add_object` (grupa objects) w kopii roboczej: `vob:23289`, rewizja 2, status „niezapisane zmiany”. Zakładka wyboru grup działa dla wszystkich 14 grup.
- **5. Zmiany: zrealizowane.** Dziennik pokazuje oba polecenia z czasem, źródłem GUI, parametrami JSON i numerem rewizji (`open_world` rew. 1, `add_object` rew. 2).
- **2. Efekty: częściowo.** Podgląd świata wczytał się w silniku („silnik: działa”, 23230 obiektów powiązanych). Efekt `SNOW` z nadpisaniem `{"ppsValue": 400, "ppsIsLooping": 1}` został zastosowany (`visual_set: true`, `overrides: 2`). **Wizualnie cząsteczek nie stwierdzono**: kadr jest ciemny (scena nocna), a po `engine_set_time` 12:00 podgląd nadal jest ciemny. To ten sam problem, który jest otwarty w G-18 (`docs/SPACER_PARITY_MATRIX.md`). Zatrzymanie z przywróceniem presetu nie zostało jeszcze sprawdzone w GUI.
- **Uwaga o wejściu testowym:** wpisanie JSON w polu nadpisań przez narzędzie `form_input` dało tekst `[object Object]` (artefakt narzędzia testowego, nie aplikacji). Wpisanie tekstu klawiaturą do pola działa poprawnie.
- **3. Zasoby: częściowo, błąd GUI naprawiony.** Wyszukiwanie zwraca zasoby (`NW_HARBOUR_BARREL_01.MRM`); zaznaczenie pokazuje metadane JSON. Przycisk „Podgląd w silniku” był nieaktywny po uruchomieniu silnika, bo jego stan liczono tylko przy kliknięciu zasobu (przy stanie `none`). Naprawa: `refreshAssetButtons()` w `web/index.html` wywoływana przy każdym odświeżeniu stanu; w teście przycisk stał się aktywny bez ponownego kliknięcia zasobu. Render przechodzi (`Model NW_HARBOUR_BARREL_01.MRM: [79.84,110.78,79.84]`). Drugi błąd, kadrowanie: wcześniej `perception.preview_model` podnosiło model nad kamerę, a silnik rysuje tylko to, co leży w drzewie BSP, więc na zapisanym kadrze było samo niebo. **Naprawione:** model staje na powierzchni, w którą patrzy kamera (promień `raycast`), cofnięty o swój promień w stronę kamery; podnoszenie zostało jako rezerwa. Kadr `sandbox/zenbridge/screens/gui-asset.png` pokazuje beczkę przed kamerą na kamieniach (47376 px wyrenderowanych).
- **4. Geometria: częściowo.** „Stan” przed otwarciem warsztatu zwraca `no_geometry_workspace` z podpowiedzią `geometry_open` (zachowanie poprawne). „Warsztat z bieżącego świata” kończy się komunikatem „Warsztat otwarty.”. **Zmierzone 2026-12-20: 87 s** na NEWWORLD (460 413 ścian, 652 materiały, 154 sektory portali). Przyczyna: `geometry_open` eksportuje cały świat do OBJ przez silnik (`export_mesh_obj`) i parsuje go w Pythonie (`geometry.read_obj`); podział czasu między te dwa etapy nie został zmierzony. GUI pokazuje tylko „Otwieram warsztat geometrii…” bez postępu. Do rozstrzygnięcia: postęp albo krótsza ścieżka dla dużych światów. Kompilacja `vertex` z GUI nie była w tej serii uruchamiana; pokrywają ją `scenario_geometry` (126/127) i `scenario_compile_progress` (18/18).
- **Zamknięcie:** przycisk „Zakończ” w GUI zakończył serwer; proces zniknął, `Gothic.ini` przywrócony (kopia `.zenbridge-backup` usunięta), brak procesów silnika.
- **Aktualizacja efektów:** późniejszy test skryptowy `scenario_pfx_preview` (run `20261220-010535`, 22/22) potwierdził widoczne cząsteczki SNOW (6312 zmienionych pikseli względem linii bazowej), więc powyższa uwaga o braku widocznych cząsteczek dotyczy tylko kadru z GUI.

## Dokończenie audytu (2026-12-21)

Przeglądarka wbudowana, serwer lokalny, świat NEWWORLD z kopii roboczej i nowe światy testowe, silnik uruchomiony na kopii testowej. Zakres: zakładki Spawn, Geometria, Efekty, Zasoby, Zmiany, dodawanie obiektu, cofnij/ponów, zapis, zakończenie.

- **Spawn: zrealizowane.** Nowa grupa, dodanie funkcji `STARTUP_NEWWORLD` i `STARTUP_NEWWORLD_PART_XARDAS_01`, „Wczytaj skrypty z kopii gry” (8 plików), „Zbierz spawn grupy”: 1096 NPC, 133 przedmioty, 639 punktów (część wywołań podwójna, bo `STARTUP_NEWWORLD` sama woła `PART_XARDAS_01`). Usunięcie grupy działa.
- **Geometria: zrealizowane.** „Warsztat z bieżącego świata” na NEWWORLD: 46 s (było 87 s); podział: eksport siatki 21,5 s, odczyt OBJ 24 s. Nakładka pokazuje etap i czas. Pusty warsztat, import `.3ds` (12 ścian), odrzucenie ujemnej skali, kompilacja `vertex` pięciu brył w 134 s (66 s siatka, 67 s oświetlenie, w obu etapach start gry), podgląd i zapis z weryfikacją.
- **Efekty: zrealizowane.** `FIRE` z nadpisaniem pól: preset w silniku zmieniony na czas podglądu, po „Zatrzymaj podgląd” identyczny jak przed. Liczba cząsteczek w jedynym odczycie była 0, więc emisję potwierdza `scenario_pfx_preview.py`, a nie ta sesja GUI.
- **Zasoby: zrealizowane.** Wyszukiwanie, metadane, podgląd modelu w silniku.
- **Obiekty: zrealizowane.** Dodanie, cofnięcie, ponowienie (0/1 obiekt), zapis z weryfikacją, „Zakończ”.

Znalezione i naprawione:

1. **Świat z jednym liściem BSP** (jedna prosta bryła, 12 ścian): kompilacja z oświetleniem wywracała silnik przy wczytaniu (c0000005, 0x0052DFF0) i kończyła się błędem dopiero po 236 s. Teraz odmowa `geometry_too_simple` przed oświetleniem, świat bez zmian (test `SingleLeafWorld`). Pięć brył (24 węzły) kompiluje się poprawnie.
2. **Pierwszy zrzut małego świata pokazywał menu gry**, choć stan podglądu był „aktualny”: silnik nie zdążył narysować klatki po ukryciu menu. Dodana chwila oczekiwania po pierwszym wczytaniu; po poprawce kadr pokazuje świat.
3. Pola wielowierszowe i paski przewijania były białe na ciemnym tle: poprawione style.
