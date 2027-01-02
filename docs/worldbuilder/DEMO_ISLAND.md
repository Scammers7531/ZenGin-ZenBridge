# WorldBuilder Demo Island

[English version](DEMO_ISLAND.en.md) · [Roadmapa](ROADMAP.md) · [Eksperymenty](EXPERIMENTS.md)

Oficjalny świat demonstracyjny ZenBridge 1.5: wyspa wygenerowana z ziarna 11. Decyzja właściciela z 2026-12-28, potwierdzona 2027-01-02. Pozostałe ziarna służą do testów i do sprawdzania, czy generator jest uniwersalny.

**Cel:** opcjonalna, samodzielna modyfikacja do Gothic II Noc Kruka, wydana razem z ZenBridge 1.5. Gracz nie potrzebuje ZenBridge. Do premiery paczki nie publikujemy.

## Zasady

1. **Ulepszenia tylko przez generator.** Nowa wersja powstaje z tego samego ziarna i nowszych, uniwersalnych algorytmów. Nie poprawiamy wyspy ręcznie. Jedyny dodatek to skrzynia z pochodniami przy starcie.
2. **Każda poprawka jest sprawdzana także na innych, nieużywanych ziarnach.** Wyspa jest wizytówką, a nie celem optymalizacji.
3. **Wersji nie usuwamy**, także przy porządkowaniu dysku. Każda ma wpis w [demo-island.json](demo-island.json): parametry, commit generatora, odcisk planu i sumy plików.
4. **Paczka zawiera tylko świat, plik `.ini` i instrukcję.** Modele, tekstury, dźwięki i skrypty gra bierze z instalacji gracza.

5. **Bez kolejnych wersji pośrednich dla właściciela** (decyzja z 2027-01-02). Następna paczka to wersja ostateczna, przekazana przy premierze 1.5. Do tego czasu ziarno 11 sprawdzamy tylko sami.

## Wersja ostateczna

Powstaje po ukończeniu pełnej roadmapy 1.5, z tego samego ziarna i gotowego generatora. Warunki:

- **Wszystkie możliwości generatora:** zamek, kopalnia, wyposażone budynki, warsztaty, sekrety, przedmioty, interaktywne mechanizmy, kompletny WayNet i to, co jeszcze dojdzie z roadmapy.
- **Grywalność:** w grze przechodzą wszystkie trasy, każdy przedmiot da się podnieść, każdy obiekt użyć, a każdy sekret znaleźć; `engine_load_check` daje `passed`.
- **Zwykły Gothic II bez ZenBridge:** wczytanie, przejście głównej trasy, zapis i wczytanie gry.
- **Jakość wizualna całej wyspy**, a nie wybranych miejsc: zrzuty porównane z oryginalnymi lokacjami, bez dziur, wiszących obiektów i pustych przestrzeni.
- **Porównanie z wersjami 1–3:** te same ujęcia i liczby obok siebie.

## Wersje

| Wersja | Generator | Stan |
|---|---|---|
| demo-1 (2026-12-28) | 6, commit `8a4a3cd` | pierwotna, zwiedzona przez właściciela; zachowana lokalnie w dwóch kopiach |
| demo-2 (2026-12-29) | 9, commit `f478d06` | pośrednia: morze tylko poza lądem, ale krótka mgła |
| demo-3 (2026-12-29) | 10, commit `dde958d` | ostatnia pośrednia: morze (E24) i mgła (E26) poprawione |
| **ostateczna** | po ukończeniu roadmapy 1.5 | zaplanowana na premierę |

Plan demo-1 odtworzono z tego commita: odcisk SHA-256 jest ten sam. Skompilowany plik świata nie musi być identyczny co do bajtu, bo kompiluje go silnik gry.

## Uwagi właściciela po spacerze (demo-1)

Ocena: mapa wystarczająco duża i ciekawa na podstawę niewielkiej modyfikacji. Do poprawy w generatorze:

- **Woda.** Przyczyna znana: tafla morza leży także pod lądem i przecina piwnicę, więc kompilator przypisał całe morze do tej piwnicy. Stąd woda w piwnicy i brak wody na brzegu. **Poprawione w generatorze 9** i sprawdzone w grze na tym ziarnie ([E24](EXPERIMENTS.md)), od demo-2.
- **Dziury w świecie.** W trakcie badania. Skan z góry i przelot kamery nie znalazły dziur w gruncie; pierwsze podejrzenie to odsłonięte dno po zniknięciu morza (poprawione, do potwierdzenia spacerem). Drugi kandydat: kawałki gór wiszące za krótką mgłą, poprawione w demo-3 ([E26](EXPERIMENTS.md)).
- **Prosta architektura i otoczenie.** Więcej typów budynków i detali, bogatsze otoczenie.

## Odtworzenie

Nową wersję buduje, sprawdza i pakuje `python scripts/app/build_demo_island.py <numer>`. Starszą odtworzysz ręcznie:

1. Pobierz commit generatora z tabeli.
2. `new_world`, potem `wb_plan` ze `spec` z pliku JSON. Porównaj `sha256` planu.
3. `wb_apply` z podanym oświetleniem, potem zmiany z `manual_changes`, `save_world` i `mod_build`.
