---
title: "About"
description: "Who writes here and the principles behind the tools."
---
I'm Wasaf Abbasi. I work on Windows endpoints, identity, certificates and the operational plumbing around them, and I publish the tools I wish I had as open source on [GitHub](https://github.com/Abbasi26). The [project pages](/projects/) describe each tool in depth: the problem, how it works, the standards it maps to, how it is tested and where it stops.

## Principles

The tools share a few rules. Each one below is backed by the READMEs, code and tests of the eight repositories listed on this site; the project pages give the details per tool.

- **Read-only first.** Anything that changes a system or sends data needs an explicit switch. endpoint-quorum never requests a write scope. grundschutz-check has no command that applies remediation, and its remediation text is only text. secure-app-factory makes downloads of tooling, smoke tests, Intune upload and pin writing separate switches. patchorder writes a file only with `--output`, `--write` or `--save-state`. specfreeze writes a repair to `preview/` until you pass `--apply`. certclock posts a webhook only with `--send`. logsieve and runbook-rehearsal do not change what they inspect, and runbook-rehearsal parses scripts without running them.
- **Evidence over claims.** Reports cite their sources and mark what is unverified. grundschutz-check marks every mapping from a BSI requirement to a Windows setting as `verified` or `unverified` and lists what a pass does not prove. patchorder prints the arithmetic behind every priority and answers "not decided" when a version cannot be compared safely. logsieve cites a public source for each error code and marks uncertain meanings. endpoint-quorum shows the value from each console and the confidence of every device match.
- **Privacy by default.** Identifiers are pseudonymised or fingerprinted where reports might be shared. logsieve replaces hostnames, users, IP addresses, SIDs and GUIDs with stable tokens and keeps the mapping in an encrypted local vault. endpoint-quorum offers `-Redact` for reports. patchorder never sends the inventory to a model. grundschutz-check's baseline comparison warns when a report comes from a different host fingerprint. Where a README states it, there is no telemetry.
- **Try before you trust.** Each repository has a one-command offline demo with fictional data: `Invoke-Quorum -Demo`, `-Demo` on the secure-app-factory and grundschutz-check scripts, and `demo` in logsieve, certclock, patchorder, rehearse and specfreeze. Test suites avoid real tenants and the internet: patchorder blocks sockets, certclock talks only to `127.0.0.1`, specfreeze uses a fake provider, and endpoint-quorum's tests never sign in.
- **Say what is not built.** The README and `ROADMAP.md` of each repository say what is not built yet, and each roadmap lists good first issues.
- **Keep the supply chain boring.** All eight repositories run gitleaks and zizmor in CI, GitHub Actions are pinned to commit hashes, and the PowerShell and Python tools are linted with PSScriptAnalyzer and ruff.

Checked against the repositories on 5 December 2026. If a repository has drifted from what is written here, that is a bug in this site: please open an issue.

## Contributing

Issues, ideas and pull requests are welcome in any of the repositories. All eight are MIT licensed, and each `ROADMAP.md` has small first issues with the tests they need.

New posts are in the [RSS feed](/index.xml).
