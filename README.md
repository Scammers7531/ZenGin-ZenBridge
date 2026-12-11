# ZenBridge

[English version](README_EN.md)

**Narzędzie do edycji światów Gothica i ZenGina oraz automatyzacji pracy agentów AI.**

ZenBridge to niezależny projekt przygotowywany z myślą o agentach AI i modderach, którzy będą analizować, tworzyć i edytować światy Gothica. Pierwszym celem jest Gothic II: Noc Kruka. Projekt nie jest forkiem Spacer.NET i na tym etapie nie jest jeszcze edytorem. Repozytorium zawiera obecnie dokumentację i materiały przygotowawcze.

## Stan projektu

**Etap przygotowawczy. Nie zaimplementowano ani nie zweryfikowano funkcji edytora, interfejsu poleceń ani zapisu ZEN.** Szczegółowy audyt istniejących narzędzi i decyzja architektoniczna są zaplanowane na później. Projekt nie ma jeszcze wybranej licencji. Publiczna widoczność repozytorium sama w sobie nie daje prawa do ponownego wykorzystania kodu. Zobacz [stan projektu](docs/PROJECT_STATUS.md), [znane ograniczenia](docs/KNOWN_LIMITATIONS.md) i [notatki licencyjne](docs/DECISIONS.md).

## Wizja

ZenBridge ma docelowo udostępniać agentom AI i modderom niezawodne, udokumentowane narzędzia z przewidywalnym interfejsem, niezależnym od konkretnego dostawcy AI i lokalnego środowiska autora. Planowany zakres może obejmować strukturę świata i edycję VObów, WayNet, walidację, bezpieczny zapis, kopie zapasowe i cofanie zmian. Są to cele, a nie dostępne funkcje. Więcej informacji znajduje się w [wizji projektu](docs/PROJECT_VISION.md) i [planie funkcjonalności](docs/FEATURES.md).

## Wymagania środowiska użytkownika

Planowane środowisko bazowe dla użytkownika gotowego wydania obejmuje Gothic II: Noc Kruka 2.6, pełny G2MDK 2.6 oraz aktualizację G2MDK 2.6a. To wymaganie projektowe; ZenBridge nie ma jeszcze wydania ani zweryfikowanego instalatora. Wymagania Union zostaną ustalone po audycie architektury. Użytkownik gotowego wydania nie powinien potrzebować kompilatora ani SDK. Narzędzia deweloperskie opisano w [dokumentacji środowiska](docs/ENVIRONMENT.md).

## Obecna zawartość

- Dokumentacja wizji, wymagań, planu, decyzji, bezpieczeństwa i przyszłej obsługi użytkownika w [`docs/`](docs/).
- Lokalna kopia testowa Gothica w `game/` i lokalne kopie repozytoriów źródłowych w `reference/`. Git celowo je pomija; nie wolno ich redystrybuować.
- Na tym etapie brak kodu ZenBridge i dołączonych zależności zewnętrznych.

## Przenośność i pliki gry

Współtwórcy powinni korzystać z własnej instalacji Gothica. Ścieżki gry należy konfigurować lokalnie; nie wolno wpisywać do publicznego kodu ani dokumentacji ścieżek konta Windows, pulpitu lub instalacji autora. Nie modyfikuj oryginalnej instalacji gry. Pracuj na kopiach tymczasowych i wykonuj kopię świata przed jego zmianą. Lokalne katalogi `game/`, `reference/`, `backups/`, `build/` i `logs/` są pomijane przez Git.

## Współtworzenie

Przed zgłoszeniem zmian przeczytaj [AGENTS.md](AGENTS.md), [CONTRIBUTING.md](CONTRIBUTING.md) i [zasady bezpieczeństwa](docs/SAFETY.md). Przed implementacją sprawdź istniejące rozwiązania oraz ich licencje. Zachowuj informacje o autorach i pochodzeniu kodu. Nie kopiuj kodu o niejasnych warunkach ponownego użycia. Nie ustalono jeszcze docelowej architektury, języka implementacji, systemu budowania ani licencji projektu.

## Licencja

**Licencja projektu nie została wybrana.** Nie zakładaj, że wolno używać, modyfikować lub redystrybuować ten projekt ani lokalne materiały referencyjne. Decyzja zostanie podjęta po planowanym audycie licencji.

## Język

Polski jest podstawowym językiem projektu. Dokumentacja i materiały dla użytkowników oraz agentów AI są przygotowywane przede wszystkim po polsku. Wersje angielskie są opcjonalnymi tłumaczeniami. W razie rozbieżności pierwszeństwo ma wersja polska. [Wersja angielska README](README_EN.md).
