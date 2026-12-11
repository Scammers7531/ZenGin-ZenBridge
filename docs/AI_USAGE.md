# Obsługa ZenBridge przez agentów AI

Dokument opisuje **docelowy** sposób użycia. ZenBridge nie jest jeszcze wykonywalny przez agenta AI. Kierunek: [PROJECT_VISION.md](PROJECT_VISION.md).

## Zasady

- Każda istotna funkcjonalność edytora jest dostępna **programowo**. Agent nie musi klikać elementów interfejsu — dotyczy to także kamery, podglądu świata, zaznaczania obiektów i zrzutów ekranu.
- Agent korzysta z **jednego interfejsu ZenBridge** i nie wybiera samodzielnie backendów (offline/natywny).
- Interfejs jest lokalny, stabilny, udokumentowany, deterministyczny i opisany schematem; dostępny dla dowolnego agenta zdolnego do uruchamiania poleceń.
- Brak zależności od Codex, Claude Code, Gemini CLI, konkretnego modelu, usługi chmurowej czy API dostawcy.
- Decyzje projektowe i fabularne należą do agenta i użytkownika; mechanika edycji, poprawność techniczna i bezpieczeństwo — do ZenBridge.
- Granice odczytu i zapisu są jawne. Zapis wskazuje świat docelowy, proponowane zmiany, kopię zapasową i wynik walidacji.
- Błędy są konkretne; rozróżniamy operacje nieobsługiwane, niepoprawne, nieudane i udane.

## Informacje zwracane agentowi

**Wizualne** (dla agentów analizujących obraz): zrzuty ekranu na żądanie z ustawionej kamery, z opcjonalnym podświetleniem obiektów, granicami, WayNetem i freepointami.

**Ustrukturyzowane** (dostępne dla każdego agenta):

- współrzędne i właściwości obiektów, hierarchia świata;
- informacje o geometrii, odległości, kolizje, powierzchnia pod obiektem;
- wyniki walidacji, raporty wykonanych zmian, historia operacji, stan edytora i błędy.

Podstawowe operacje muszą być wykonalne **bez analizy obrazu** — wyłącznie na danych ustrukturyzowanych.

## Przykładowy scenariusz

Użytkownik prosi agenta o umieszczenie trzech skrzyń obok magazynu w porcie Khorinis. Agent:

1. Otwiera odpowiedni świat ZEN (na kopii roboczej).
2. Identyfikuje lokację.
3. Wyszukuje istniejące obiekty w pobliżu.
4. Ustawia kamerę.
5. Pobiera zrzut ekranu.
6. Analizuje geometrię i dostępną przestrzeń.
7. Dodaje obiekty.
8. Dopasowuje ich położenie do powierzchni.
9. Sprawdza kolizje.
10. Ogląda rezultat (zrzut ekranu lub dane).
11. Wprowadza ewentualne poprawki.
12. Weryfikuje zmiany (walidacja, raport, diff).
13. Bezpiecznie zapisuje świat (kopia zapasowa, zapis do osobnego pliku, kontrola wyniku).

Cały proces ma być możliwy **bez ręcznej obsługi interfejsu przez człowieka**. Kroki 4, 5 i 10 mają odpowiedniki danych ustrukturyzowanych dla agentów bez analizy obrazu.

## Docelowy przebieg pracy agenta

Agent czyta dokumentację użytkownika i zasady bezpieczeństwa, konfiguruje własną instalację Gothica użytkownika, otwiera świat, analizuje go (dane i podgląd), proponuje zmiany, waliduje je, stosuje zatwierdzone operacje na kopii i raportuje dokładny wynik. Ten przebieg jest docelowy i nie został zaimplementowany.
