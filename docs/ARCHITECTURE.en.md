# Architecture

[Wersja polska](ARCHITECTURE.md)

Public Beta: `src/app/` (Python standard library) exposes the unified JSON API, manages sessions and routes operations to the C++20/ZenKit offline backend (`src/offline/`) or x86 Union plugin (`src/native/`) in a separate Gothic II copy. Own code MIT; third-party licenses preserved. See [APP.en.md](APP.en.md) and [known limitations](KNOWN_LIMITATIONS.en.md). Geometry compilation remains a goal, not a feature. The [Polish version](ARCHITECTURE.md#historyczna-architektura-i-decyzje-2026-12-11) preserves historical research, hypotheses and architecture decisions.
