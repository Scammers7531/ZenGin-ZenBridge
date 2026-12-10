# ZenBridge agent and contributor instructions

## Obowiązkowa zasada językowa

- Polski jest podstawowym językiem projektu i dokumentacji, w tym głównego `README.md`, instrukcji dla użytkowników i agentów, opisów wydań oraz raportów projektowych.
- Nową i aktualizowaną dokumentację przygotowuj najpierw po polsku. Wersje angielskie są opcjonalnymi tłumaczeniami, np. `README_EN.md`, i nie mogą zastępować polskiej wersji głównej.
- W razie rozbieżności pierwszeństwo ma polska wersja. Nie zmieniaj tej zasady bez wyraźnej decyzji właściciela projektu.
- Istniejące anglojęzyczne dokumenty należy stopniowo dostosowywać przy ich aktualizacji. Zasada nie wymaga tłumaczenia identyfikatorów kodu, nazw API ani oryginalnych informacji licencyjnych.

## Project boundaries

- ZenBridge is an independent project, not a fork. Keep its code, architecture, documentation, repository, and version history its own.
- Do not implement editor features, a plugin prototype, or a ZEN writer until the project owner starts that phase.
- Do not settle the architecture, implementation language, build system, or project license without the planned audit and an explicit project decision.
- Treat roadmap items and hypotheses as plans, never as implemented or verified features.
- Keep ZenBridge independent of DevBridge, any particular AI provider, and the author's local machine.

## Research and licensing

- Before implementing a capability, look for existing solutions and document their actual scope, technology, source revision, and license.
- Do not rewrite functioning code without a reason. Do not copy reference code into `src/` during the preparation and audit stages.
- Respect each component's license and redistribution conditions. Preserve notices and provenance for any code that is later approved for adaptation.
- A repository without a license does not grant permission to reuse or redistribute its code. Do not publish locally downloaded references.
- Do not alter source checkouts in `reference/`.

## Game and data safety

- Never modify the original Gothic installation. Use only a local test copy or disposable copies of world files.
- Back up a world before writing over it. Validate proposed operations and resulting files before claiming success.
- Do not launch Gothic or Spacer unless a later task explicitly calls for it.
- Do not publish game files, local backups, generated output, logs, credentials, private paths, or material from other private projects.
- Keep machine-specific paths in ignored local configuration. Prefer relative paths and user-configurable game locations in future code.

## Changes and reporting

- Do not write outside the requested project without authorization. Do not modify DevBridge or another project as part of ZenBridge work.
- Do not add functionality outside the active phase.
- Verify claims with evidence. A successful build alone does not establish that a feature works.
- Document material changes, test results, limitations, and the reasons for important decisions. Update documentation when project status changes.
- Close only processes started for a task; do not terminate unrelated user processes.
- At the end of a task, report completed work, remaining issues, and what was actually verified.
