# Znane ograniczenia

[English version](KNOWN_LIMITATIONS.en.md)

Stan: 2026-12-27, wersja 1.0.0-rc.1 (kandydat, nie wydanie stabilne). Test RC1 na modzie GO3 z 2026-12-29 wykrył blokadę zapisu; naprawa jest w linii 1.0, a powtórzenie na oryginalnym GO3 przed nami: [RC1_GO3_REPORT.md](RC1_GO3_REPORT.md). Obszary funkcjonalne porównane ze Spacerem II: [SPACER_PARITY_MATRIX.md](SPACER_PARITY_MATRIX.md). Starsze ustalenia: [CHANGELOG.md](../CHANGELOG.md) i historia Git.

## Zapis światów

- **Zapis jest eksperymentalny.** `save_world` tworzy nowy plik i weryfikuje go ponownym odczytem. W grze sprawdzono cykl edycja–zapis–ponowne otwarcie na trzech oryginalnych światach; nie sprawdzono wszystkich klas VObów, światów z modów ani długich sesji.
- Zapis nie jest zgodny z oryginałem bajt w bajt.
- **Światy powyżej około 65 tysięcy obiektów** (np. Archolos) zapisują się tylko w ASCII. BIN_SAFE nie mieści tylu nazw pól, więc zapis kończy się błędem `format_limit`.
- **Obiekty klas nieznanych ZenKit** są przy zapisie BIN_SAFE przenoszone bajt w bajt razem z potomkami, także po dodaniu i usunięciu innych obiektów. Drugi, niezależny czytnik sprawdza to przy każdym zapisie. Można je przeglądać, zmieniać i usuwać (`unknown_objects`, `set_unknown_field`, `remove_unknown_object`). Klasy, które zna sam silnik, tworzy `add_engine_object`: tylko w świecie otwartym z pliku BIN_SAFE, a obiekt nadrzędny musi już być w tym pliku. Zwykłe polecenia edycji (`move_object`, `find_objects`) takich obiektów nie obejmują. Klas dodanych przez wtyczkę moda nie da się utworzyć, bo ich definicji nie ma w grze. Nie są też tworzone `oCVisualFX` i `oCVisFX_MultiTarget`: silnik nie zapisuje w nich nazwy efektu. Zapis jest odrzucany (`unknown_classes_would_be_lost`), gdy nie da się ich zachować: w formacie ASCII i BINARY, bez pliku źródłowego albo po usunięciu obiektu nadrzędnego. `allow_class_loss=true` to świadoma zgoda na ich utratę i nie obejmuje innych strat.
- **Świat odczytany ze stratami nie da się zapisać, obejrzeć ani skompilować**, dopóki nie zaakceptujesz dokładnej listy strat (`source_integrity`, `accept_source_losses`). Wykrywane są błędy i ostrzeżenia parsera oraz, w ASCII i BIN_SAFE, każde pole, którego nazwa, typ, kolejność lub wartość zmieniłaby się po zapisie. Format BINARY nie zawiera nazw pól, więc tam widać tylko niezgodny rozmiar obiektu, a nie pole o innej nazwie.
- Jeden otwarty świat naraz. Historia `undo` przeżywa zapis, awarię backendu i zabicie programu (`recover_session`), ale nie świadome zamknięcie świata. Do odzyskania jest tylko ostatnia przerwana sesja.

## Geometria i kompilacja

- Kompilacja wymaga Gothic II z wtyczką. Sprawdzona w grze na wszystkich trzech oryginalnych światach Nocy Kruka: OLDWORLD (87 tys. ścian, 38 sektorów), ADDONWORLD (316 tys. poligonów, 74 sektory) i NEWWORLD (461 tys. poligonów, 154 sektory), oraz na małych światach testowych. Na słabym komputerze (dwa rdzenie 1,65 GHz, 3,8 GB RAM) kompilacja BSP NEWWORLD trwa ok. 40–50 minut, a całość z oświetleniem ok. godziny; ADDONWORLD ok. 30 minut. Limit czasu polecenia trzeba dobrać do świata (`timeout`).
- Zapis świata po przeliczeniu oświetlenia bywa w silniku bardzo wolny. W regresji 2026-12-23 zapis NEWWORLD trwał 79 minut zamiast kilku i skończył się poprawnym plikiem; w następnej, 2026-12-24, cała kompilacja NEWWORLD z oświetleniem i zapisem trwała 54 minuty; w trzech wcześniejszych przebiegach z 21 i 22 grudnia cały etap oświetlenia zajął 6–12 minut. **Zmierzone:** gra zajmowała cały rdzeń w wyszukiwaniu w tablicy skrótów silnika (`zCSparseArray::Find`), w której łańcuchy przeszukiwania miały dziesiątki tysięcy pól, a plik miał do końca 101 bajtów. 24 grudnia raz tak samo wolny był zwykły zapis NEWWORLD przez grę, bez liczenia światła (ponad 10 minut zamiast 1–3); `save_world` programu nie używa gry, więc go to nie dotyczy. **Hipoteza:** zależy to od adresów obiektów w pamięci, więc jest losowe. Nie jest to zawieszenie: poczekaj albo przerwij przez `compile_cancel`; świat w sesji się nie zmienia. Domyślny limit etapu rośnie z wielkością świata (co najmniej 15 minut, dla NEWWORLD ok. 3 h 50 min); po jego przekroczeniu jest błąd `compile_timeout`, bez ponawiania.
- Kompilator odrzuca zdegenerowane poligony (trzy wierzchołki na jednej prostej). Materiał złożony wyłącznie z takich poligonów znika z listy materiałów po kompilacji (NEWWORLD: dwa materiały sektorowe po jednym trójkącie). Pozostałe materiały, w tym nazwane pełną ścieżką z dysku twórców (do 255 znaków), zostają.
- Przeliczone oświetlenie (`lighting`: `low`/`medium`/`high`) nie odtwarza oryginalnych lightmap piksel w piksel: w ADDONWORLD teren po rekompilacji jest jaśniejszy niż w oryginale (hipoteza: oryginał liczony w wyższej jakości; nieporównywane z `medium` i `high` na tym świecie).
- `compile_geometry` kompiluje **całą** siatkę świata od nowa. Wygląd niezmienionych miejsc się zachowuje, ale podział poligonów, drzewo BSP i lightmapy są nowe, a oświetlenie jest liczone ponownie w wybranej jakości. OLDWORLD: około 3 minut.
- **`compile_lighting` z `region` daje wynik roboczy.** W regionie jest nowe światło, takie samo jak po pełnym przeliczeniu (0 z 347 map odbiega o więcej niż przesunięcie o jeden teksel), a poza pasem przejściowym (`feather`, domyślnie 400 jednostek) wszystko zostaje bez zmian. Na granicy nie ma szwu: w celowo niekorzystnym miejscu OLDWORLD różnica na 170 krawędziach map świateł i 2303 parach rogów wynosi 0, a bez pasa sięgała 128 poziomów z 255 (`scripts/app/scenario_region_seam.py`, 29/29 w grze). Ograniczenia:
  - Światło poza regionem pochodzi sprzed zmian. Dlatego zapis oznacza taki świat jako roboczy (`lighting.final=false`), a `save_world final=true` i `mod_build` odmawiają (`light_not_final`), dopóki nie przeliczysz całego świata. Oznaczenie jest w pliku `.light.json` obok zapisu; bez niego program o nim nie wie.
  - Nie jest szybsza, bo silnik i tak przelicza cały świat (OLDWORLD, jeden przebieg: region 29–33 s, całość 24–26 s).
  - W pasie światło jest mieszaniną starego i nowego. Z `feather=0` granica jest ostra i może być widoczna.
  - Sam zapis nietkniętego świata przez silnik zmienia kilkadziesiąt rogów z ok. 470 tysięcy, bo scala równoważne cechy wierzchołków.
- Trwałość wyniku `compile_lighting` z `region` po `save_world` i ponownym otwarciu z dysku (bez pełnej kompilacji pomiędzy) jest potwierdzona w grze na domu i siatce płytek (P2, CHANGELOG 2026-12-21). Ocena współdzielenia cech jest możliwa tylko w tej samej postaci: stan w procesie gry ma więcej cech niż świat zapisany, bo silnik scala je przy zapisie.
- `oCNpc` w świecie ZEN: silnik przechowuje tylko instancję skryptu (`npc_instance`) i pola VOba; statystyki, wygląd, ekwipunek i rutynę ustawia skrypt przy wczytaniu, a nazwa obiektu w grze staje się nazwą instancji. Dlatego pozostałe pola `oCNpc` nie dają się ustawić w świecie (`field_not_saved_in_world`). ZenBridge nie sprawdza sam, czy instancja istnieje w `GOTHIC.DAT`; wskazuje to `check_world_scripts`. Zachowanie NPC w dłuższej rozgrywce nie było sprawdzane.
- Świat, którego drzewo BSP ma jeden liść (np. jedna prosta bryła), nie da się wczytać w Gothicu (naruszenie dostępu 0x0052DFF0); `compile_geometry` odmawia z błędem `geometry_too_simple`.
- Reguła `STATIC_LIGHT_NO_PORTAL` (F05) ocenia liść BSP w pozycji światła, a silnik (`zCVob::GetSectorNameVobIsIn`) pierwszy liść z listy liści obiektu, do których sięga zasięg światła. Dla wszystkich 2750 świateł statycznych NEWWORLD wynik jest identyczny (13 poza sektorem, potwierdzone w grze, także po zapisie i otwarciu z dysku); na małych światach silnik bywa „surowszy”: światło wewnątrz sektora, którego zasięg sięga innych liści, silnik może zgłosić jako bez sektora, a reguła nie (zmierzone na domu outdoor: 2 światła, każda taka rozbieżność jest klasyfikowana przez `diag_light_sectors.py`). Sektory bez nazwy (tryb indoor) silnik nie traktuje jako sektorów, więc reguła ich nie liczy (dom indoor: 3/3 zgłoszone, jak w silniku).
- `script_patch_dat` zmienia liczby i teksty przypisane w konstruktorze instancji (np. efekt `C_PARTICLEFX`, przedmiot) i zapisuje nowy plik `.DAT`. W istniejącej instancji odmawia pól nieprzypisanych w konstruktorze, dziedziczenia po prototypie i stałych używanych także gdzie indziej. Z `new_instance` tworzy nową instancję z kompletem pól, wzorowaną na innej. Nie jest kompilatorem Daedalus: funkcji ani obliczeń nie dodaje i nie tworzy pliku `.d`. Pole kopiowane z innego (`description = name`) zmienia się razem z nim i jest wykazane w `side_effects`. W grze sprawdzono tylko `PARTICLEFX.DAT` (`scenario_pfx_dat.py`, 16/16).
- Warsztat geometrii pracuje na wypukłych ścianach odtworzonych z siatki. Poziomy LOD siatki nie wchodzą do warsztatu.
- Sektor powstaje tylko wtedy, gdy ściany pomieszczenia łączą się krawędziami z portalem. Nieutworzony sektor jest zgłaszany jako `sector_not_created`; program nie naprawia szczelin innych niż T-złącza.
- Semantykę `PN:` i `PI:` ustalono po wyniku kompilatora (oba tworzą sektor; flaga portalu 3 i 1). W oryginalnych światach NK te prefiksy nie występują, więc nie ma wzorca do porównania obrazu.
- `GHOSTOCCLUDER` sprawdzono w renderingu gry: płyta jest niewidzialna, a bryła za nią nie jest rysowana. Ile geometrii wycinają same portale między sektorami, nie mierzono.
- `set_material`, `set_polygon_material`, `set_polygon_uv` i `transform_uv` zmieniają materiały i UV skompilowanej siatki; podgląd i zapis w formacie `binsafe` działają bez dodatkowej zgody (`scenario_mesh_edits.py`, OLDWORLD i NEWWORLD w grze). Zapis zmienionej siatki w `ascii` i `binary` jest odmawiany (`mesh_reserialization_blocked`). Zmiana nazwy na materiał portalu, sektora albo `GHOSTOCCLUDER` (lub z niego) jest odmawiana (`structural_material`), bo wymaga nowego drzewa BSP: robi to warsztat i `compile_geometry`. Te polecenia nie przeliczają oświetlenia. Otwarty wcześniej warsztat geometrii staje się po nich nieaktualny.
- Przy kompilacji można nadać materiałowi wszystkie jego właściwości. Silnik zapisuje je po kompilacji bez zmian, ale wyglądu na obrazie (np. fal i odbić) nie oceniano. Kolor działa tylko dla materiału bez tekstury: materiałowi z teksturą silnik zawsze liczy go z obrazu.
- Zmiana materiału jest pokazywana w podglądzie tak, jak zapisano ją w świecie. Gothic wczytuje jednak przed światem siatki efektów i jeśli ich materiał ma tę samą nazwę co materiał świata, w zwykłej grze użyje ich wersji. Tak jest z kilkoma nazwami (np. `NW_MONASTERY_WALL_82` w NEWWORLD); wynika to z kodu silnika, nie sprawdzono tego w zwykłej grze.
- Pamięć podglądu przy podmianie światów jest stała. Zmierzone w grze: 100 podmian OLDWORLD i NEWWORLD, zmiana +0,08 i −0,18 MB na wczytanie (`scripts/app/scenario_world_reloads.py`). Wcześniejszy wzrost, ok. 28 MB na parę światów, to dwa wycieki samego silnika; wtyczka zwalnia te dane po każdym wczytaniu. Gdyby pamięć gry mimo to przekroczyła 1200 MB, program sam uruchamia grę ponownie przed następnym wczytaniem; świat w sesji się nie zmienia.
- Brakujące źródła `.3DS` obiektów `zCVobLevelCompo` są raportowane (`level_compo_sources`) i nie blokują pracy; kontrola zasobów nie mówi nic o możliwości ponownej kompilacji.

## Podgląd 3D i percepcja

- Wymaga Windows, osobnej kopii Gothic II Noc Kruka z Union i wtyczki (jest w pakiecie; z repozytorium buduje się ją samodzielnie). Instalator pakietu (`Install-ZenBridge.ps1`) tworzy kopię gry do podglądu i konfigurację; nie dołącza gry ani Union.
- `-Recreate` instalatora odtwarza tylko kopię gry niezmienioną od instalacji; po użyciu podglądu odmawia i trzeba podać nowy katalog. To celowe zabezpieczenie danych ([INSTALLER_SAFETY.md](INSTALLER_SAFETY.md)).
- `engine_fog` i `engine_vegetation` zmieniają tylko podgląd. Mgłę świata ustawiają strefy `zCZoneZFog`.
- Na niebie zdarzają się krótkie błyski, więc pojedynczy zrzut bywa jaśniejszy albo czerwony. Powtórz zrzut po sekundzie.
- Kopia gry musi leżeć w ścieżce z samymi znakami ASCII i bez tyldy: Union odmawia startu gry („Union Fatal”). Instalator sprawdza to przed kopiowaniem, a program zwraca `game_path_unsupported`. Sam pakiet ZenBridge może leżeć w ścieżce z polskimi znakami.
- Silnik musi mieć zwykłe, niezminimalizowane okno; program uruchamia go z `-zwindow`.
- Bez przeładowania świata synchronizują się tylko przesunięcia, obroty, usunięcia i dodanie prostego `zCVob` (poleceniami z grupy `objects`). WayNet, właściwości, operacje złożone i symulacja wymagają pełnego wczytania (Khorinis: ok. 22 s).
- Identyfikatory wiążą się z obiektami w silniku przez dopasowanie klasy, nazwy i pozycji. Na Khorinis 59 z 23 288 obiektów nie ma jednoznacznego odpowiednika (3 niejednoznaczne, 56 bez dopasowania); `pick` nie zwraca dla nich identyfikatora.
- `observe` próbkuje kadr siatką promieni, więc bardzo małe albo ażurowe obiekty mogą w nim nie wystąpić.
- `object_visibility` porównuje dwie klatki silnika. Animowane tło (woda, liście, ogień) jest maskowane, więc obiekt widoczny wyłącznie na takim tle może zostać oceniony jako zasłonięty.
- `evaluate_placement` liczy kolizje na bryłach otaczających, nie na trójkątach.
- `preview_model` renderuje model w oświetleniu i na tle bieżącego świata; wymaga wczytanego podglądu.
- `set_resolution` uruchamia grę ponownie.
- Po świecie bez stref mgły silnik może rysować jego mgłę w następnym świecie wczytanym do tej samej gry.

## Dane i silnik

- **Dotyk triggera** działa w grze tylko przy `cd_dynamic=true` i tylko wtedy, gdy postać się porusza. `trigger_volume` włącza kolizję, a `trigger_test` mówi, dlaczego trigger nie zareaguje.
- Przesunięcie movera przesuwa też jego klucze. Żeby nagrać kolejny klucz, przesuń go z `keep_keyframes=true`.
- Silnik koryguje waypoint nad podłożem do podłoże + 50 (zmierzone na płaskim podłożu; reguła dla nachylonych powierzchni nie jest opisana).
- **Pola, których silnik nie oddaje tak, jak są zapisane** (`scenario_engine_fields.py`, 386 pól w 40 klasach, 383 zgodne w grze):
  - `preset_name` (wspólne): silnik odrzuca je przy wczytaniu; to opis dla edytora, bez wpływu na grę.
  - `zCCSCamera.ease_last`: silnik zeruje je zaraz po wczytaniu świata, więc nie działa.
  - `zCVobLight.on`: silnik wczytuje wartość, ale światło dynamiczne z pliku świeci także przy `on=false`.
  - `zCVobLight.range_animation_scale`: silnik wczytuje tylko pierwszą wartość listy, więc zasięg światła się nie zmienia. Lista kolorów działa w całości.
- Podłoże (`suggest_waypoints`, `navigation_analysis`, `scatter_objects`, `populate_region`, `place_on_ground`, `placement_check`, diagnoza `check_ground`) to najbliższa powierzchnia materiału z kolizją. Liście i trawa bez kolizji są pomijane. `raycast` nadal zwraca każdą powierzchnię.
- Strefa mgły, strefa dalekiej płaszczyzny, kontroler cząsteczek i kontroler moverów nie mają deklaracji w nagłówkach Gothic API: część ich stanu nie jest odczytywana z gry.
- `generate_model` i `import_obj_model` tworzą `.MSH`, a nie `.MRM`. Gra czyta `.MSH` w efektach cząsteczkowych (`shpMesh_S`; sprawdzone z pliku luzem i z archiwum `asset_create_archive`, `scenario_generated_assets.py`). Zwykły obiekt świata potrzebuje `.MRM`, więc z samym `.MSH` jest pusty; tak samo zachowuje się oryginalny `.MSH` gry pod nową nazwą. Bryłę z OBJ lub 3DS można dodać do świata przez warsztat geometrii.
- Po otwarciu NEWWORLD backend offline zajmuje ok. 200–260 MB, przy zapisie ok. 330–350 MB. Obiekty usunięte w zatwierdzonej edycji pozostają w pamięci do zamknięcia sesji.

## Projekt

- Scenariusze w grze nie działają w CI (wymagają Gothic II); uruchamia się je lokalnie.
- Instrukcja podglądu 3D nie przeszła jeszcze niezależnego testu na czystym komputerze.
- Opisy poleceń w `describe` i komunikaty błędów są po polsku.
- Program i wtyczka wymagają bibliotek Microsoft Visual C++ 2015-2022 w wersjach x64 i x86. Paczka ich nie zawiera; instalator i `zenbridge.cmd` sprawdzają ich obecność.
- Kod własny projektu jest objęty MIT; komponenty i zasoby stron trzecich zachowują własne licencje ([THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)).
