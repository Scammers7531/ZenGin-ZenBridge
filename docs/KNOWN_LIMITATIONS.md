# Znane ograniczenia i otwarte problemy

Stan na 2026-12-12 (koniec etapu chmurowego). Najważniejsze i aktualne: [HANDOVER_PL.md](HANDOVER_PL.md) §8–§9. Pozycje poniżej pochodzą w części z 2026-12-11 i bywają historyczne.

## Aktualne (2026-12-16, etap stabilizacji)
- **ZB-11 (utrata danych na poziomie świata): częściowo.** Ochrona zapisu przed utratą nieznanych klas działa (`unknown_classes_would_be_lost`), ale nie ma testu regresji, który wywołuje ją na prawdziwym świecie (syntetyczny ASCII nie czyta się w buildzie ZenKit). Zachowanie nieznanych pól wewnątrz obiektu wymaga zmiany w ZenKit i nie jest zrobione.
- **ZB-11 (błędy odczytu ZenKit):** komunikaty ERROR z wczytania świata są zbierane (`reader_errors`); błędy odczytu MSH odrzucają plik. Nie znaleziono wejścia, które wywołuje nadwyżkę po łatce 0010, więc kontrola sprawdzona tylko na uszkodzonej kopii.
- **Gothic II, zakres:** cykl edycja–zapis–ponowne otwarcie w silniku (na kopii NEWWORLD = Khorinis, OLDWORLD, ADDONWORLD) przechodzi 19/19. Nie sprawdzono w grze: prefabów, hierarchii, cofania i ponawiania, ani powtarzalności wielu cykli na prawdziwym świecie.
- **Wysokość waypointów:** silnik koryguje waypoint nad podłożem do podłoże + 50 (zmierzone w OLDWORLD dokładnie; w NEWWORLD ±17 przy nachylonym podłożu). Test stawia punkty na płaskim podłożu; reguła nie jest jeszcze w pełni opisana dla nachylonych powierzchni.
- **Nie zaktualizowane w tym etapie:** ZB-13, ZB-17, ZB-18, ZB-21, ZB-24 (weryfikacja na prawdziwych danych), stabilność wielu cykli otwarcie–zapis–zamknięcie, pomiar czasu dopasowania ID na dużym świecie.

## Aktualne (2026-12-12)
- Zapis światów (`save_experimental`) jest eksperymentalny i domyślnie wyłączony. Na buildzie `fc8ecbd` weryfikacja po zapisie nie przechodziła dla NEWWORLD; przyczyną była łatka ZenKit 0006 (`alphaFunc` zapisywany jako bool, wartości ≥2 traciły się). Po łatce (drzewo `56d5cd52…`) zapis NEWWORLD i ADDONWORLD przechodzi weryfikację bez różnic (odczyt w osobnym procesie, skróty VObów, WayNet, siatki z materiałami, BSP).
- Nadal **niepotwierdzone**: zgodność bajtowa (wyjście jest mniejsze niż oryginał: NEWWORLD 73,3 MB wobec 75,4 MB, ADDONWORLD 44,4 MB wobec 45,2 MB), pole `dataRaw` i odczyt w grze. Do czasu ich sprawdzenia zapis pozostaje eksperymentalny.
- Build `fc8ecbd` dla ADDONWORLD nie został ponownie uruchomiony, więc wniosek o przyczynie dotyczy wyłącznie NEWWORLD.
- Backend natywny (podgląd 3D, kamera, zrzuty, zaznaczanie z widoku, kompilacja świata/świateł) nie istnieje w tej gałęzi; macierz zgodności ze Spacerem II ma luki (10 obszarów O, 11 C, 3 N, 1 B; lista funkcji z eksportów SpacerNET_Union — hipoteza).
- Progi walidacji macierzy obrotu to hipotezy; dane zastane są tylko informacją (`rotation_drift`), edycje nie mogą ich pogarszać.
- Modele proceduralne i import OBJ→MSH przechodzą odczyt ZenKit, ale ładowanie w grze nie było sprawdzane; brak TEX↔TGA, animacji, definicji PFX z `.DAT`.
- Nieznane klasy VOb: zapis zablokowany (`unknown_classes_would_be_lost`). Brak testów pamięci długiej sesji; `changeset_create` dwóch światów po 50 tys. VOb ≈ 10 s (Debug).
- Wyniki testów skryptów (`check_world_scripts`) na prawdziwych DAT: zgłoszone jako błędne na `fc8ecbd` (hipoteza przyczyny: nadpisywanie katalogów, naprawione; niepotwierdzone).

## Historyczne (2026-12-11)
- (Nieaktualne) ZenBridge nie ma implementacji produktu; wszystkie funkcje edytora są planowane.
- **Zapis ZenKit 1.3.0 (`World::save()`) jest stratny** dla pełnych światów G2/NK: błędne nazwy kluczy (dźwięki, movery, triggerList), przekodowane packed zCVob (`bias`, `ambient`), uszkodzone `colorAniList`, wersje wizualizacji = 0, dryf indeksów wielokątów, brak idempotencji. Na MSVC zapis bez łatki kończy się awarią (`strftime %-d`). ZenKit zapisuje nazwę użytkownika Windows w nagłówku.
- Przyczyny różnic zapisu ZenKit są zlokalizowane w kodzie (zob. [badanie](research/2026-12-11-native-save-spacernet.md)); poprawki nie zostały jeszcze wykonane ani przetestowane.
- Natywny backend ZenGin (Union) wymaga Union runtime, który nie jest zainstalowany; budowa samego Spacer.NET wymagałaby pakietu .NET Framework 4.0 i zestawu `v140_xp` (oba nieobecne).
- Skutki błędnych nazw kluczy BIN_SAFE dla silnika (odczyt po nazwie) to hipoteza — niesprawdzona w Spacerze/grze.
- ZenKit pomija nieznane klasy VObów razem z poddrzewem i nie zachowuje nieznanych pól — ryzyko dla światów z modów.
- ZenKit nie kompiluje świata (BSP, oświetlenie); edycja geometrii offline nie jest możliwa bez dodatkowej pracy lub backendu silnikowego.
- Wyników zapisu nie sprawdzono w Spacerze ani w grze (wymaga zgody właściciela).
- Zapis ZenKit w ASCII/BINARY nie był testowany; testowano tylko BIN_SAFE.
- G2MDK 2.6/2.6a nie jest zainstalowany (niepotrzebny do wypakowania światów; może być potrzebny do testów w Spacerze).
- Projekty referencyjne nie przeszły pełnego audytu kodu i licencji. AST World Editor i UnionProject nie mają licencji — nie wolno ich kodu używać ani redystrybuować. Spacer.NET wymaga plików dostępnych tylko w wydaniu binarnym.
- Systemowy Windows SDK to 10.0.22621; DevBridge budował wcześniej z 10.0.26100 — bez znaczenia, dopóki ZenBridge nie wybierze toolchainu.
- Brak mechanizmów dystrybucji, instalacji, autodetekcji gry, aktualizacji, kopii zapasowych i cofania zmian.
- Licencja projektu nie jest wybrana; publiczna widoczność repozytorium nie daje prawa do ponownego użycia kodu.

## Etap 2: klasy bez odczytu w silniku (2026-12-13)

- Strefa mgły (`VZoneFog`), strefa dalekiej płaszczyzny, kontroler cząsteczek (`VParticleEffectController`) i kontroler moverów (`VMoverController`) nie mają deklaracji w nagłówkach Gothic API Addon. Wtyczka ich nie odczytuje; zapis offline działa, potwierdzenia w silniku brak.
- Klatki kamery (`VCameraTrajectoryFrame`): pola istnieją, odczyt listy klatek nie jest zaimplementowany.
- Flagi świateł statycznego i dynamicznego nie są jeszcze sprawdzane w silniku.
- `duplicate_object` zachowuje nazwę źródła; kopie wymagają ręcznej zmiany nazwy.

## Etap 3: widok, rzut, wybór i obraz (2026-12-13)

- **Pozy testu etapu 3 w kotwicy waypointa leżą w skale** (zasłaniającej bryle bliżej niż 150 jedn.). Test używa pozy w pokoju startowym (`-CameraPose`). Mapowanie obrazu potwierdzone tylko w tej pozie, ze skalą poziomą 0,9 (1440/1600), na czterech obiektach.
- **Mapowanie obrazu nie jest potwierdzone dla innych pozycji ani rozdzielczości** (jedna rozdzielczość 1600×900, jedna pozycja kamery).
- **Bufor zrzutu 1440×900** przy viewporcie 1600×900 (`Gothic.ini`: `zVidResFullscreenX=1600`): obraz jest węższy o 0,9 w poziomie (potwierdzone w jednej pozie, `docs/NATIVE_REGRESSION.md`). Mapowanie piksel-w-piksel bez tej skali nie jest prawdziwe.
- **`pick_grid` nie jest widocznością w renderze**: liczy VObjy trafiane w siatce, także nierysowane.
- **Gra przesuwa kamerę między poleceniami** bez `cam_own`; kamery nie da się ustawić w kontroli z kamerą gry.
- **Pozycja po `vob_place` może różnić się od żądanej** (do kilkudziesięciu jednostek w przebiegach z fizyką); test czyta pozycję przez `vob_info`.
- **Geometria wizualna bez kolizji** w kadrze nie jest wykrywana przez `pick`/`raycast` (nie potwierdzone, czy dotyczy bryły w przebiegu 175339).
- **Raycast**: długość wektora kierunku jest zasięgiem; wywołanie z wektorem jednostkowym daje trafienie tylko w odległości 1 jednostki.
- **Odczyt klas bez deklaracji** w nagłówkach Addon (mgła, kontroler cząsteczek, kontroler moverów, klatki kamery) — bez zmian względem etapu 2.
