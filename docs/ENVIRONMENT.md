# Development environment

Environment check performed on 2026-12-10. This is a snapshot, not a list of mandatory final requirements.

| Tool/component | Observed status |
|---|---|
| Git | Available on PATH; `git version 2.56.0.windows.4`. |
| GitHub CLI (`gh`) | Not found on PATH. The connected GitHub integration can read account/repository information; creating a repository or pushing through it was not available via the exposed tool API. |
| PowerShell | PowerShell 7.7.0 available. |
| Node.js | Available in the Codex runtime at a managed path; not established as a project dependency. |
| Visual Studio / MSVC / MSBuild | Not found on PATH; `vswhere.exe` was not found at the standard Visual Studio Installer path. Installation status was not exhaustively checked. |
| CMake | Not found on PATH. |
| Python | `python`/`py` not found on PATH. |
| Clang | `clang`/`clang++` not found on PATH. |
| .NET SDK | `dotnet` not found on PATH. |
| Union SDK | No installed SDK or SDK-specific files were identified in the checked Gothic installation. |
| ZEN analysis tools | No standalone ZEN parser/inspector was found on PATH. Spacer2.exe exists in the source installation; it was not run. |

No software was installed. Tool absence from PATH does not prove that no copy exists elsewhere on the machine. Recheck using the final build approach after architecture research; no language or build system is selected now.
