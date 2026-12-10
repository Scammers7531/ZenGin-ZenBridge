# World-editing safety principles

These are requirements for future implementation; they are not yet enforced by software.

- Never modify a user's original installation or world in place by default.
- Identify the input world unambiguously and write to a copy or create a verified backup before replacement.
- Validate paths, formats, object references, operation bounds, and output before writing.
- Make operations explicit and report intended and completed changes; do not silently infer destructive actions.
- Use atomic or recoverable writes where feasible and retain the original when a write fails.
- Distinguish a successful command from a validated, game-usable world. Runtime verification must be reported separately.
- Keep experiments isolated. Never publish game assets, worlds, private saves, logs, or local configuration.
- Record errors and recovery steps without leaking credentials, personal data, or sensitive paths into public logs.
