# Architecture

[Wersja polska](ARCHITECTURE.md)

State of 1.0.0-rc.2: `src/app/` (Python standard library) exposes the unified JSON API, manages sessions and routes operations to the C++20/ZenKit offline backend (`src/offline/`) or x86 Union plugin (`src/native/`) in a separate Gothic II copy. Own code MIT; third-party licenses preserved. See [APP.en.md](APP.en.md) and [known limitations](KNOWN_LIMITATIONS.en.md). Geometry, BSP and lighting are compiled by the original engine through the plugin. The [Polish version](ARCHITECTURE.md#historyczna-architektura-i-decyzje-2026-12-11) preserves historical research, hypotheses and architecture decisions.
