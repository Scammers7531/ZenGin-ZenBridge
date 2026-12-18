# Instrukcje dla agentów AI i współtwórców

[English version](AGENTS.en.md) — wersja polska jest obowiązująca.

Instrukcje są obowiązkowe dla każdego agenta AI (niezależnie od dostawcy i modelu) oraz dla ludzi. Nie zakładaj, że pamiętasz cokolwiek z wcześniejszych sesji — jedynym źródłem ciągłości jest to repozytorium.

**Nadrzędny cel projektu: ukończenie ZenBridge 1.0.** Zasady, zakres i kryteria wydania są w [GOAL.md](GOAL.md) (wersja angielska: [GOAL.en.md](GOAL.en.md)). Ten dokument opisuje sposób pracy; GOAL.md określa, do czego ta praca zmierza. Ukończenie etapu nie kończy zadania — agent przechodzi do kolejnych etapów, aż do spełnienia kryteriów 1.0.

## Obowiązkowa procedura rozpoczynania i wznawiania prac

0. Przeczytaj [GOAL.md](GOAL.md) — nadrzędny cel i zasady pracy.
1. Przeczytaj [PROJECT.md](PROJECT.md) — misję, granice i kryteria dojrzałości — oraz [docs/PROJECT_VISION.md](docs/PROJECT_VISION.md) — obowiązującą wizję projektu.
1a. Przeczytaj [docs/HANDOVER_PL.md](docs/HANDOVER_PL.md) — aktualne przekazanie backendu offline (stan, znane błędy, plan, zasady przejęcia).
2. Przeczytaj [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md), [docs/SPACER_PARITY_MATRIX.md](docs/SPACER_PARITY_MATRIX.md), [docs/ROADMAP.md](docs/ROADMAP.md) (kolejka zadań), [CHANGELOG.md](CHANGELOG.md), [docs/DECISIONS.md](docs/DECISIONS.md) i [docs/SAFETY.md](docs/SAFETY.md).
3. Sprawdź `git status` i `git log`. Niezacommitowane zmiany mogą być wynikiem wcześniejszej pracy — nie cofaj ich bez sprawdzenia.
4. Sprawdź środowisko: `pwsh -File scripts/verify-toolchain.ps1` (zob. [docs/ENVIRONMENT.md](docs/ENVIRONMENT.md)).
5. Ustal, czy zadanie mieści się w zakresie GOAL.md (sekcja 3). Standardowe funkcje tego zakresu realizuj bez pytania. Pytaj właściciela tylko w przypadkach z GOAL.md sekcja 5 (poza zakresem, nieodwracalne lub zewnętrzne działanie, brak dostępu).
6. Po zakończeniu zaktualizuj stan projektu, kolejkę (`docs/ROADMAP.md`), historię zmian i dokumentację, której dotyczyła praca. Następnie kontynuuj kolejne zadania zgodnie z GOAL.md; nie kończ sesji tylko dlatego, że etap został ukończony.

## Język
- Polski jest podstawowym językiem projektu, dokumentacji, instrukcji i raportów.
- Dokumentację publiczną utrzymuj w wersjach PL (`*.md`) i EN (`*.en.md`); najpierw aktualizuj polską. W razie rozbieżności obowiązuje polska.
- Nie tłumacz identyfikatorów kodu, nazw API ani oryginalnych informacji licencyjnych.

## Wizja projektu (obowiązująca od 2026-12-11)
- ZenBridge jest **niezależnym, publicznym edytorem światów Gothica dla agentów AI** — odpowiednikiem Spacera sterowanym poleceniami programowymi, a dla użytkownika jednym spójnym programem.
- Nie traktuj ZenBridge jako wyłącznie parsera ZEN, narzędzia konsolowego, wersji ZenKit, forka Spacer.NET ani rozszerzenia DevBridge. **Sam odczyt i analiza ZEN nie realizują celu projektu.**
- **Podgląd 3D (renderowany preferencyjnie przez ZenGin) jest wymaganiem fundamentalnym.** Kamera, zaznaczanie i zrzuty ekranu muszą być dostępne programowo.
- Każda istotna funkcja ma być dostępna programowo; podstawowe operacje muszą działać także dla agentów bez analizy obrazu.
- Najpierw integruj istniejące, sprawdzone i zgodne licencyjnie rozwiązania (SpacerNET_Union, SpacerNET_Interface, ZenKit, Phoenix Studio, Union API, Gothic API, ZenGin, doświadczenia DevBridge); nie implementuj ich od podstaw.
- Agent korzysta z jednego interfejsu ZenBridge; backendy (offline/natywny) są szczegółem wewnętrznym.
- Nie przesądzaj szczegółów implementacyjnych architektury hybrydowej bez badań i decyzji właściciela. Szczegóły: [docs/PROJECT_VISION.md](docs/PROJECT_VISION.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/DECISIONS.md](docs/DECISIONS.md).

## Granice projektu
- ZenBridge jest niezależnym projektem, a nie forkiem. Zachowuj odrębną historię, repozytorium i dokumentację.
- Funkcje edytora, backend natywny i zapis świata należą do zakresu ZenBridge 1.0 (GOAL.md sekcja 3). Realizuj je zgodnie z etapami z GOAL.md sekcja 6 bez osobnej zgody na każdą standardową funkcję. Zapis nieeksperymentalny i wydanie wymagają spełnienia kryteriów z GOAL.md sekcja 4.
- Nie ustalaj architektury, języka, systemu budowania ani licencji bez audytu i decyzji właściciela.
- Nie uzależniaj projektu od DevBridge, konkretnego dostawcy AI, pamięci agenta ani komputera autora.
- Nie modyfikuj DevBridge, jego testbedu, GO3, GO3 DEV ani innych projektów.
- Nie zmieniaj współdzielonego toolchainu systemowego bez uzasadnienia i zgody właściciela.

## Zachowywanie wcześniejszych wyników
- Nie usuwaj i nie nadpisuj wyników badań, raportów, logów ani historii Git. Nie zastępuj lokalnego repozytorium świeżą kopią.
- Rozbudowuj istniejące dokumenty zamiast tworzyć duplikaty.
- Elementy zbędne przenoś (nie usuwaj) do folderu poza projektem z manifestem pierwotnych lokalizacji i uzasadnieniem. W razie wątpliwości zostaw element na miejscu.

## Weryfikacja przed implementacją
- Zanim zaimplementujesz funkcję, sprawdź, czy już istnieje w ZenBridge, i potwierdź jej działanie.
- Przed rozwiązywaniem trudnych problemów (formaty, kompresja, kodowanie, zapis świata) zbadaj istniejące rozwiązania open source: zakres, wersję, technologię i licencję. Wykaz: [docs/REFERENCE_PROJECTS.md](docs/REFERENCE_PROJECTS.md).
- Nie kopiuj kodu referencyjnego do `src/` bez audytu licencji i decyzji właściciela. Nie modyfikuj kopii w `reference/`.
- Zachowuj pochodzenie i warunki licencji. Brak licencji oznacza brak zgody na użycie.

## Samodzielność
- W granicach udzielonych uprawnień działaj samodzielnie: badaj, testuj na kopiach, dokumentuj.
- Nie zatrzymuj się po ukończeniu etapu ani po pojedynczym błędzie. Zablokowaną funkcję udokumentuj (z dowodami i tym, co wykluczono), przejdź do innych możliwych prac i wróć do problemu (GOAL.md sekcja 2).
- Kroki nieodwracalne lub zewnętrzne (publikacja, push, tagi, usuwanie, zmiany systemowe, instalacja oprogramowania) wymagają wyraźnej zgody właściciela.
- Nie obchodź zabezpieczeń systemu (UAC, uprawnienia, polityki) ani blokad środowiska agenta.
- Zamykaj wyłącznie procesy uruchomione na potrzeby zadania.

## Bezpieczeństwo światów
- Nigdy nie modyfikuj oryginalnej instalacji Gothica ani oryginalnych światów. Pracuj na kopiach w `sandbox/` lub innych ignorowanych katalogach roboczych.
- Przed każdym zapisem świata wykonaj kopię zapasową (`backups/`) i zweryfikuj ją sumą kontrolną.
- Zapisuj do osobnego pliku testowego; nie nadpisuj wejścia.
- Po zapisie sprawdź strukturę wyniku i porównaj go z oryginałem. Zasady szczegółowe: [docs/SAFETY.md](docs/SAFETY.md).
- Nie uruchamiaj Gothica ani Spacera, chyba że zadanie wyraźnie na to zezwala — wtedy tylko z kopii testowej.

## Testy i dane
- Testy oddzielaj od zasobów produkcyjnych. Kopia gry w `game/` jest tylko do odczytu; eksperymenty wykonuj na dodatkowych kopiach.
- Ścieżki zależne od komputera trzymaj w lokalnej konfiguracji pomijanej przez Git (`config/local.*`).
- Nie publikuj plików gry, światów, modyfikacji, kopii zapasowych, wygenerowanych danych, logów ani danych uwierzytelniających.

## Rzetelność wyników
Każde twierdzenie oznaczaj jako jedno z:
- **hipoteza** — przypuszczenie bez testu;
- **test statyczny** — analiza kodu, dokumentacji, nagłówków, udany build;
- **potwierdzone** — wynik uzyskany na rzeczywistych danych lub w działającej grze, z opisem procedury.

Sam udany build nie potwierdza działania funkcji. Nie deklaruj gotowości edytora, jeśli przygotowano tylko środowisko.

## Publikacja
- Nie publikuj zmian (push, tagi, wydania, PR, zmiany na GitHubie) bez wyraźnej zgody właściciela w bieżącym zadaniu.
- **Stała zgoda właściciela (od 2026-12-14, obowiązuje w ramach GOAL.md):** agent może wypychać zmiany na gałąź roboczą `claude/project-thread-yuynq2` regularnie, zwykłym push bez force. Nie wykonuje push na `main`, nie wykonuje force push, nie tworzy tagów, wydań ani PR bez osobnej zgody. Przed każdym push sprawdza zakres zmian pod kątem ścieżek prywatnych, plików gry i sekretów.
- Przed publikacją sprawdź, czy w zmianach nie ma ścieżek prywatnych, danych gry, logów ani sekretów.

## Zgody, pytania i zapobieganie pętlom (obowiązuje od 2026-12-14)
- Pytanie do właściciela zadaj raz, w jednym miejscu, i tylko wtedy, gdy decyzja rzeczywiście należy do właściciela. Zapisz pytanie w `docs/ROADMAP.md` (sekcja zgód i decyzji) i kontynuuj niezależne prace.
- Nie powtarzaj tego samego pytania w kolejnych turach, dopóki właściciel nie odpowiedział. Gdy hook zgłasza niespełniony cel, nie odpowiadaj pytaniem od nowa: wykonaj następny niezależny krok z kolejki.
- Zgodzone decyzje zapisuj od razu w `docs/ROADMAP.md` i w tym pliku, z datą. Nie wracaj do nich.
- Nie uznawaj warunku ukończenia celu za spełniony bez dowodu w silniku. Nie uznawaj celu za niemożliwy, dopóki nie wykluczono alternatyw.

## Gospodarowanie przestrzenią dyskową (obowiązuje od 2026-12-13)

1. Przed kompilacją, dużymi testami, ekstrakcją zasobów i tworzeniem kopii sprawdź wolne miejsce na woluminie (`Get-PSDrive C`) i oszacuj maksymalne zapotrzebowanie tej operacji.
2. Wykorzystuj istniejące katalogi kompilacji, zależności i środowiska testowe. Nie twórz nowych kopii, jeśli działająca już istnieje.
3. Nie powielaj całych instalacji Gothica bez rzeczywistej potrzeby. Jedna instalacja źródłowa (`game/`, tylko do odczytu) i jedna kopia testowa (`sandbox/native-regression/game`) są wystarczające; kolejne kopie wymagają uzasadnienia w dokumentacji.
4. Usuwaj własne zbędne pliki tymczasowe i odtwarzalne wyniki nieudanych eksperymentów. Przed usunięciem sprawdź, czy wynik nie jest unikalny (dowód w dokumentacji albo w innym pliku).
5. Ogranicz nadmiarowe kopie zapasowe, zachowując unikalne kopie oryginałów i zapisów potrzebnych do dowodów.
6. Przy wolnym miejscu poniżej 5 GB ostrzeż właściciela w raporcie i w wiadomości końcowej.
7. Przy wolnym miejscu poniżej 2 GB wstrzymaj operacje wymagające dużej przestrzeni (zapisy światów, kompilacje, ekstrakcje, kopie) do czasu zwolnienia miejsca.
8. Przed rozpoczęciem dużej operacji oszacuj jej maksymalne zapotrzebowanie i porównaj z wolnym miejscem.
9. Nie dopuść, by na dysku pozostało 0 MB. Jeżeli wolne miejsce spadnie do tego poziomu, najpierw zwolnij miejsce wyłącznie z pozycji zweryfikowanych jako zbędne, a dopiero potem wykonuj dalsze prace.
10. Usuwanie wykonuj przez przeniesienie do `DO_USUNIECIA` na pulpicie i dopiero po sprawdzeniu zawartości trwałe usunięcie. Nie usuwaj plików systemowych, pliku stronicowania ani hibernacji bez zgody właściciela; nie używaj `ResetBase` w DISM.
11. **Stała zgoda właściciela (od 2026-12-13):** agent może bez każdorazowego pytania regularnie usuwać własne, odtwarzalne pliki tymczasowe, nadmiarowe zapisy testowe (zapisy światów i kopie robocze) oraz zbędne zrzuty ekranu, pod warunkami: (a) zostały wytworzone przez agenta w tym projekcie; (b) da się je odtworzyć ze skryptów i parametrów zapisanych w repozytorium; (c) wynik badania (`result.json`, logi, wnioski w dokumentacji) został zachowany; (d) usunięcie przechodzi przez `DO_USUNIECIA` zgodnie z pkt 10 i jest odnotowane w manifeście w `build/cleanup/`. Zgoda nie obejmuje: oryginalnych światów, instalacji Gothica (`game/` i kopii testowej), kodu źródłowego, unikalnych wyników badań, dowodów oraz innych danych nieodtwarzalnych.
12. **Ograniczanie powstawania kopii:** testy zapisujące świat używają jednej kopii roboczej o stałej nazwie w `_work` (nadpisywanej, nie mnożonej), zapisują zapisy testowe w `sandbox/save-test/<test>/` tylko wtedy, gdy są potrzebne do dowodu, a w `result.json` podają ścieżkę i rozmiar każdego zapisanego pliku. Przed każdym przebiegiem sprawdź, czy poprzedni wynik jest zachowany, zanim nadpiszesz kopię.
13. **Kopia testowa i zrzuty ekranu (decyzja właściciela z 2026-12-17):** kopia testowa jest minimalna — bez `launcher\`, `Data\Speech*.vdf` i `_work\Data\video`; brakujący zasób dociąga `scripts/native/New-NativeTestGame.ps1 -Restore <Speech|Video|Launcher>`. Zrzuty ekranu pozostają na dysku jako PNG: skrypt testu, który analizuje TGA, na końcu wywołuje `scripts/native/Convert-Shots.ps1` (konwersja z weryfikacją piksel po pikselu, TGA usuwany dopiero po niej). Nowe skrypty stosują tę samą zasadę.
14. **Samodzielne zarządzanie miejscem na dysku (decyzja właściciela z 2026-12-18):** agent sam pilnuje wolnego miejsca w obrębie środowiska projektu, bez przerzucania tego na właściciela. Na początku każdej sesji i przed każdą dużą operacją sprawdza wolne miejsce (pkt 1 i 6–9), a po każdym przebiegu testu przegląda artefakty, które sam wytworzył. Zbędne pozycje to: pliki pośrednie i tymczasowe, odtwarzalne zapisy światów i kopie robocze, duplikaty plików o identycznym SHA-256 w `build/` i `sandbox/`, zrzuty ekranu już przekonwertowane (pkt 13), a także wyniki nieudanych eksperymentów, których powtórzenie daje ten sam wynik. Zakres obejmuje wyłącznie pliki w katalogu projektu i kopii testowej; duplikatów poza projektem agent nie rusza.
15. **Zasady dla pkt 14:** każdą pozycję agent weryfikuje przed przeniesieniem (hash, odtwarzalność z repozytorium, obecność `result.json` i wniosków w dokumentacji), przenosi do `DO_USUNIECIA` z manifestem `build/cleanup/<data>.json` (ścieżka pierwotna, rozmiar, SHA-256, powód) i dopiero po sprawdzeniu zawartości trwale usuwa. Nie usuwa: kodu źródłowego, oryginalnych światów, instalacji Gothica i jej kopii testowej (poza plikami tymczasowymi wskazanymi w pkt 11), unikalnych wyników badań, logów, dowodów ani danych, których nie da się odtworzyć. Jeśli pliku nie da się bezpiecznie usunąć, zostaje na miejscu, a agent szuka innego sposobu odzyskania miejsca: czyszczenie cache kompilacji, mniejszy zapis testowy, ponowne uruchomienie testu z parametrem zmniejszającym wynik albo przeniesienie samej zawartości, która nie jest potrzebna do dowodu. Raport końcowy podaje, ile miejsca odzyskano, co usunięto (manifest) i co zostało.

## Raportowanie
Raport końcowy zawiera: wykonane prace, faktycznie zweryfikowany stan (z dowodami), pozostałe problemy i ograniczenia oraz następny proponowany krok.
