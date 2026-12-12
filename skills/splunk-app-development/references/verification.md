# Implementation verification

On 2026-12-11 the authoring and local inspection commands produced the following results using Splunk AppInspect 4.4.1. Each row identifies one actual release archive. New projects, rebuilt dependencies or modified source require their own inspection.

| Fixture | Archive SHA-256 | Failures / errors / future failures | Warnings |
|---|---|---|---:|
| Parsing | `9cbb5628d2f8d6165a487e4ecc7b215769feef5b1dfa0e1274ec16340837f65b` | 0 / 0 / 0 | 0 |
| Dashboard Studio | `ce6926d852b9a35dc0ad488db1e7475f3e275b23a67fc025b67bf8d107d470ec` | 0 / 0 / 0 | 0 |
| SPL2 module | `b611438c26ce2347c23282927e793bca3ced426ae5181660925d60f3039e5836` | 0 / 0 / 0 | 1 |
| UCC modular input | `2e07c2241c2ca60ae3a7a3a40730bfa2718e6c1d8dfd7c68706ddb2a0f3f27de` | 0 / 0 / 0 | 15 |
| Enterprise-only dashboard | `cc2d01d769363642002503a77c4ec2d3b1a9716ddd0e84467c9ce332a4ac48f4` | 0 / 0 / 0 | 0 |

The UCC generator 6.6.1 initialized, built and packaged the add-on. Using only the libraries shipped in the unpacked archive, the SDK fixture check parsed modular-input XML, emitted cursors 0 and 1 independently for each of two inputs, and emitted zero events for the disabled input. The same unpacked archive passed this check under the embedded Python 3.13 interpreter in Splunk Enterprise 10.6.0.5 on Linux/amd64. Both runs used an in-memory checkpoint service. The UCC warnings include generated web components and legacy templates, bundled library findings, TLS review and Victoria tier placement. Review the detailed current report before release. The SPL2 warning flags use of SPL2. The three dual-target packages built without UCC recorded one skipped manifest-ID check each because they omit app.manifest. The archive validator and AppInspect verified their packaged app.conf identities.

On Linux/amd64 Splunk Enterprise 10.6.0.5 build 86587d4e3b27, btool resolved the parsing TA's props and transforms from its installed directory. The packaged dashboard table's search ran in the offline Enterprise search engine and returned exactly one row with `status=starter`. These tests provide configuration and search evidence. End-to-end ingestion, browser rendering, module registration, KV Store persistence, target topology and Cloud behavior require a running deployment.

The hosted AppInspect, ACS and Splunkbase workflows have mocked HTTP contract tests. Live uploads, installations and public submissions remain operator-qualified actions.
