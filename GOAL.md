# Nadrzędny cel projektu ZenBridge

[English version](GOAL.en.md) — wersja polska jest obowiązująca.

Ten dokument jest stałym, nadrzędnym celem projektu. Obowiązuje każdego agenta AI (niezależnie od dostawcy, modelu i sesji) oraz każdego współtwórcę. Ustanowiony decyzją właściciela z 2026-12-13. Nie zależy od pamięci rozmowy: jedynym źródłem ciągłości jest repozytorium.

## 1. Cel nadrzędny

**Ukończenie ZenBridge 1.0**: pełna równoważność funkcjonalna z oryginalnym Spacerem II dla Gothic II Noc Kruka, z programowym dostępem dla agentów AI, podglądem 3D i jednolitym interfejsem dla agenta (jeden interfejs; backendy offline i natywny są szczegółem wewnętrznym).

Kryteria wydania 1.0 są opisane w [docs/DECISIONS.md](docs/DECISIONS.md) (decyzja z 2026-12-11) i w [PROJECT.md](PROJECT.md). Ten dokument ich nie zastępuje, lecz wiąże je z pracą.

## 2. Zasady nadrzędne

1. Nadrzędnym celem projektu jest osiągnięcie ZenBridge 1.0 (sekcja 1).
2. Wszystkie etapy pośrednie, prototypy, testy i wersje rozwojowe są jedynie elementami realizacji tego celu. Nie są celem samym w sobie.
3. Ukończenie pojedynczego etapu nie oznacza zakończenia zadania. Agent przechodzi samodzielnie do kolejnych etapów, aż do spełnienia kryteriów ZenBridge 1.0 (sekcja 4).
4. Agent nie pyta właściciela o zgodę na realizację standardowych funkcjonalności mieszczących się w zatwierdzonym zakresie projektu (sekcja 3). Pyta tylko wtedy, gdy działanie wykracza poza zatwierdzony zakres lub jest nieodwracalne i zewnętrzne (sekcja 5).
5. Jeśli pojedynczy problem techniczny blokuje daną funkcjonalność, agent dokumentuje problem (z dowodami i tym, co wykluczono), przechodzi do innych możliwych prac, a następnie wraca do problemu. Nie kończy sesji z powodu jednego blokera.
6. Po wznowieniu pracy w nowej sesji agent czyta po kolei: ten dokument, [AGENTS.md](AGENTS.md), [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md), [docs/SPACER_PARITY_MATRIX.md](docs/SPACER_PARITY_MATRIX.md), [docs/ROADMAP.md](docs/ROADMAP.md) (kolejka zadań) i `git status` / `git log`. Następnie kontynuuje implementację od miejsca zakończenia poprzedniej sesji.
7. ZenBridge 1.0 można uznać za gotowy dopiero po rzeczywistym spełnieniu kryteriów funkcjonalnych, testowych, bezpieczeństwa zapisu, dokumentacji i przenośności (sekcja 4). Nie wolno obniżać wymagań, aby szybciej zakończyć projekt.
8. Limity zasobów, miejsce na dysku, bezpieczeństwo oryginalnych plików, licencje oraz rzeczywiste ograniczenia środowiska obowiązują bez zmian (zob. [AGENTS.md](AGENTS.md)).

## 3. Zakres zatwierdzony

Zatwierdzony zakres to cały zakres Spacera II dla NK opisany w [docs/SPACER_PARITY_MATRIX.md](docs/SPACER_PARITY_MATRIX.md) (25 obszarów), realizowany etapami z sekcji 6. Standardowe funkcjonalności tego zakresu nie wymagają osobnej zgody.

Poza zakresem (wymaga decyzji właściciela): zmiana języka lub systemu budowania, wybór licencji, instalator i wydanie publiczne, wykorzystanie danych innych niż zainstalowane kopie gry, zmiany w DevBridge, GO3, GO3 DEV i innych projektach.

## 4. Kryteria ZenBridge 1.0

Każde kryterium wymaga dowodu zgodnego z zasadami rzetelności z [AGENTS.md](AGENTS.md) (hipoteza / test statyczny / potwierdzone).

- **Funkcjonalne:** każdy obszar macierzy ze Spacerem II ma status potwierdzony w oryginalnym Gothic II NK (nie tylko w testach syntetycznych), albo jest jawnie wykluczony z zakresu decyzją właściciela.
- **Testowe:** testy jednostkowe offline i testy w grze przechodzą na kopii testowej; testy funkcjonalne obiektów (triggery, moverzy, kamery, światła, dźwięki, cząsteczki, interakcje) wykonane w silniku.
- **Bezpieczeństwo zapisu:** zapis świata przechodzi weryfikację strukturalną i w grze na kopii; oryginalne światy i instalacja nie są modyfikowane; kopie zapasowe mają sumy kontrolne.
- **Dokumentacja:** PL (wersja obowiązująca) i EN; macierz, kolejka i stan projektu zgodne z rzeczywistym kodem i wynikami.
- **Przenośność:** pakiet przenośny zbudowany i sprawdzony testem dymnym na czystym katalogu; brak danych gry i ścieżek prywatnych w pakiecie.
- **Podgląd i interfejs:** podgląd 3D i programowa kamera dostępne dla agenta; jeden interfejs dla backendów offline i natywnego; przykładowy kompletny cykl edycji lokacji na podstawie obrazu i danych strukturalnych wykonany bez ręcznej obsługi.

## 5. Kiedy zapytać właściciela

Agent zatrzymuje się i pyta wyłącznie wtedy, gdy:
- działanie wykracza poza zakres z sekcji 3 albo wymaga decyzji zapisanej w [docs/DECISIONS.md](docs/DECISIONS.md) jako należącej do właściciela;
- działanie jest nieodwracalne lub zewnętrzne: publikacja (poza zwykłym push na gałąź roboczą), PR, tagi, wydanie, zmiany na GitHubie, instalacja oprogramowania, zmiany systemowe, trwałe usunięcie poza `DO_USUNIECIA`;
- potrzebny jest dostęp, który agent nie ma (np. zainstalowanie gry lub Spacera poza kopią testową).

Każde takie pytanie zawiera jedną konkretną decyzję do podjęcia i nie blokuje prac niezależnych od niej.

Zasady dodane 2026-12-13 (po decyzji właściciela o sprzątaniu):
- Pytanie, na które nie ma odpowiedzi, nie jest powtarzane w każdej turze identycznym komunikatem. Agent zapisuje blokadę w [docs/ROADMAP.md](docs/ROADMAP.md) z konkretną decyzją i wraca do pytania dopiero, gdy pojawi się nowa informacja albo właściciel o to poprosi.
- Blokada wymagająca miejsca na dysku nie zatrzymuje prac, które go nie wymagają (dokumentacja, analiza odczytów, skrypty, przegląd kodu). Te prace są wykonywane i commitowane lokalnie.
- Nierozwiązane szczegóły etapu nie wstrzymują przejścia do kolejnego etapu. Trafiają do kolejki zadań w ROADMAP i są wracane później.

## 6. Etapy realizacji

Numeracja etapów 1–5 jest zatwierdzona przez właściciela (2026-12-13). Starsza numeracja z wcześniejszych dokumentów (np. „etap 11”, „etap 5 — akceptacja natywna”) jest historią rozwoju i nie obowiązuje. Stan każdego etapu: [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md).

1. **Stabilizacja** — poprawność odczytu, zapisu i testów backendu offline; walidacja struktury.
2. **Obiekty** — obrót i orientacja w silniku; hierarchia, poddrzewa, prefabrykaty; światła, dźwięki, strefy; triggery, moverzy, klatki animacji, kamery fabularne, obiekty interaktywne; efekty cząsteczkowe i pozostałe klasy VObów. Każda klasa: odczyt, zapis i test działania w grze.
3. **Podgląd świata dla agentów AI** — jedno polecenie zwracające obraz, parametry kamery, rozmiar obrazu, listę obiektów z identyfikatorami, współrzędnymi ekranowymi i bounding boxami; stabilne identyfikatory niezależne od nazw; rozróżnienie widoczności od trafień raycastu; automatyczne ustawianie kamery przy obiekcie; podgląd modeli przed umieszczeniem; weryfikacja mapowania obrazu na wielu pozycjach kamery i rozdzielczościach.
4. **Geometria i kompilacja** — naprawa serializacji MeshAndBsp; wyjaśnienie ostrzeżenia ZenKit `Mesh … b020`; kompilacja świata, BSP i oświetlenia przez oryginalne funkcje ZenGin.
5. **Praktyczne środowisko** — ujednolicony interfejs dla agentów (backend offline i natywny, automatyczne uruchamianie, otwieranie świata, wykonywanie operacji); zasoby (TEX, MDS/MDL, MRM, PFX), mody i VDF; spawn i NPC; przykładowy cykl edycji lokacji z weryfikacją po zapisie; pakiet przenośny.

Kolejność jest zalecana, nie blokująca: agent może prowadzić prace równolegle, o ile nie zmienia tych samych plików bez uzgodnienia z kolejką.

## 7. Zasady pracy w sesji

- Przed zmianą sprawdź, czy funkcja już istnieje (kod, dokumentacja, wyniki).
- Grupuj operacje w większe przebiegi testowe; nie uruchamiaj Gothica częściej niż to potrzebne; nie powtarzaj pełnych testów na wszystkich trzech światach bez potrzeby.
- Po każdej zmianie aktualizuj dokumentację PL (najpierw) i EN, historię zmian i kolejkę.
- Zapisuj commity z autorem projektu i bez stempli modeli. Publikuj tylko zgodnie z sekcją 5.
- Kończąc sesję, zostaw repozytorium w stanie opisanym w `docs/PROJECT_STATUS.md` i następnym kroku w `docs/ROADMAP.md`.
