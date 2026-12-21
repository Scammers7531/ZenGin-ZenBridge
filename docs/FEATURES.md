# Funkcjonalności i zakres docelowy

[English version](FEATURES.en.md)

Aktualnie dostępne funkcje Public Beta: [README.md](../README.md), [APP.md](APP.md), [macierz zgodności](SPACER_PARITY_MATRIX.md). Poniższy katalog to historyczny zakres docelowy, a nie aktualny spis działających komend.

> To jest katalog zakresu docelowego; co działa w Public Beta, podaje [macierz zgodności](SPACER_PARITY_MATRIX.md). Uwaga z 2026-12-12: część pozycji jest zrealizowana w backendzie offline (testy syntetyczne) — lista i statusy: [HANDOVER_PL.md](HANDOVER_PL.md) §3 oraz [macierz zgodności](SPACER_PARITY_MATRIX.md). Poniższa lista pozostaje listą celów, nie deklaracją zgodności.

Każda pozycja to **planowana możliwość**, a nie zaimplementowana funkcja. Wykonalność techniczna wielu pozycji nie jest jeszcze potwierdzona. Kierunek: [PROJECT_VISION.md](PROJECT_VISION.md). Gdzie to możliwe, funkcje mają pochodzić z integracji istniejących narzędzi (ZenKit, SpacerNET_Union, Phoenix Studio, Union/Gothic API, ZenGin), a nie z implementacji od podstaw.

Wszystkie funkcje — w tym kamera, podgląd, zaznaczanie i zrzuty ekranu — muszą być **dostępne programowo** przez jednolity interfejs ZenBridge.

## Dane świata

- Otwieranie i inspekcja plików ZEN; raport struktury i wariantu formatu.
- Tworzenie i zapis światów z bezpiecznym procesem zapisu i walidacją.
- Import/eksport fragmentów, scalanie światów, kompilacja świata i światła (natywnie).

## VOby i klasy specjalne

- Wyszukiwanie i filtrowanie; dodawanie, usuwanie, kopiowanie, przesuwanie, obracanie, grupowanie, edycja właściwości.
- Hierarchia, zasoby wizualne, właściwości specyficzne dla klas.
- Triggery, movery, światła, dźwięki, strefy muzyki i środowiska, przedmioty, pojemniki, drzwi, obiekty interaktywne.
- Dopasowanie położenia do powierzchni, sprawdzanie kolizji.

## WayNet i nawigacja

- Inspekcja i walidacja WayNetu; tworzenie, usuwanie, przesuwanie, zmiana nazw i łączenie waypointów.
- Tworzenie i edycja freepointów; raport problemów nawigacyjnych.

## Graficzny podgląd 3D (wymaganie fundamentalne)

- Renderowanie świata 3D silnikiem ZenGin (preferowane).
- Programowe sterowanie kamerą: swobodny ruch, ustawienie na obiekcie lub współrzędnych.
- Zrzuty ekranu na żądanie, zwracane programowo.
- Podświetlanie obiektów, wizualizacja granic (bounding box), WayNetu i freepointów.
- Podgląd modeli i zasobów.
- Obserwowanie zmian wykonywanych przez agenta; informacje o wybranym obiekcie.
- Historia operacji, błędy i stan edytora.
- Ręczna obsługa — funkcja dodatkowa; pełne GUI Spacera nie jest wymagane.

## Dane dla agentów

- Współrzędne i właściwości obiektów, hierarchia świata, geometria.
- Odległości, kolizje, powierzchnia pod obiektem.
- Wyniki walidacji i raporty wykonanych zmian.
- Opisy możliwości i schematy poleceń czytelne maszynowo.

## Automatyzacja i bezpieczeństwo

- Walidowane operacje pojedyncze i masowe, raporty operacji.
- Kopia zapasowa przed zapisem, możliwość odzyskania danych, cofanie tam, gdzie to wykonalne, czytelne błędy.
- Jawne cele i przewidywalne wyniki; ochrona przed przypadkowym nadpisaniem (zob. [SAFETY.md](SAFETY.md)).

## Cele dostarczania

Publiczne źródła, powtarzalny build, wydania, wykrywanie instalacji gry, kontrola instalacji, udokumentowane polecenia, przykłady, informacje o zgodności, aktualizacje i deinstalacja. Własny system wersjonowania ZenBridge. Obecnie niezaimplementowane.

## Poza zakresem 1.0

Autorskie możliwości ZenBridge wykraczające poza integrację istniejących narzędzi — po zbudowaniu solidnej podstawy.
