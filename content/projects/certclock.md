---
title: "certclock"
description: "An agentless certificate expiry radar: TLS endpoints, files, Windows stores, ADCS and Linux hosts on one timeline, including which leaf expires when its CA does."
repo: "certclock"
lang: "Python"
area: "Security and compliance"
version: "0.2.0"
image: "/images/certclock.png"
post: "/posts/certclock-one-timeline-for-every-certificate"
weight: 50
---
## The problem

A gateway certificate expired overnight, and the same certificate was also sitting in a file on a Linux host. It was issued by an internal CA that itself expires in 70 days. A second server certificate still has 200 days left, but clients will stop trusting it when that CA expires. Tools that watch only TLS endpoints, only files, or only the CA each see one piece of this.

Public TLS lifetimes are already down to 200 days (since 15 March 2026) and are scheduled to reach 47 days in 2029. Operations teams page on the 7, 30 and 90 day windows.

## Who it is for

Operations and security teams that run a mix of TLS endpoints, certificate files, Windows certificate stores, an internal Microsoft CA (ADCS) and Linux servers, and that want one timeline, a pipeline gate and an owner per certificate, without installing an agent or a certificate-management platform.

## How it works

1. **Collect.** Collectors read TLS endpoints, certificate files, a read-only PowerShell export of the Windows certificate stores, an ADCS `certutil -view` CSV, and JSON from an Ansible run over Linux files. Remote hosts are collected by a script or playbook and then imported; CertClock does not open WinRM or SSH itself.
2. **Store.** The latest snapshot goes into a local SQLite file. `scan` starts from an empty database; `collect` and `import` replace only that source's rows. It is a snapshot, not a history.
3. **Link.** When one certificate's issuer is another certificate in the inventory, the report says so. Linking prefers the authority key identifier and falls back to a normalised issuer/subject string. If the issuer expires before the leaf, the finding is `issuer_expires_first`.
4. **Report.** `index.html` timeline (expired, 7, 30, 90 days and later), `calendar.ics`, `checkmk.out`, `certclock.prom`, `inventory.json` and `.csv`, a Markdown `report.md` and a `webhook-preview.json` that is not sent.
5. **Gate.** `certclock check` collects ad hoc or reads an existing database, prints what needs attention and sets the exit code: 0 nothing at the failing level, 1 WARN (30 days by default, with `--fail-on warn`), 2 CRIT (7 days or already expired), 3 usage or input error.

## Key features

- **Dependency view.** The report tells you which leaf dies when its CA does, the point of the demo video. A TLS handshake that omitted an intermediate you have is `chain_omits_issuer`.
- **Findings beyond expiry.** `san_mismatch`, `weak_key` (RSA below 2048 bits, EC below 256, any DSA), `sha1`, `self_signed`, `issuer_not_in_inventory` and `long_validity`.
- **Validity limits.** `long_validity` uses your own `max_validity_days` (default 100) and names the CA/Browser Forum limit that applied on the certificate's issue date; for ADCS rows it names the certificate template. The default flags what will no longer be issuable publicly from March 2027.
- **Owners.** `owners.yml` assigns an owner per certificate by first matching rule (`common_name`, `san_suffix`, `issuer_contains`, `source` and more). It is applied when the report is built, so editing it needs no new collection.
- **Checkmk and Prometheus output.** `certclock checkmk` prints local-check lines (WARN at 30 days, CRIT at 7 days or expired; a missing database is state 3, never an empty OK). `certclock.prom` is a textfile for `node_exporter`.
- **GitHub Action and scheduled workflow.** The action writes the Markdown report to the job summary and fails the job on CRIT; `examples/certclock-scheduled-check.yml` is a nightly check.
- **Opt-in webhook.** Generic JSON, Slack or Teams MessageCard. Off by default; `--send` transmits and still prints the preview first. `--only-on-change` notifies when a certificate first reaches WARN or CRIT and when it moves between levels.
- **STARTTLS for mail.** `imap://` checks a mail server's certificate without signing in or reading mail; missing or rejected STARTTLS is reported as a collection gap.
- **Intune Certificate Connector health.** `certclock intune-connector` evaluates an event export (event ID, UTC time, level and log name only, no message text) and returns ok, warning or failure.
- **Ansible collection.** The Linux playbook is also packaged as the collection `abbasi26.certclock` (sources in `ansible/collection`).

## Standards and platforms

- **CA/Browser Forum Baseline Requirements, section 6.3.2, [Ballot SC-081v3](https://cabforum.org/2025/04/11/ballot-sc081v3-introduce-schedule-of-reducing-validity-and-data-reuse-periods/):** 398 days before 15 March 2026, 200 days from that date, 100 days from 15 March 2027 and 47 days from 15 March 2029.
- **Microsoft ADCS** (`certutil -view` CSV, certificate templates), **Windows certificate stores** (opened `ReadOnly` and `OpenExistingOnly`; no private key is exported), **Linux** certificate paths `/etc/ssl` and `/etc/pki` through `openssl`.
- **Microsoft Intune Certificate Connector** events as documented on Microsoft Learn (event source `Microsoft-Intune-CertificateConnectors`).
- **[Checkmk](https://checkmk.com/)** local checks, **Prometheus** textfile format, **iCalendar** reminders (30, 7 and 1 day before expiry), **Ansible**, and **GitHub Actions**.
- TLS chains come from `SSLSocket.get_unverified_chain()` on Python 3.13 or newer and from `openssl s_client -showcerts` on 3.11 and 3.12.

## Tech stack, tests and CI

Python package `certclock` (CLI `certclock`), version 0.2.0, MIT licensed, with a bundled PowerShell collector and a Linux collector script. Collectors are objects with `collect()` and are also registered as `certclock.collectors` entry points.

The pytest suite generates its own certificates and talks only to `127.0.0.1` when it exercises TLS. A Pester 5 test builds a certificate in process and checks that the Windows export contains no private key. GitHub Actions runs the tests on Python 3.11, 3.12 and 3.13, runs `certclock check` against a good and an expiring certificate, and asserts that the failing check fails. A separate workflow runs gitleaks, zizmor and ruff.

Collection never changes a remote system. The only write outside the output directory and the SQLite file is a webhook POST, and only with `--send`. Private keys are ignored, and password-protected PKCS#12 files are skipped, not guessed.

## Limits and next steps

- No renewal, no store changes, no remote remediation, no Kubernetes, and no read-only Intune SCEP/PKCS certificate inventory yet.
- ADCS is a CSV import, not a live CA query.
- Issuer linking can miss a link with unusual DN encodings.
- A TLS stack that cannot show the chain records the leaf and does not claim an intermediate was missing.
- The Checkmk file is local-check text, not a compiled check plugin; webhook delivery is a single POST with no retry.
- **Roadmap:** read-only Intune SCEP/PKCS inventory, an optional WinRM runner for the Windows script, LDAP STARTTLS, `certutil` on a local CA (still read-only) and more than the latest snapshot.
