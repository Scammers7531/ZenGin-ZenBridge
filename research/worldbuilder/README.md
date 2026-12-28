# WorldBuilder: kod eksperymentalny

[English version](README.en.md)

Prototyp z etapu 1 ZenBridge 1.5. **To nie jest część programu:** nie ma go w API, CLI ani GUI, a interfejsy mogą się zmienić. Wyniki: [eksperymenty](../../docs/worldbuilder/EXPERIMENTS.md).

## Uruchomienie

Potrzebne są: konfiguracja `config/local.zenbridge.json` (jak w [APP.md](../../docs/APP.md)), a do prób w grze kopia testowa Gothic II NK z wtyczką **zbudowaną z tej gałęzi** (`engine_hero_walk turn_first`).

| Skrypt | Gra | Co robi |
|---|---|---|
| `tests/test_generators.py` | nie | testy generatorów: szczelność, determinizm, kontrole ujemne |
| `gen_check.py 11 12` | nie | plany wysp dla podanych ziaren i lista problemów |
| `e1_knowledge.py <katalog ZEN>` | nie | biblioteka wiedzy z lokalnych światów |
| `e2_island.py --seed 11` | tak | cała wyspa: kompilacja, zapis, klatki, przejścia |
| `e5_clearance.py` | tak | tor pomiarowy: szerokość, wysokość, schody |
| `e6_model.py` | tak | proceduralny model jako `.MRM` |
| `e7_rebuild.py` | tak | okno w istniejącym murze OLDWORLD |
| `e8_transplant.py` | tak | budynek przeniesiony do nowego świata |
| `e9_variants.py` | tak | cztery stany jednego domu |
| `e10_scale.py` | tak | czas kompilacji a liczba trójkątów |
| `e11_offline.py <świat>` | nie | auto-WayNet, pędzel przez API, różnice siatek |
| `e12_brush.py` | nie | pędzel z indeksem wierzchołków |

Wyniki trafiają do `build/worldbuilder/`, a światy do `sandbox/zenbridge/saves/`. Oba katalogi są poza Git. Nie uruchamiaj dwóch prób w grze naraz ani dwóch programów z tym samym katalogiem danych.
