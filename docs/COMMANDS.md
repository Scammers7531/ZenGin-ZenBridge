# Interfejs poleceń

Backend offline: JSON (`{"command","params","id"}` → `{"ok","result"|"error"}`), protokół 1. Pełny, generowany wykaz 126 poleceń z parametrami: [COMMANDS_OFFLINE.md](COMMANDS_OFFLINE.md); maszynowo: `zenbridge-offline --catalog` lub polecenie `capabilities`. Kontrakt wspólny z backendem natywnym: [NATIVE_BACKEND_CONTRACT.md](NATIVE_BACKEND_CONTRACT.md). Użycie przez agentów: [AI_USAGE.md](AI_USAGE.md).
