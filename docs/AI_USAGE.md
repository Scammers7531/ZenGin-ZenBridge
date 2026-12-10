# AI-agent usage goals

This document describes intended future usage. ZenBridge is not currently executable by an AI agent.

## Design requirements

- Expose a stable and documented local interface that any terminal-capable agent can use.
- Publish machine-readable capability and input descriptions, validation outcomes, operation identifiers, and structured reports.
- Keep decision-making with the agent/user and world-editing mechanics in ZenBridge.
- Avoid dependencies on Codex, Claude Code, Gemini CLI, any model, cloud service, or vendor API.
- Make read/write boundaries explicit. Writes should identify the target world, proposed changes, backup behavior, and validation results.
- Provide actionable errors and clear distinction between unsupported, invalid, failed, and successful operations.

## Future agent workflow

An agent should read the user and safety documentation, locate/configure the user's own Gothic installation, inspect a world, propose changes, validate them, apply approved operations on a copy, and report the exact outcome. This workflow is aspirational and has not been implemented.
