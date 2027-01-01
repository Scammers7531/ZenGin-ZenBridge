# Naprawa światów edytowanych w RC1 i RC2

[English version](REPAIR_RC_WORLDS.en.md)

ZenBridge 1.0.0-rc.1 i 1.0.0-rc.2 zapisywały nowym obiektom z modelem `.3DS` klasę wizualizacji `zCMesh`. Silnik oczekuje `zCProgMeshProto`. Wersja 1.0.0-rc.3 wykrywa takie obiekty i je naprawia.

## Czy to dotyczy Twojego świata

Tak, jeśli w RC1 albo RC2 zrobiono cokolwiek z tej listy i zapisano świat:

- utworzono obiekt z modelem `.3DS` (`add_object`, także w `batch`, `scatter_objects`, `populate_region`, `changeset_apply`);
- zmieniono obiektowi wizualizację na `.3DS`;
- skopiowano obiekt utworzony wcześniej w ten sposób. Kopia przejmowała wadę.

Obiekty istniejące w oryginalnym świecie i ich kopie są poprawne. Sam zapis świata bez takich zmian też niczego nie psuł.

## Objawy

Zależą od tego, jak uruchomiono grę:

| Uruchomienie | Co widać |
|---|---|
| bez dziennika silnika | świat się wczytuje, błąd nie zostawia śladu |
| `-zlog:5,s` i podobne | gra zatrzymuje się na oknie „Error-Message” przy pierwszym takim obiekcie |

Treść błędu: `class from file does not match class from 'objectUseThis', file: zCMesh, obj: zCProgMeshProto`.

## Naprawa

Pracuj na kopii. Program nigdy nie nadpisuje pliku źródłowego, ale kopia ułatwia porównanie.

1. Zainstaluj RC3 w **nowym folderze** i otwórz świat:

   ```json
   {"command": "open_world", "params": {"path": "D:/mod/MOJSWIAT.ZEN"}}
   ```

   Pole `visual_class_mismatches` podaje liczbę wadliwych obiektów. Gdy go nie ma, świat jest pod tym względem dobry i nie trzeba nic robić.
2. Opcjonalnie zobacz, które to obiekty:

   ```json
   {"command": "diagnose_world", "params": {"limit": 1000}}
   ```

   Szukaj kodu `visual_class_mismatch`.
3. Napraw wszystkie naraz. To jedna zmiana, którą cofa `undo`:

   ```json
   {"command": "repair_world", "params": {"codes": ["visual_class_mismatch"]}}
   ```

   Zmienia się tylko klasa wizualizacji. Nazwa modelu, położenie i pozostałe pola zostają.
4. Zapisz pod nową nazwą. W odpowiedzi nie powinno być pola `visual_class_mismatches`, a `verified` ma być `true`:

   ```json
   {"command": "save_world", "params": {"name": "MOJSWIAT_NAPRAWIONY"}}
   ```

5. Sprawdź świat w grze. Potrzebna jest [kopia gry z wtyczką](INSTALLATION.md):

   ```json
   {"command": "engine_load_check"}
   ```

   Polecenie wczytuje w grze dokładnie ten plik, który właśnie zapisano. Inny plik wskaż przez `path`. Sprawdzany plik i zapisy gry zostają bez zmian.

   | `status` | Znaczenie |
   |---|---|
   | `passed` | jedyny dobry wynik (`"ok": true`): świat się wczytał, dziennik silnika działał i nie ma w nim błędów |
   | `failed` | silnik zgłosił błąd, pokazał okno błędu albo nie wczytał świata; zobacz `engine_errors`, `dialogs` i `reason` |
   | `unverified` | zabrakło dowodu, np. dziennik nie działał; przyczyna jest w `unverified`. To nie znaczy, że świat jest dobry. Zamknij inne programy zSpy i powtórz |

   Przed dodaniem pliku do moda porównaj jego sumę SHA-256 z polem `file.sha256`. Oryginalne światy Gothic II nie zgłaszają żadnego błędu, więc każdy wpis warto wyjaśnić.

Bez kopii gry wykonaj kroki 1–4, a potem wczytaj świat w swojej grze uruchomionej z `-zlog:5,s`.

## Jeśli zostaniesz przy RC2

Nowe obiekty twórz przez skopiowanie podobnego obiektu z **oryginalnego** świata (`duplicate_object` albo `copy_from_world`), a modelu kopii nie zmieniaj. Nie kopiuj obiektów utworzonych w RC1 lub RC2.

## Gdy coś się nie zgadza

Zgłoś [problem na GitHubie](https://github.com/Scammers7531/ZenGin-ZenBridge/issues) i podaj wynik `engine_load_check`, wersję ZenBridge oraz parametry uruchomienia gry. Nie dołączaj plików gry ani cudzych światów.
