# Znane ograniczenia

Stan: 2026-12-22, kandydat RC 1.0 na gałęzi roboczej (Public Beta na `main` nie zawiera jeszcze geometrii). Obszary funkcjonalne porównane ze Spacerem II: [SPACER_PARITY_MATRIX.md](SPACER_PARITY_MATRIX.md). Starsze ustalenia: [CHANGELOG.md](../CHANGELOG.md) i historia Git.

## Zapis światów

- **Zapis jest eksperymentalny.** `save_world` tworzy nowy plik i weryfikuje go ponownym odczytem. W grze sprawdzono cykl edycja–zapis–ponowne otwarcie na trzech oryginalnych światach; nie sprawdzono wszystkich klas VObów, światów z modów ani długich sesji.
- Zapis nie jest zgodny z oryginałem bajt w bajt.
- **Obiekty klas nieznanych ZenKit** są przy zapisie BIN_SAFE przenoszone bajt w bajt razem z potomkami, także po dodaniu i usunięciu innych obiektów, ale nie da się ich edytować. Zapis jest odrzucany (`unknown_classes_would_be_lost`), gdy nie da się ich zachować: w formacie ASCII i BINARY, bez pliku źródłowego albo po usunięciu obiektu nadrzędnego. `allow_class_loss=true` to świadoma zgoda na ich utratę. Nieznane pole wewnątrz obiektu, którego ZenKit nie zgłasza, nie jest wykrywane.
- Komunikaty ERROR ZenKit z wczytania świata są zbierane (`reader_errors`), ale same nie blokują zapisu; błędy odczytu MSH odrzucają plik.
- `save_world` zeruje historię `undo`. Jeden otwarty świat naraz.

## Geometria i kompilacja

- Kompilacja wymaga Gothic II z wtyczką. Sprawdzona w grze na wszystkich trzech oryginalnych światach Nocy Kruka: OLDWORLD (87 tys. ścian, 38 sektorów), ADDONWORLD (316 tys. poligonów, 74 sektory) i NEWWORLD (461 tys. poligonów, 154 sektory), oraz na małych światach testowych. Na słabym komputerze (dwa rdzenie 1,65 GHz, 3,8 GB RAM) kompilacja BSP NEWWORLD trwa ok. 40–50 minut, a całość z oświetleniem ok. godziny; ADDONWORLD ok. 30 minut. Limit czasu polecenia trzeba dobrać do świata (`timeout`).
- Zapis świata po przeliczeniu oświetlenia bywa w silniku bardzo wolny. W regresji 2026-12-23 zapis NEWWORLD trwał 79 minut zamiast kilku i skończył się poprawnym plikiem; w następnej, 2026-12-24, cała kompilacja NEWWORLD z oświetleniem i zapisem trwała 54 minuty; w trzech wcześniejszych przebiegach z 21 i 22 grudnia cały etap oświetlenia zajął 6–12 minut. **Zmierzone:** gra zajmowała cały rdzeń w wyszukiwaniu w tablicy skrótów silnika (`zCSparseArray::Find`), w której łańcuchy przeszukiwania miały dziesiątki tysięcy pól, a plik miał do końca 101 bajtów. 24 grudnia raz tak samo wolny był zwykły zapis NEWWORLD przez grę, bez liczenia światła (ponad 10 minut zamiast 1–3); `save_world` programu nie używa gry, więc go to nie dotyczy. **Hipoteza:** zależy to od adresów obiektów w pamięci, więc jest losowe. Nie jest to zawieszenie: poczekaj albo przerwij przez `compile_cancel`; świat w sesji się nie zmienia. GUI daje na etap 3 godziny. Przez API podaj duży `timeout` (domyślne 900 s to dla NEWWORLD za mało); po jego przekroczeniu program raz ponawia oświetlenie, a potem zgłasza `compile_failed`.
- Kompilator odrzuca zdegenerowane poligony (trzy wierzchołki na jednej prostej). Materiał złożony wyłącznie z takich poligonów znika z listy materiałów po kompilacji (NEWWORLD: dwa materiały sektorowe po jednym trójkącie). Pozostałe materiały, w tym nazwane pełną ścieżką z dysku twórców (do 255 znaków), zostają.
- Przeliczone oświetlenie (`lighting`: `low`/`medium`/`high`) nie odtwarza oryginalnych lightmap piksel w piksel: w ADDONWORLD teren po rekompilacji jest jaśniejszy niż w oryginale (hipoteza: oryginał liczony w wyższej jakości; nieporównywane z `medium` i `high` na tym świecie).
- `compile_geometry` kompiluje **całą** siatkę świata od nowa. Wygląd niezmienionych miejsc się zachowuje, ale podział poligonów, drzewo BSP i lightmapy są nowe, a oświetlenie jest liczone ponownie w wybranej jakości. OLDWORLD: około 3 minut.
- `compile_lighting` z `region` (G-10, potwierdzone w grze 2026-12-20) zachowuje oświetlenie poza regionem i daje wnętrze zgodne z pełną kompilacją w granicach szumu silnika, ale **nie skraca czasu**: silnik przelicza cały świat, a region ogranicza użyte światła i chroni wynik poza pudłem. Wielokąt przecinający granicę liczy się jako wewnątrz (po bbox). W trybie `vertex` kolory wierzchołków nie zależą od koloru, położenia ani zasięgu świateł (dom, dom z `disable_lightmap`, OLDWORLD), więc czułość wnętrza sprawdzono bodźcem „przeliczenie względem oryginału” na OLDWORLD. Wierzchołek wspólny dla wnętrza i zewnętrza regionu ma jedno oświetlenie (silnik scala cechy przy każdym zapisie: normalne z iloczynem > 0,7, UV w granicy 0,03, bez porównania koloru), więc rogi poza regionem związane w ten sposób z wnętrzem (ok. 0,02% rogów OLDWORLD) dostają wartość wybraną przez silnik, a nie stary kolor. Sam zapis nietkniętego świata przez silnik zmienia kilkadziesiąt rogów z tego samego powodu.
- **Granica regionu może być widoczna (pomiar w grze 2026-12-22, `scripts/app/diag_region_boundary.py`, OLDWORLD, tryby `vertex` i `low`, te same kolory rogów w obu).** Zmierzono dwa celowo niekorzystne pudła. W pudle jest światło przeliczone, poza nim oryginalne, więc na jednej powierzchni może powstać krawędź:
  - Pudło przecinające skupisko zmian: w oryginale i po pełnym przeliczeniu kontrast na szwie wynosi 0 we wszystkich 355 parach rogów. Po przeliczeniu regionu 60 par różni się o więcej niż 8 poziomów (z 255), 6 o więcej niż 24, najwięcej o 65. Na zrzutach widać jaśniejszą plamę z wyraźną krawędzią.
  - Pudło z gęstym skupiskiem zmian (1823 pary): największy kontrast rośnie z 56 do 121; powyżej 24 poziomów są 524 pary, a po pełnym przeliczeniu 484. W części ujęć przejście jest niewidoczne.
  - Rogi poza pudłem, które dzielą cechę z wnętrzem: 50 i 47 z 469 894. Kolor zmieniło 31 i 24 z nich, o więcej niż 24 poziomy 13 i 11, najwięcej o 121. Żaden inny róg poza pudłem się nie zmienił.
  - **Zalecenie:** region służy do podglądu i prób. Granice prowadź po ścianach i krawędziach brył, a świat do wydania przelicz w całości. Pomiar obejmuje jeden świat i dwa pudła; nie mówi, jak często krawędź pojawia się w innych miejscach.
- Trwałość wyniku `compile_lighting` z `region` po `save_world` i ponownym otwarciu z dysku (bez pełnej kompilacji pomiędzy) jest potwierdzona w grze na domu i siatce płytek (P2, CHANGELOG 2026-12-21). Ocena współdzielenia cech jest możliwa tylko w tej samej postaci: stan w procesie gry ma więcej cech niż świat zapisany, bo silnik scala je przy zapisie.
- `oCNpc` w świecie ZEN: silnik przechowuje tylko instancję skryptu (`npc_instance`) i pola VOba; statystyki, wygląd, ekwipunek i rutynę ustawia skrypt przy wczytaniu, a nazwa obiektu w grze staje się nazwą instancji. Dlatego pozostałe pola `oCNpc` nie dają się ustawić w świecie (`field_not_saved_in_world`). ZenBridge nie sprawdza sam, czy instancja istnieje w `GOTHIC.DAT`; wskazuje to `check_world_scripts`. Zachowanie NPC w dłuższej rozgrywce nie było sprawdzane.
- Świat, którego drzewo BSP ma jeden liść (np. jedna prosta bryła), nie da się wczytać w Gothicu (naruszenie dostępu 0x0052DFF0); `compile_geometry` odmawia z błędem `geometry_too_simple`.
- Reguła `STATIC_LIGHT_NO_PORTAL` (F05) ocenia liść BSP w pozycji światła, a silnik (`zCVob::GetSectorNameVobIsIn`) pierwszy liść z listy liści obiektu, do których sięga zasięg światła. Dla wszystkich 2750 świateł statycznych NEWWORLD wynik jest identyczny (13 poza sektorem, potwierdzone w grze, także po zapisie i otwarciu z dysku); na małych światach silnik bywa „surowszy”: światło wewnątrz sektora, którego zasięg sięga innych liści, silnik może zgłosić jako bez sektora, a reguła nie (zmierzone na domu outdoor: 2 światła, każda taka rozbieżność jest klasyfikowana przez `diag_light_sectors.py`). Sektory bez nazwy (tryb indoor) silnik nie traktuje jako sektorów, więc reguła ich nie liczy (dom indoor: 3/3 zgłoszone, jak w silniku).
- `script_patch_dat` zmienia liczby i teksty przypisane w konstruktorze instancji (np. efekt `C_PARTICLEFX`, przedmiot) i zapisuje nowy plik `.DAT`; odmawia pól nieprzypisanych w konstruktorze, instancji dziedziczących po prototypie i stałych używanych także gdzie indziej. Nie jest kompilatorem Daedalus: nowych pól, funkcji ani obliczeń nie dodaje. Pole kopiowane z innego (`description = name`) zmienia się razem z nim i jest wykazane w `side_effects`. Silnik czyta zmienione wartości efektu po podmianie `PARTICLEFX.DAT` (`scenario_pfx_dat.py`, 12/12 w grze); innych plików `.DAT` w grze nie sprawdzano.
- Warsztat geometrii pracuje na wypukłych ścianach odtworzonych z siatki. Poziomy LOD siatki nie wchodzą do warsztatu.
- Sektor powstaje tylko wtedy, gdy ściany pomieszczenia łączą się krawędziami z portalem. Nieutworzony sektor jest zgłaszany jako `sector_not_created`; program nie naprawia szczelin innych niż T-złącza.
- Semantykę `PN:` i `PI:` ustalono po wyniku kompilatora (oba tworzą sektor; flaga portalu 3 i 1). W oryginalnych światach NK te prefiksy nie występują, więc nie ma wzorca do porównania obrazu.
- `GHOSTOCCLUDER` sprawdzono w renderingu gry: płyta jest niewidzialna, a bryła za nią nie jest rysowana. Ile geometrii wycinają same portale między sektorami, nie mierzono.
- `set_material`, `set_polygon_material`, `set_polygon_uv` i `transform_uv` zmieniają materiały i UV skompilowanej siatki; podgląd i zapis w formacie `binsafe` działają bez dodatkowej zgody (`scenario_mesh_edits.py`, OLDWORLD i NEWWORLD w grze). Zapis zmienionej siatki w `ascii` i `binary` jest odmawiany (`mesh_reserialization_blocked`). Zmiana nazwy na materiał portalu, sektora albo `GHOSTOCCLUDER` (lub z niego) jest odmawiana (`structural_material`), bo wymaga nowego drzewa BSP: robi to warsztat i `compile_geometry`. Te polecenia nie przeliczają oświetlenia. Otwarty wcześniej warsztat geometrii staje się po nich nieaktualny.
- Przy kompilacji można nadać materiałowi: kolizję, lightmapy, `dont_collapse`, occluder, `ignore_sun`, kąt wygładzania i FPS animacji tekstury (w grze sprawdzone: kolizja, `dont_collapse`, kąt wygładzania, FPS). Koloru materiału nie da się ustawić: silnik liczy go z tekstury.
- Brakujące źródła `.3DS` obiektów `zCVobLevelCompo` są raportowane (`level_compo_sources`) i nie blokują pracy; kontrola zasobów nie mówi nic o możliwości ponownej kompilacji.

## Podgląd 3D i percepcja

- Wymaga Windows, osobnej kopii Gothic II Noc Kruka z Union i samodzielnie zbudowanej wtyczki. Instalator pakietu (`Install-ZenBridge.ps1`) tworzy kopię gry do podglądu i konfigurację; nie dołącza gry ani Union.
- `-Recreate` instalatora odtwarza tylko kopię gry niezmienioną od instalacji; po użyciu podglądu odmawia i trzeba podać nowy katalog. To celowe zabezpieczenie danych ([INSTALLER_SAFETY.md](INSTALLER_SAFETY.md)).
- Podgląd nie ma przełącznika mgły, który miał Spacer II (menu Renderer, Fogging). Nie wpływa to na zapisany świat ([SPACER2_MENU.md](SPACER2_MENU.md)).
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

- Silnik koryguje waypoint nad podłożem do podłoże + 50 (zmierzone na płaskim podłożu; reguła dla nachylonych powierzchni nie jest opisana).
- **Pola, których silnik nie oddaje tak, jak są zapisane** (`scenario_engine_fields.py`, 386 pól w 40 klasach, 383 zgodne w grze):
  - `preset_name` (wspólne): silnik odrzuca je przy wczytaniu; to opis dla edytora, bez wpływu na grę.
  - `zCCSCamera.ease_last`: silnik zeruje je zaraz po wczytaniu świata, więc nie działa.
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
