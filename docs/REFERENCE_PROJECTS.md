# Reference projects

These are research leads, not approved dependencies. The local source checkouts in `reference/` are excluded from Git. Commit IDs below identify the revisions downloaded for this preparation stage. They are shallow local checkouts and should be re-fetched from the listed upstream before a later audit. No reference code has been copied into `src/` or published in ZenBridge.

## Initial review

| Project | Upstream | Purpose and technology | Revision | License/reuse status | Initial relevance |
|---|---|---|---|---|---|
| SpacerNET_Union | [postm1/SpacerNET_Union](https://github.com/postm1/SpacerNET_Union) | C++ Union plugin/backend for Spacer.NET, Gothic II | `5b83682d65c322ad6478383aed7670026f9ba881` | Upstream `LICENSE.md` is MIT; preserve notice and review bundled/custom dependencies separately. | High: engine integration, communication and editor operations. Not a ZenBridge base/fork. |
| SpacerNET_Interface | [postm1/SpacerNET_Interface](https://github.com/postm1/SpacerNET_Interface) | C# frontend plugin for Spacer.NET; communicates with its backend | `d5dac5bbf858b69cb69c82be35c41a27e4d5f08e` | Upstream `LICENSE.md` is MIT; preserve notice and review dependencies separately. | High: editor interaction model and operation flow. |
| ZenKit | [GothicKit/ZenKit](https://github.com/GothicKit/ZenKit) | C++ reimplementation/parsers and data structures for ZenGin formats; bindings exist for other languages | `b2fb9e190ba81fa7bc8a2ac6cefe8083623d8d89` | Upstream identifies MIT. Verify the exact checked-out license and transitive dependencies before any reuse. | High: format parsing and data model; writing/editing coverage must be audited. |
| AST World Editor | [Siemekk/AST-World-Editor](https://github.com/Siemekk/AST-World-Editor) | Unfinished C++ world-editor/plugin experiment for Gothic I/II | `dfb5e3aeeb841cc2cf0245fa0dfd3f4aa974ca05` | No license file in the checked-out root; no reuse or redistribution permission assumed. | Medium: historical implementation ideas only; incomplete and licensing unclear. |
| Phoenix Studio | [GothicKit/phoenix-studio](https://github.com/GothicKit/phoenix-studio) | Command-line tools for inspecting/converting Gothic files; uses ZenKit | `016bef00bcb1717eee8882b5990efce9129cd186` | Upstream `license.md` is MIT; preserve notice and review bundled/dependency terms separately. | High for inspection/conversion workflows; not a world editor. |
| UnionProject | [Gratt-5r2/UnionProject](https://github.com/Gratt-5r2/UnionProject) | Community ready-made Union plugin project/template for multiple Gothic engine targets | `4ae1fc51bd962e72ed2a0b1d3da92084517db996` | No license file in the checked-out root; no reuse or redistribution permission assumed. Not the official Union SDK. | Useful as a lead to SDK setup and plugin organization only. |

## Union SDK

The Union SDK is described by the Gothic Modding Community as a community SDK for ZenGin plugins, distributed through its installer/resource-management tooling. No official source repository or installed SDK was identified during this preparation stage. `UnionProject` above is a community template, not the SDK itself. See the [GMC Union documentation](https://gothic-modding-community.github.io/gmc/zengin/union/) and [SDK getting started guide](https://auronen.cokoliv.eu/gmc/zengin/union/sdk/getting_started/).

## Additional leads

- [gothicuef/gothic-api](https://github.com/gothicuef/gothic-api): Gothic/ZenGin declarations and address data used by Union plugins; also referenced by the local DevBridge's public submodule configuration. Inspect its license and exact revision in a later audit.
- [GothicKit/phoenix-shared-interface](https://github.com/GothicKit/phoenix-shared-interface): C bindings around ZenKit, potentially useful for language interoperability.
- [OpenGothic](https://github.com/Try/OpenGothic): an open-source reimplementation of the game engine; useful for format and behavior research, but not a direct world-editor dependency.

## Audit cautions

Repository metadata, README statements, and license badges are preliminary signals. A full audit must inspect all files, submodules, bundled assets, history, dependencies, and redistribution terms. A missing license means do not copy, modify, or redistribute the code. No reference material is a current ZenBridge dependency.

## Preliminary license notes

- The checked-out SpacerNET_Union, SpacerNET_Interface, ZenKit, and Phoenix Studio roots contain MIT license texts. MIT generally permits use, modification, and redistribution, including commercial distribution, provided the copyright and permission notice accompanies copies or substantial portions and the warranty/liability disclaimer is retained. The exact upstream text must be preserved if code is ever approved for adaptation.
- The checked-out AST World Editor and UnionProject roots contain no license file. Their code is not approved for reuse, modification, or redistribution unless the copyright holders grant permission.
- The Union SDK's source, package terms, and redistribution rights were not established. Do not bundle SDK files based on availability through a manager.
- Potential conflicts include unlicensed source, different licenses in transitive dependencies, bundled assets/data with separate rights, and an eventual ZenBridge license that may impose incompatible conditions. Audit every dependency and asset before choosing ZenBridge's license.
- No external code is currently incorporated, so `THIRD_PARTY_NOTICES.md` records that none is distributed. Gothic installation files and game worlds also remain local and excluded; their presence on a developer machine does not authorize redistribution.
