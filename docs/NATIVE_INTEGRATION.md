# Integracja backendu natywnego (etap 9)

[English version](NATIVE_INTEGRATION.en.md)

Dokument opisuje, jak przyszły backend natywny (wewnątrz procesu Gothica) ma się podpiąć do tego samego interfejsu co backend offline. Uzupełnia [NATIVE_BACKEND_CONTRACT.md](NATIVE_BACKEND_CONTRACT.md). Nie zawiera implementacji ZenGin; `src/native/` pozostaje poza zakresem tej gałęzi.

## Interfejs `IBackend` (`src/offline/backend.hh`)

| Metoda | Znaczenie |
|---|---|
| `name()` | `"offline"` lub `"native"` |
| `execute(request)` | jedno żądanie JSON (protokół 1); zawsze zwraca obiekt odpowiedzi, nigdy wyjątek |
| `catalog()` | wykaz poleceń z parametrami, flagami `experimental` i `requires_edit_session` |
| `supports(cmd)` | czy polecenie jest w wykazie |

`OfflineBackend` opakowuje `CommandApi`. Backend natywny implementuje `IBackend` po swojej stronie i może delegować polecenia niezależne od silnika (np. katalog Daedalus, `diagnose_world` na danych z pliku) do wspólnego kodu.

## Zestaw zgodności `run_conformance`

`run_conformance(backend, world_path, expect_native)` zwraca `{checks, passed, failed, ok}`. Kontrole: kształt katalogu, obecność poleceń podstawowych, kody błędów (`unknown_command`, `invalid_request`, `unsupported_protocol`, `unknown_session`), echo `id`, oraz (gdy podano świat) otwarcie, podsumowanie, `find_vobs`, sesja edycji, odmowa zapisu bez `enabled=true`, zamknięcie.

- `expect_native=false` (offline): polecenia z `reserved_native_commands` muszą zwracać `unsupported_by_backend`.
- `expect_native=true`: te same polecenia muszą być zaimplementowane (`supports`).

Backend natywny jest zgodny, gdy `ok == true` w obu trybach dla odpowiadających mu stron. Test jednostkowy „backend conformance" uruchamia zestaw dla offline.

## Co backend natywny dodaje

Polecenia zarezerwowane (podgląd 3D, kamera, zaznaczanie w widoku, zrzuty ekranu) oraz identyczne formaty identyfikatorów (`vob:N`, `wp:nazwa`, `mat:N`). Zachowanie wspólnych poleceń (batch, undo, walidacja) ma być zgodne z offline; różnice zgłaszamy przez `capabilities`, nie przez ciche odstępstwa.

## Izolacja procesu

CLI offline działa jako nadzorca + proces roboczy (patrz [AI_USAGE.md](AI_USAGE.md)). Backend natywny działa w procesie gry, więc awarię obsługuje inny mechanizm (restart gry); kontrakt odpowiedzi błędów (`worker_crashed`, `worker_timeout`) dotyczy tylko offline.

Status: interfejs i zestaw zgodności — test statyczny/jednostkowy na offline; **brak weryfikacji na backendzie natywnym** (hipoteza).

## Rozszerzenia etapu 10

- `run_conformance` obejmuje teraz realne edycje (dodanie, odczyt, przesunięcie, wsad atomowy z błędem, `undo`/`redo`, `rollback_edit`, błędy `unknown_object` i `no_edit_session`).
- `compare_backends(a, b, świat)` wykonuje ten sam skrypt na dwóch backendach i zwraca różnice (wyniki i kody błędów; id sesji jest normalizowane). Backend natywny ma dawać pustą listę różnic na odczycie i edycji.
- Klient Pythona `examples/agent/zenbridge_client.py` ma transport plikowy dla backendu natywnego: `zenbridge-command.json` (żądanie, zapis atomowy) i `zenbridge-response.json` (odpowiedź z tym samym `id`). To **propozycja**: obecny prototyp wtyczki natywnej używa starszego formatu tekstowego (polecenie w pliku, odpowiedź z błędem jako tekstem; klient normalizuje taki błąd do `{code,message,details}`).
