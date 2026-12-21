# Znane ograniczenia

[English version](KNOWN_LIMITATIONS.en.md)

Stan: 2026-12-16, Public Beta (rewizja `1f65fc1`). Obszary funkcjonalne porównane ze Spacerem II: [SPACER_PARITY_MATRIX.md](SPACER_PARITY_MATRIX.md). Starsze ustalenia: [CHANGELOG.md](../CHANGELOG.md) i historia Git.

## Zapis światów

- **Zapis jest eksperymentalny.** `save_world` tworzy nowy plik i weryfikuje go ponownym odczytem. W grze sprawdzono cykl edycja–zapis–ponowne otwarcie na trzech oryginalnych światach; nie sprawdzono wszystkich klas VObów, światów z modów ani długich sesji.
- Zapis nie jest zgodny z oryginałem bajt w bajt.
- **Świat z klasami nieznanymi ZenKit nie zostanie zapisany** (`unknown_classes_would_be_lost`): program odmawia, ale nie umie tych danych zachować. Nieznane pole wewnątrz obiektu, którego ZenKit nie zgłasza, nie jest wykrywane.
- Komunikaty ERROR ZenKit z wczytania świata są zbierane (`reader_errors`), ale same nie blokują zapisu; błędy odczytu MSH odrzucają plik.
- `save_world` zeruje historię `undo`. Jeden otwarty świat naraz.

## Geometria i kompilacja

- API tej bety nie edytuje geometrii poziomu ani nie kompiluje BSP, portali i oświetlenia. Prace trwają.
- Zapis świata ze zmienioną siatką poziomu jest w backendzie offline domyślnie zablokowany.
- Brakujące źródła `.3DS` obiektów `zCVobLevelCompo` są raportowane (`level_compo_sources`) i nie blokują pracy; kontrola zasobów nie mówi nic o możliwości ponownej kompilacji.

## Podgląd 3D i percepcja

- Wymaga Windows, osobnej kopii Gothic II Noc Kruka z Union i samodzielnie zbudowanej wtyczki. Nie ma instalatora.
- Silnik musi mieć zwykłe, niezminimalizowane okno; program uruchamia go z `-zwindow`.
- Bez przeładowania świata synchronizują się tylko przesunięcia, obroty, usunięcia i dodanie prostego `zCVob` (poleceniami z grupy `objects`). WayNet, właściwości, operacje złożone i symulacja wymagają pełnego wczytania (Khorinis: ok. 22 s).
- Identyfikatory wiążą się z obiektami w silniku przez dopasowanie klasy, nazwy i pozycji. Na Khorinis 59 z 23 288 obiektów nie ma jednoznacznego odpowiednika (3 niejednoznaczne, 56 bez dopasowania); `pick` nie zwraca dla nich identyfikatora.
- `observe` próbkuje kadr siatką promieni, więc bardzo małe albo ażurowe obiekty mogą w nim nie wystąpić.
- `object_visibility` porównuje dwie klatki silnika. Animowane tło (woda, liście, ogień) jest maskowane, więc obiekt widoczny wyłącznie na takim tle może zostać oceniony jako zasłonięty.
- `evaluate_placement` liczy kolizje na bryłach otaczających, nie na trójkątach.
- `preview_model` renderuje model w oświetleniu i na tle bieżącego świata; wymaga wczytanego podglądu.
- `set_resolution` uruchamia grę ponownie.

## Dane i silnik

- Silnik koryguje waypoint nad podłożem do podłoże + 50 (zmierzone na płaskim podłożu; reguła dla nachylonych powierzchni nie jest opisana).
- Strefa mgły, strefa dalekiej płaszczyzny, kontroler cząsteczek i kontroler moverów nie mają deklaracji w nagłówkach Gothic API: część ich stanu nie jest odczytywana z gry.
- Modele proceduralne i import OBJ→MSH przechodzą odczyt ZenKit; ich ładowanie w grze nie jest systematycznie testowane.
- Po otwarciu NEWWORLD backend offline zajmuje ok. 200–260 MB, przy zapisie ok. 330–350 MB. Obiekty usunięte w zatwierdzonej edycji pozostają w pamięci do zamknięcia sesji.

## Projekt

- Scenariusze w grze nie działają w CI (wymagają Gothic II); uruchamia się je lokalnie.
- Instrukcja podglądu 3D nie przeszła jeszcze niezależnego testu na czystym komputerze.
- Opisy poleceń w `describe` i komunikaty błędów są po polsku.
- Kod własny projektu jest objęty MIT; komponenty i zasoby stron trzecich zachowują własne licencje i ograniczenia (zob. [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)).
