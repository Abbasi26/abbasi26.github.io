---
title: "secure-app-factory"
description: "A GitHub Actions template and PowerShell 7 module that builds a Windows package only when the installer matches its pinned SHA-256 and signer policy."
repo: "secure-app-factory"
lang: "PowerShell"
area: "Endpoint management"
version: "0.2.0"
image: "/images/secure-app-factory.png"
post: "/posts/secure-app-factory-pinned-win32-packaging-for-intune"
weight: 20
---
## The problem

A packaging script that downloads "the latest 7-Zip" wraps a different file the next time the vendor ships a release. The README works through two real cases. The official 7-Zip 26.04 x64 executable is not Authenticode-signed, so a signature check alone cannot tell a reviewed build from a swapped one; the control that still works is a SHA-256 pin, and `apps/7zip/app.yaml` pins `7z2604-x64.exe` to the digest GitHub publishes for that release asset. Notepad++ 8.9.8.1 is signed, but a signature that is merely valid is not enough after the publisher renews the leaf certificate, so its manifest requires a valid signature whose subject contains `NOTEPAD++` and whose leaf SHA-1 thumbprint matches the reviewed one. A different thumbprint fails the build until someone reviews and updates the manifest.

## Who it is for

Endpoint and packaging engineers who deliver Win32 apps through Intune (or point a ConfigMgr application at a package folder) and who want every installer to be a reviewed, pinned input rather than whatever a download URL serves today. It is a pipeline template for one reviewed installer at a time, not a catalog, an endpoint agent or a management module.

## How it works

1. **Manifest.** `apps/<id>/app.yaml` is a small YAML dialect (maps, lists, strings, booleans, integers); unknown keys, tabs and duplicate keys are rejected. It names the pinned source URL, the SHA-256, the signature policy, install and uninstall commands and a file or registry detection rule. `lock.json` repeats the hash, and when both exist they must agree. A source of type `evergreen` is optional and must still match the pinned version and hash; a newer release is a failure, not a silent upgrade.
2. **Verify.** The installer is downloaded from the pinned https URL (or copied from a fixture in `-Demo`) without being executed. `Test-InstallerTrust` compares the SHA-256 with the manifest and lock and evaluates the Authenticode policy.
3. **Wrap.** `New-PsadtPackage` writes a generated PSAppDeployToolkit script and copies the installer under `Files/`. Only with `-IncludeToolkit` does it fetch the pinned PSAppDeployToolkit 4.1.8 template and check its hash.
4. **Produce evidence.** A CycloneDX 1.6 SBOM, a local provenance record (`secure-app-factory.provenance.v0.1`, explicitly not an in-toto statement or SLSA attestation) and a `REPORT.md` that is written even for a failed run.
5. **Optional, off by default.** `-DownloadContentPrepTool` builds an `.intunewin` with the pinned Microsoft Win32 Content Prep Tool, `-SmokeTest` runs a silent install, detection check and uninstall, and `-Upload` creates the Win32 app through Microsoft Graph.

## Key features

- **Every risky step is a switch.** Downloads of the toolkit and the prep tool, smoke tests, trust-on-first-use pin writing, forced overwrite and Intune upload are each an explicit parameter; the default build is a local package folder plus a preview.
- **Catalog check.** `Test-SafAppCatalog` reviews every `apps/<id>` folder offline and downloads nothing. Errors: schema problems, no SHA-256 pin, a manifest and `lock.json` that disagree. Warnings: version missing from the URL and file name, architecture and file name disagreeing, a signature rule without a leaf thumbprint, a lock recorded for another URL, a fixed drive letter in a path, two apps with the same URL, and committed tool configuration that could run commands (`.mcp.json`, `.cursor/` directories, auto-approval settings in `.vscode/settings.json`). Info: the hash pin is the only control. Output goes to the job summary as a Markdown table, or as JSON.
- **Python startup-hook check.** Python runs every `import` line in a `.pth` file in `site-packages` on each interpreter start. `Test-PythonStartupHook` reads those files as text (it never runs Python), flags the indicator file names from the malicious `agent-framework` 1.26.1 and 1.26.2 PyPI releases (OSV MAL-2026-20101), and allows only executable lines that match setuptools, virtualenv, pywin32 or a name you pass with `-AllowFile`.
- **A pipeline that always reports.** `Invoke-SafPipeline` runs all steps and always attempts to write the report, with catalog findings at the top.
- **Trust-on-first-use is explicit.** `New-SafAppManifest` writes `app.yaml` and a matching `lock.json` for an installer you reviewed, taking the SHA-256 from `-Sha256` (the digest the vendor publishes) or from a file you already downloaded, and refuses to overwrite without `-Force`.

## Standards and platforms

- **[Microsoft Intune Win32 apps](https://learn.microsoft.com/en-us/intune/intune-service/apps/apps-win32-app-management)**, through the Win32 Content Prep Tool (`.intunewin`) and Microsoft Graph (the upload creates a `win32LobApp`, uploads the encrypted content and commits it through Graph beta; it does not create an assignment).
- **[PSAppDeployToolkit](https://psappdeploytoolkit.com/) 4.1.8** as the deployment script framework (LGPL-3.0-or-later, not modified and not stored in the repository).
- **[CycloneDX](https://cyclonedx.org/) 1.6** for the SBOM; Authenticode for signer policy; SHA-256 for pins.
- **Evergreen** as an optional version source, called only when the module is already installed.
- The README compares itself with Winget-AutoUpdate, Evergreen, IntuneWin32App, PSAppDeployToolkit, Chocolatey and Patch My PC and says what it does not take from each.

## Tech stack, tests and CI

PowerShell 7 module `SecureAppFactory` plus scripts (`Invoke-Package.ps1`, `Test-Apps.ps1`, `Test-PythonStartupHooks.ps1`, `Invoke-Tests.ps1`) and two example apps (7-Zip, Notepad++). Version 0.2.0, MIT licensed. PowerShell 7.6 (LTS) or 7.7 is the only requirement for the offline demo, which does not download, install or call Intune. There is no telemetry; data stays in the destination directory you pass. The Pester test files cover the hash pin, signature status, https URL handling, download errors, Evergreen sources, destination safety, file detection, detection retries and delay, timeouts, the `.pth` check and the catalog check.

The `package.yml` workflow runs the suite on PowerShell 7.6 LTS and 7.7 on Ubuntu and Windows, runs the catalog check on every pull request and the offline demo, and builds both example apps on `windows-latest` with the toolkit, the Content Prep Tool and the smoke test. The upload job only runs on a manual dispatch with the upload input set and the Intune secrets present. A separate workflow runs gitleaks, zizmor and PSScriptAnalyzer.

## Limits and next steps

- The upload creates a new Win32 app on every run; it does not update an existing app, does not assign it and does not support certificate authentication for Graph yet (it signs in with a client secret and the application permission `DeviceManagementApps.ReadWrite.All`; if a secret is missing, no Graph call is made).
- CI does not yet validate the generated PSADT script with `-SmokeTest -SmokeTestMode Toolkit`; v0.1's Windows job runs the vendor installer directly.
- No MSI product-code detection, no MECM application object, no timestamp counter-signature checks and no verification of a vendor's published checksum signature.
- It ships two example apps (7-Zip and Notepad++), not a catalog of applications. The roadmap lists these items and good first issues.
