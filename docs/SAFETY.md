# Bezpieczeństwo edycji światów

[English version](SAFETY.en.md)

**Status: wymagania.** Program pracuje na kopii świata, zapisuje do nowego pliku z ponownym odczytem i cofa zmiany (`save_world`, `undo`, `compare_with`). Zapis pozostaje eksperymentalny; co sprawdzono i czego nie, opisują [znane ograniczenia](KNOWN_LIMITATIONS.md). Nowe mechanizmy zapisu muszą spełniać te same wymagania.

## Cel

ZenBridge ma umożliwiać agentom AI **bezpieczną** edycję światów: żadna operacja nie może niezauważenie zniszczyć danych użytkownika, a każda zmiana musi być jawna, sprawdzalna i odwracalna.

## Wymagania

1. **Tryb analizy bez zapisu** — domyślny tryb pracy. Odczyt, zapytania i walidacja nie mogą zmieniać żadnych plików.
2. **Walidacja danych wejściowych** — ścieżki, format i wariant pliku, wersja, klasy i właściwości, referencje, zakresy wartości; błędne wejście jest odrzucane przed jakąkolwiek zmianą.
3. **Kopia zapasowa przed modyfikacją** — wykonywana automatycznie i weryfikowana sumą kontrolną przed zapisem.
4. **Zapis do osobnego pliku** — domyślnie nowy plik wynikowy; nadpisanie oryginału tylko na jawne żądanie, po kopii i walidacji, zapisem atomowym.
5. **Raport zmian** — strukturalny raport operacji zaplanowanych, wykonanych, pominiętych i odrzuconych, z identyfikatorami obiektów.
6. **Porównanie przed i po** — diff strukturalny świata wejściowego i wynikowego.
7. **Zachowanie niezmienionych danych** — obiekty i właściwości nieobjęte operacją, w tym nieobsługiwane klasy i nieznane pola, mają pozostać nienaruszone, o ile format na to pozwala; jeśli nie pozwala, operacja ma się zatrzymać lub jawnie to zgłosić.
8. **Weryfikacja zapisanego świata** — ponowny odczyt wyniku i sprawdzenie poprawności struktury.
9. **Możliwość wycofania zmian** — przywrócenie z kopii zapasowej lub cofnięcie operacji.
10. **Zgodność z wersją silnika** — sprawdzenie, czy wynik odpowiada docelowej wersji (np. Gothic II: Noc Kruka 2.6) i wariantowi formatu.

## Zasady ogólne

- Nigdy nie modyfikuj oryginalnej instalacji ani świata użytkownika w miejscu.
- Operacje muszą wskazywać cel jednoznacznie; nie wolno domyślać się działań destrukcyjnych.
- Gdy zapis się nie powiedzie, oryginał pozostaje nienaruszony.
- Odróżniaj udaną komendę od zwalidowanego świata i od świata sprawdzonego w grze; raportuj je osobno.
- Eksperymenty prowadź w izolacji (`sandbox/`). Nie publikuj zasobów gry, światów, zapisów, logów ani lokalnej konfiguracji.
- Błędy i kroki odzyskiwania zapisuj bez danych uwierzytelniających, danych osobowych i prywatnych ścieżek.
