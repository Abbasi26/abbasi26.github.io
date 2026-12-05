---
title: "patchorder"
description: "Which public CVEs apply to the versions you actually run, ranked with CISA KEV, EPSS, CVSS and exposure. Reads a YAML inventory; does not scan."
repo: "patchorder"
lang: "Python"
area: "Security and compliance"
version: "0.2.0"
image: "/images/patchorder.png"
post: "/posts/patchorder-which-cves-hit-the-versions-you-run"
weight: 60
---
## The problem

A vulnerability feed can tell you that something named nginx is having a bad week. It cannot tell you that twelve internet-facing proxies on 1.25.2 are in the vulnerable range and the three you already moved to 1.27.2 are not. Vulnerability-Lookup returns every CVE for a vendor and product, on purpose, and leaves the version filter to the client. That last step is this tool.

Run offline on the fictional Harbor Workshop inventory, the briefing opens with: "Patch nginx 1.25.2 on 12 internet-facing hosts (owner platform). CVE-2023-44487 is listed in CISA KEV (exploited in the wild). NVD marks versions through 1.25.2 as affected (versionEndIncluding). Move to a release newer than 1.25.2. Priority 91.86." The same run reports nginx 1.27.2 as outside that range, and a row whose version is the marketing name `2022` as *not decided*, because comparing the number 2022 with `10.0.20348.2655` would be a false "not affected".

## Who it is for

Administrators and security teams who keep, or can quickly build, a short list of what they run (product, vendor, version, host count, owner, internet-facing or internal) and who need a defensible order for patching without a scanner that needs credentials on the hosts.

## How it works

1. **Inventory.** A YAML file (`patchorder.inventory/v1`): product, vendor, version, count, owner and `exposure` (`internet` or `internal`). `inventory from-csv` converts a CMDB or spreadsheet export, quoting versions so `1.10` stays `1.10`, and `inventory check` lints it offline.
2. **Resolve.** Each row is mapped to CPE candidates with a confidence. You pin the right one with `resolve --write --accept`, which prints the lock file first. The lock stores vendor and product, not the version.
3. **Fetch (live run only).** Per pinned product version: the NVD CVE API 2.0 by `cpeName`, one page of Vulnerability-Lookup `cpesearch` (filtered locally), the CISA KEV JSON catalog once, and the FIRST EPSS API in batches of 100. Responses are cached; requests are spaced to respect the public rate limits; `NVD_API_KEY` raises the NVD limit and is never written to the cache.
4. **Decide.** A local matcher, not the feed, decides affected, not affected or not decided from the published version ranges.
5. **Rank and report.** Every finding prints its priority arithmetic. The briefing is Markdown, HTML, JSON or CSV, with the top actions, new findings since the last run, fixed-version hints and source links.

## Key features

- **Transparent priority, maximum 105.** CISA KEV listing 40 points; EPSS probability × 25; CVSS base score ÷ 10 × 20; exposure 10 for internet-facing and 4 for internal; host count up to 5 on a logarithmic scale; 5 points when a loaded CSAF document marks the exact version `known_affected`.
- **KEV due dates.** Each KEV entry's `dueDate` becomes a signed `kev_days_until_due` (positive: time remains, negative: overdue) in the top actions, Markdown, HTML, JSON and CSV. It does not change the points.
- **Pipeline gates.** `--fail-on` is repeatable: `kev`, `kev-overdue`, `kev-due:N`, `new` (needs `--state`), `internet` and `priority:N`. The briefing is printed either way; a gate exits with code 4.
- **Careful version matching.** NVD start and end bounds (including and excluding), exact CPE versions with update fields (OpenSSH `8.5` update `p1`), CVE List 5 `versions` blocks when NVD has no configuration, Windows builds `10.0.<build>.<ubr>`, and OpenSSH `9.8p1` sorting after `9.8`. A negated CPE node, or an AND configuration that needs a product the row does not name, is *not decided*.
- **Windows device classes.** The optional `device_class` field (`windows` or `windows-server`) stops Intune-managed Windows Server devices sharing CPE candidates with Windows clients.
- **CSAF.** `--csaf` reads CSAF 2.0 documents you already hold (CERT-Bund publishes them); it does not download the large WID feed. `--csaf-provider` only fetches the small provider-metadata document.
- **Safe CSV.** One row per finding, overdue KEV first; cells starting with `=`, `+`, `-` or `@` are prefixed so spreadsheets do not run them as formulas; `--columns` fixes the layout for a ticket import.
- **Optional model summary.** Off unless `--llm`. The request body holds CVE identifiers and description text only (up to 20 CVEs, 1200 characters each), never the inventory; `--llm-preview` prints it without sending. If the endpoint fails, the local briefing is still produced.
- **Windows Autopatch note.** `docs/windows-autopatch.md` explains how a finding such as "update to 10.0.22631.4037 or later" meets Autopatch approval settings; patchorder itself deploys nothing.

## Standards and platforms

- **[CISA Known Exploited Vulnerabilities (KEV)](https://www.cisa.gov/known-exploited-vulnerabilities-catalog)** catalog, including due dates; **[FIRST EPSS](https://www.first.org/epss/)**; **[NVD](https://nvd.nist.gov/)** CVE API 2.0 and its CPE dictionary; **CPE 2.3**; **CVSS** base scores (for example 3.1 vectors); **CVE List 5** records.
- **CSAF 2.0** advisories (CERT-Bund). **Vulnerability-Lookup** (CIRCL) as a second candidate source.
- **Windows** build numbering and **Microsoft Intune** managed Windows Server devices, and **Windows Autopatch** for how fixes are approved.
- The README compares itself with Vulnerability-Lookup, OpenCVE, CVE_Prioritizer, cve-search, osv-scanner and Greenbone Community Edition, and states what each does that patchorder does not.

## Tech stack, tests and CI

Python 3.11 or newer, package `patchorder`, version 0.2.0, MIT licensed. No account, agent, administrator rights or credentials on the inventoried systems are needed; writes happen only with flags (`--output`, `--write`, `--save-state`, cache files during a live run). `patchorder demo` runs offline from bundled recordings and writes nothing without `--output`. There is no telemetry, and the inventory stays on the machine.

Pytest blocks sockets, so the suite never touches the network. GitHub Actions runs it on Python 3.11, 3.12 and 3.13, then the offline demo with `--fail-on kev` (expected to exit 4) and `inventory check` on the example. A separate workflow runs gitleaks, zizmor and ruff, and a manual workflow runs an offline scan example that uploads a CSV artifact. The recorded fixtures carry their capture dates.

## Limits and next steps

- It reads an inventory; it does not scan networks, install updates or discover assets.
- The CPE alias table is a starter set (nginx, OpenSSL, Apache HTTP Server, Tomcat, OpenSSH, PHP, curl, PostgreSQL, MySQL, MariaDB and a handful of Windows releases), not a CPE dictionary. You pin the CPE after looking at the candidates.
- NVD returns at most 2000 matches per page and `--max-pages` defaults to 2; above that the briefing says the middle was not loaded.
- "Not listed in KEV" means not listed in the catalog loaded for this run; EPSS may have no score for a new CVE, in which case the finding has no EPSS points.
- Where NVD has no structured data yet, the matcher does not invent a range. The README's example is a recent CVE where the broader vendor-described range is not in the structured data, so a version outside the official list is reported as outside it.
- Next steps are in the roadmap, with good first issues.
