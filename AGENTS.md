# Instrukcje dla agentów i współtwórców

## Język
- Polski jest podstawowym językiem projektu, dokumentacji, instrukcji i raportów.
- Aktualizowaną dokumentację przygotowuj najpierw po polsku; tłumaczenia angielskie są opcjonalne.
- W razie rozbieżności pierwszeństwo ma polska wersja. Nie zmieniaj tej zasady bez decyzji właściciela.
- Nie tłumacz identyfikatorów kodu, nazw API ani oryginalnych informacji licencyjnych.

## Granice projektu
- ZenBridge jest niezależnym projektem, a nie forkiem. Zachowuj odrębną historię, repozytorium i dokumentację.
- Nie implementuj funkcji edytora, prototypu pluginu ani zapisu ZEN przed rozpoczęciem tego etapu przez właściciela.
- Nie ustalaj architektury, języka, systemu budowania ani licencji bez audytu i decyzji właściciela.
- Plany opisuj jako plany, nie jako funkcje zaimplementowane lub zweryfikowane.
- Nie uzależniaj projektu od DevBridge, konkretnego dostawcy AI ani lokalnego komputera autora.

## Badanie i licencje
- Przed implementacją sprawdzaj istniejące rozwiązania, ich zakres, technologię, wersje źródeł i licencje.
- Na etapie przygotowania i audytu nie kopiuj kodu referencyjnego do src/.
- Zachowuj informacje o pochodzeniu i warunkach dystrybucji. Brak licencji nie daje prawa do użycia ani redystrybucji.
- Nie modyfikuj kopii źródłowych w reference/.

## Gra i dane
- Nigdy nie modyfikuj oryginalnej instalacji Gothica. Używaj kopii testowej lub kopii roboczych światów.
- Przed zapisem świata wykonaj kopię zapasową i zweryfikuj wynik.
- Nie uruchamiaj Gothica ani Spacera, chyba że aktywne zadanie wyraźnie na to zezwala.
- Nie publikuj plików gry, kopii zapasowych, wygenerowanych danych, logów, danych uwierzytelniających ani materiałów z innych prywatnych projektów.
- Ścieżki zależne od komputera trzymaj w lokalnej konfiguracji pomijanej przez Git.

## Zmiany i raportowanie
- Nie zapisuj poza projektem bez upoważnienia. Nie modyfikuj DevBridge ani innych projektów.
- Nie dodawaj funkcji poza bieżącym etapem.
- Popieraj twierdzenia dowodami. Sam udany build nie potwierdza działania funkcji.
- Dokumentuj istotne zmiany, wyniki, ograniczenia i uzasadnienie decyzji.
- Zamykaj wyłącznie procesy uruchomione na potrzeby zadania.
- Raportuj wykonane prace, pozostałe problemy i faktycznie zweryfikowany stan.
