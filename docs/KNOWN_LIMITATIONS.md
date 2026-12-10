# Known limitations and open issues

- ZenBridge has no implementation; all editor features remain planned.
- The ZEN variants, parser/writer coverage, engine constraints, and correctness criteria have not been audited.
- The local Gothic copy contains SystemPack-related files; Union itself was not detected in the checked paths.
- `_work` includes only three preset ZEN files identified during the initial scan; full source worlds were not found there.
- The reference repositories have not received a full code, dependency, license, or redistribution audit.
- AST World Editor and the community UnionProject showed no root license file in the initial check; their code must not be reused or redistributed without permission.
- Local build tools such as Visual Studio/MSVC, CMake, Python, and GitHub CLI were not found on PATH. Their absence elsewhere was not exhaustively confirmed.
- No public ZenBridge repository was created or pushed yet because the browser sign-in page requires user authentication and no GitHub write action is exposed by the connected API.
- No complete distribution, installation, auto-detection, update, uninstall, backup, or rollback mechanism exists.
