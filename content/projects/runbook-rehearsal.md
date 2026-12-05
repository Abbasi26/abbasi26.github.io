---
title: "runbook-rehearsal"
description: "Dry-run checks that show when a written incident or operations runbook has gone stale, with a maturity report for NIS2, ISO 27001 and BSI IT-Grundschutz conversations."
repo: "runbook-rehearsal"
lang: "Python"
area: "Operations and developer tooling"
version: "0.2.0"
image: "/images/runbook-rehearsal.png"
post: "/posts/runbook-rehearsal-dry-run-your-runbooks"
weight: 70
---
## The problem

People still keep the 03:00 procedure in a YAML or wiki page: who to call, which host to look at, which script to read, which share to restore. Those references rot quietly. The README's fictional finance-share procedure was last reviewed on 1 June 2025 and still tells the on-call person to use a retired pager and the number `12345`, to open TCP 445 on a host that refuses it, to follow a restore note that is gone from the folder and to read a script that no longer parses.

`rehearse demo` loads that procedure plus a maintained Linux procedure and an overdue backup-catalog procedure and prints the rot: scores of 100.0 (Maintained), 71.7 (Drifting) and 36.3 (Stale), an overall 69.3, and the failed checks behind them. The demo is offline; nothing is probed and nothing is executed.

## Who it is for

Operations teams and incident coordinators who keep runbooks as files in a repository, and who need to show a reviewer that written procedures and their references are still maintained. It works for Windows and Linux operations runbooks, the procedures a person follows, not automation jobs.

## How it works

1. **Write the procedure as YAML.** `schema/runbook.schema.json` (JSON Schema draft 2020-12) requires `schemaVersion: "1.0"`, an id, title, summary, `execution: observe-only`, an owner, a service, a severity, a review block, at least one contact, preconditions and steps with an expected outcome. `rehearse init` writes a skeleton that already validates.
2. **Check without executing.** `rehearse check` runs the checks below. All are non-destructive; there is no apply command and no remediation flag.
3. **Score.** Weights: freshness 20, contacts 15, reachability 25, references 20, directory 10, completeness 10. A pass counts 1, a warning 0.5, a failure 0; skipped findings drop out and their weight is shared by the remaining dimensions. Bands: 90–100 Maintained, 75–89.9 Usable with gaps, 50–74.9 Drifting, 25–49.9 Stale, below 25 Not rehearsable.
4. **Report.** Self-contained HTML (no network requests), Markdown and JSON. The JSON repeats the weights, the per-dimension breakdown, every finding and the SHA-256 of each runbook file.

## Key features

- **Checks.** Freshness against the review interval and maximum age; contact format (email shape, phone with a leading `+` and 8 to 15 digits); DNS, TCP and HTTP reachability; local files and links (scanned one level into Markdown and `href` links, optionally confined to a `root`); script syntax; directory groups; completeness; and leftover placeholders from `rehearse init`.
- **Syntax only for scripts.** `python` through `compile()`, `bash` through `bash -n`, PowerShell through `pwsh` and `Parser.ParseFile` with a Windows PowerShell 5.1 fallback on Windows. Scripts are parsed, never run.
- **Offline mode answers only from fixtures.** A target with no fixture fails and never falls through to the network. `clock.today` is honoured only offline, so a pinned date cannot hide a stale review in a live run.
- **Careful live probing.** HEAD requests (a one-byte GET when the server answers 405 or 501), verified TLS, redirects limited to `http` and `https`, environment proxies ignored unless enabled, URLs with embedded credentials rejected at load time.
- **Directory providers.** `none` (every group is a warning), `stub` (for fixtures), `ldap` (read-only through `ldap3`) and `graph` (Microsoft Graph, GET only). The report says when a group was not checked.
- **Regression gate.** `rehearse diff` compares two JSON reports (score and band changes, newly failing and fixed findings). `--baseline` with `--fail-on-regression` exits 1 only when something got worse, so a team can adopt it on old procedures.
- **Tabletop mode.** `rehearse tabletop` walks preconditions and steps and records outcome (`met`, `not_met`, `partial`, `skipped`), notes, prompt answers and time per step. The record is separate from the score: it is what people said, not proof that a restore works.
- **CI templates.** A weekly scheduled workflow and a pull-request workflow (documented in German in the README) that checks runbook changes offline and posts the diff to the job summary.

## Standards and platforms

The reports name these themes so a reviewer can file the artifact, and state the limit next to each:

- **[NIS2 Directive (EU) 2022/2555](https://eur-lex.europa.eu/eli/dir/2022/2555/oj)**, Article 21(2)(b) incident handling and 21(2)(c) business continuity and crisis management.
- **[ISO/IEC 27001:2022](https://www.iso.org/standard/27001) Annex A**: A.5.24, A.5.25, A.5.26, A.5.29, A.5.30 and A.5.37.
- **[BSI IT-Grundschutz-Kompendium](https://www.bsi.bund.de/DE/Themen/Unternehmen-und-Organisationen/Standards-und-Zertifizierung/IT-Grundschutz/IT-Grundschutz-Kompendium/it-grundschutz-kompendium_node.html)**: DER.2.1 Edition 2023 (A3, A9, A14) and DER.4 Edition 2022 (A1, A10, A14). The compendium is under revision, so identifiers must be mapped to the edition you were assessed against.
- **Active Directory (LDAP)**, **Entra ID (Microsoft Graph)**, **GitHub Actions** and editor support through the JSON Schema (Red Hat YAML extension example).
- A dry run shows that the written procedure and its references were checked. It does not show that a restore meets an RTO, that people answer the phone or that a control is implemented, and the README says so.

## Tech stack, tests and CI

Python 3.11 or newer, CLI `rehearse`, version 0.2.0, MIT licensed. The optional `ldap3` dependency comes with the `directory` extra.

`pytest` runs the suite. LDAP and Graph code is tested with stand-in connections and HTTP responses and has not been run against a production directory. GitHub Actions runs the tests, `rehearse demo` and a diff smoke test on Python 3.11, 3.12 and 3.13; a separate workflow runs gitleaks, zizmor and ruff. The tool does not phone home; reports stay in the `--output` directory.

## Limits and next steps

- Live mode is an active probe: DNS, a TCP connection and an HTTP request to every host and URL in the files. Get permission before pointing it at a network.
- Not implemented yet: third-party check plugins through entry points, authenticated HTTP, a CI job that runs LDAP against a local directory container, and phone delivery or mailbox checks (format is as far as v0.1 goes).
- The score is a measure of reference hygiene, not of recoverability.
- The README contrasts it with Rundeck, PagerDuty Runbook Automation, Backstage TechDocs, Chaos Mesh, LitmusChaos, Gremlin, lychee and ansible-lint: it neither runs procedures nor injects faults.
