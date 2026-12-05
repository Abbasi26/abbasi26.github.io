---
title: "logsieve"
description: "Puts ConfigMgr, Intune and Windows event logs on one timeline, matches known error codes, and redacts identifiers before a report leaves the machine."
repo: "logsieve"
lang: "Python"
area: "Operations and developer tooling"
version: "0.2.0"
image: "/images/logsieve.png"
post: "/posts/logsieve-one-timeline-for-configmgr-intune-and-windows-logs"
weight: 30
---
## The problem

A client cannot install an update. The useful lines are spread across `WUAHandler.log`, `AppEnforce.log`, `IntuneManagementExtension.log` and a Windows Update event. The same lines also name the laptop, the user and the WSUS server, so pasting them into a ticket, a forum or a chat assistant leaks the environment.

logsieve puts the lines on one timeline, matches the codes it knows, and writes a report in which `laptop-07.northwind.example` has become `LS_HOST_2`. The mapping stays in an encrypted vault on the machine.

## Who it is for

Support and endpoint engineers who diagnose Windows Update, ConfigMgr and Intune problems and want to share or archive the result without sharing identifiers. It also suits people who want an offline way to look up an HRESULT with its explanation, checks and public sources.

## How it works

1. **Read.** Files are only read. A directory is walked recursively, and report, vault and key files are skipped so a second run does not ingest its own output. Parsers cover CMTrace / ConfigMgr lines (including UTF-16), the Intune Management Extension logs (same grammar, labelled `ime`), `.evtx` files through python-evtx, exported event XML and CSV, journald JSON lines and plain text.
2. **Redact.** Hostnames, domains, user names, email addresses, IPv4 and IPv6 addresses, SIDs, GUIDs and secret-looking values are replaced with stable tokens such as `LS_HOST_1`, `LS_IPV4_1` or `LS_EMAIL_1`. `--keep-guids` and `--keep-ips` opt out for those two classes; `--hostname` and `--username` add names that never appear in a parsed field.
3. **Match.** A YAML pattern library is applied to the redacted events. Each match carries a confidence, an uncertain flag, public sources, checks and a redacted sample.
4. **Report.** A suspected cause, every matched pattern, checks and the error timeline, as Markdown, HTML and JSON (schema 1), or SARIF 2.1.0 on request.
5. **Leak check.** Before anything is written, every report goes through a check that the original identifiers are absent. If one remains, logsieve refuses, does not print it, and exits 2.
6. **Reveal.** With `--vault`, the mapping is encrypted to disk and `logsieve reveal` turns tokens in an answer back into the real names.

## Key features

- **`logsieve explain CODE|LINE`.** An offline lookup by hex, signed or unsigned decimal, constant name, pattern id, event id or a pasted log line. It prints all forms of the code with the HRESULT facility, then explanation, checks, sources and an uncertainty note. Exit code 1 means the library has no entry, which is not the same as "harmless". `--open` prints only the first source URL.
- **Pattern library for the Windows management stack.** Bundled YAML covers Windows Update, WinHTTP, BITS, Intune, ConfigMgr (MECM) and general HRESULT codes. BITS `0x80200013` (missing HTTP range support) is one example; MSI exit codes only match in exit-status phrasing to avoid false positives.
- **Time windows.** `--since` and `--until` (ISO-8601 UTC) restrict the timeline to an incident window; events without a timestamp are excluded with a warning. `--timeline-limit` caps the error timeline (default 200, 0 is unlimited).
- **Your own patterns.** `logsieve patterns --check` validates YAML (colliding ids, non-https sources, empty explanations, missing or failing `self_test` lines) and exits 1 on a problem, so it fits a CI step. A new built-in code needs a public source URL and a fictional self-test line.
- **Encrypted vault.** The key goes to `<vault>.key` (mode 0600 on POSIX) or, with `LOGSIEVE_VAULT_PASSPHRASE`, PBKDF2-HMAC-SHA256 derives it. The passphrase is never a command-line flag.
- **Optional model, local by default.** Nothing is sent unless you pass `--llm`; the default endpoint is Ollama's OpenAI-compatible API on `127.0.0.1:11434`. `--show-payload` prints exactly what would be sent and opens no socket. The payload is built from the redacted diagnosis, and the same leak check applies.
- **Optional CMTrace Open parser.** `contrib/cmtraceopen-bridge` is a small Rust program around the MIT-licensed `cmtraceopen-parser` crate for more formats (CBS, DISM, Panther, MSI, PSADT and others). It only runs with `--parser cmtraceopen`; the Python package has no Rust dependency.

## Standards and platforms

- **[ConfigMgr](https://learn.microsoft.com/en-us/mem/configmgr/) (MECM) and Intune Management Extension** log formats, **Windows Update, WinHTTP and BITS** error handling, Windows event logs (`.evtx`, event XML, CSV).
- **HRESULT** structure: facility, severity, and the Win32 code inside `0x8007xxxx`.
- **SARIF 2.1.0** for tools that ingest scan results, **JSON schema 1** for tickets and SIEMs.
- Every pattern cites a public source URL. The README states that the library is a subset and that a miss only means the code is not in the file.

## Tech stack, tests and CI

Python 3.11 or newer, package `logsieve`, version 0.2.0, MIT licensed, with a YAML pattern library under `src/logsieve/patterns/library`. No network is needed for the demo, `explain` or the test suite.

`pytest` covers the parsers, a pseudonymisation round trip (original identifiers must not appear in the model payload), the pattern self-tests and the demo. GitHub Actions runs it on Python 3.11, 3.12 and 3.13, checks the library with `logsieve patterns --check`, and runs the demo, `explain` and the JSON report as a smoke test. CI installs from a hash-pinned requirements file. A separate workflow runs gitleaks, zizmor and ruff, and Dependabot updates the Python dependencies weekly. The README documents no telemetry.

## Limits and next steps

The README lists what is not claimed:

- No live event channel, ETW or tail of a growing log.
- Bare `samAccountName` values that never appear in a path, email, `DOMAIN\user` pair or user field are not detected; use `--username`.
- It does not wrap Presidio; the recognizers are written for this log set.
- The HRESULT library is a subset, not a complete catalogue.
- No scored set of bad model advice to regress against, no GUI, no action that changes the endpoint.
- IME logs that are not CMTrace are only handled where they are plain text or JSON.
- The vault passphrase path is PBKDF2, not a memory-hard derivation.

The roadmap lists these and good first issues.
