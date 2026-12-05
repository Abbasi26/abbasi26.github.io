---
title: "endpoint-quorum"
description: "Cross-checks Intune, Entra ID and Defender for Endpoint and reports the devices they disagree about. Read-only, 19 starter rules, offline demo."
repo: "endpoint-quorum"
lang: "PowerShell"
area: "Endpoint management"
version: "0.2.0"
image: "/images/endpoint-quorum.png"
post: "/posts/endpoint-quorum-when-intune-entra-and-defender-disagree"
weight: 10
---
## The problem

Each management console is internally consistent. Intune can still call a laptop compliant while Defender for Endpoint has not seen it for weeks, and Entra ID can keep the device object enabled, so a device-based access rule keeps trusting something nobody has checked. The gap between the three consoles is the signal.

The README's example: `win11-stale-sensor` synced to Intune yesterday and is compliant. Defender last saw it 41 days ago. Entra still has it enabled. Quorum joins the three records on the Entra device id and raises that pair of facts as one finding, with the values from each source side by side.

## Who it is for

Endpoint, identity and security administrators who run Intune, Entra ID and Defender for Endpoint together, and who want a read-only second opinion that does not need a new agent or a new tenant permission to start. It also fits scheduled pipeline runs that should fail when something serious is found.

## How it works

1. **Collect.** Either live and read-only, or from exports you already have. Live collection reads Intune managed devices and Entra devices through Microsoft Graph and Defender machines through the Defender API. Sign-in is delegated (you approve two device codes) or by certificate; there is no client-secret flow and no write scope is ever requested. Offline import takes JSON arrays or raw API pages, gzip-compressed files, or one combined inventory file.
2. **Match.** Records that share an Entra device id form one device (confidence high, score 0.95). A record without an id can join the one cluster with the same hostname and no record from its source yet: exact hostname is medium (0.70), a short name against an FQDN is low (0.45). Two records with different device ids are never merged, even when the hostname matches; they are marked duplicate. A device seen in only one source is uncorroborated.
3. **Evaluate.** Rules are YAML files in `rules/`. A condition combines facts with `all`, `any` and `not`; thresholds live under `parameters`, so changing a number does not touch the engine. `Test-QuorumRule` lints rule files without touching devices: unknown facts, unknown operators, duplicate ids, missing values, and one-word remediation placeholders are rejected.
4. **Report.** HTML, Markdown, CSV and JSON files on the local machine. The Markdown header lists each rule with findings and its severity, ordered by severity and rule id, for copying into tickets. With `-Redact`, hostnames, display names, UPNs and IP addresses become stable tokens for the run; the reversal map stays local.

## Key features

- **Nineteen starter rules, Q001 to Q019.** Q001 to Q012 cross-check device state across the three sources, for example compliant in Intune but silent in Defender (Q001), Defender risk high while Intune says compliant (Q007), an Entra device disabled while Intune says compliant (Q009), or duplicate hostnames (Q006).
- **Directory objects.** Q013 finds dynamic groups and dynamic administrative units whose rule uses `memberOf`, which Microsoft stopped updating on 3 November 2026.
- **Conditional Access.** Q014 and Q015 evaluate policy plans (a preview feature, documented in Microsoft Graph beta only). Q019 checks a saved standalone policy export and reports when it cannot prove that an enabled policy blocks the device-code flow for all users and resources without exclusions or extra filters; matching report-only policies appear as evidence.
- **Entra Agent ID governance.** Q016 to Q018 check an export for a missing enabled lifecycle policy, and for agent identities without a governing policy or without sponsors.
- **Windows Server as its own device class**, so Intune-enrolled preview servers are not treated as clients.
- **Gates for pipelines.** `-FailOnSeverity` and `-FailOnCount` write the report first and then fail the run.
- **`Invoke-QuorumIdentityCheck`.** Offline checks of saved Graph exports for SMS-only and voice-only MFA registrations affected from 1 February 2027, for the `memberOf` retirement, and for Intune Windows security baselines older than 26H2 (`-ExpectedWindowsBaseline`).

## Standards and platforms

- **[Microsoft Intune](https://learn.microsoft.com/en-us/intune/), Entra ID and [Microsoft Defender for Endpoint](https://learn.microsoft.com/en-us/defender-endpoint/microsoft-defender-endpoint)** are the three sources. Requests and the least-privileged read permissions are listed in the README, for example `DeviceManagementManagedDevices.Read.All` for Intune devices and `Machine.Read` on the Defender API.
- **[Microsoft Graph](https://learn.microsoft.com/en-us/graph/overview) v1.0 and beta.** Standalone Conditional Access policies come from v1.0; policy plans exist only in beta and are labelled as a preview in the tool.
- **Microsoft Learn** is cited for the `memberOf` retirement, policy plans, Agent ID lifecycle policies and the Windows Server device signals (Intune SKU numbers and assignment-filter names, Entra and Defender OS platform values).
- It does not claim to map findings to a compliance framework. Findings are contradictions an administrator can check, not control assessments.

## Tech stack, tests and CI

PowerShell module `Quorum` (the repository is named `endpoint-quorum`), with `Public`, `Private` and `Collectors` folders and YAML rule files. Version 0.2.0, MIT licensed. The README documents 134 Pester tests covering matching, rule files, collector normalization, device classification, policy exports, report headers and redaction; they use the demo inventory (51 fictional devices) and small in-memory records and never sign in.

GitHub Actions runs the suite on Ubuntu with PowerShell 7.6 LTS and 7.7, and on Windows with PowerShell 7.6 LTS, 7.7 and Windows PowerShell 5.1. A separate workflow runs gitleaks and zizmor over the repository and its workflows; PSScriptAnalyzer runs in CI as well.

## Limits and next steps

- v0.1 scope is deliberate: no configuration-baseline comparison, no policy as code, no Conditional Access simulation, no MECM. Other tools already cover those.
- Live collection does not read groups, administrative units, Conditional Access objects or agent identities; those rules work on exports you provide.
- Q019 is a conservative signal from the export provided. Blocking the device-code flow can also block legitimate sign-ins, including Quorum's own delegated collection, so usage should be reviewed first.
- **Next:** MECM as a fourth read-only source through the AdminService (0.2), an interactive graph of the matched devices (0.3), and a CVE briefing built from the OS builds already collected (0.4). The roadmap lists small good-first-issues with their tests.
