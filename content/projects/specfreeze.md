---
title: "specfreeze"
description: "Ask design questions first, freeze the interface contract, and reject generated code that drifts from it. A local Python CLI with an offline demo and a static verify gate."
repo: "specfreeze"
lang: "Python"
area: "Operations and developer tooling"
version: "0.2.0"
image: "/images/specfreeze.png"
post: "/posts/specfreeze-freeze-the-interface-before-the-model-writes-code"
weight: 80
---
## The problem

Code language models write plausible code for vague requirements, and the plausible choice is often one you did not make. Ask for "split the bill fairly" and the model has to invent the policy: for 100 cents and 3 people it might return `[33, 33, 33]` and drop a cent, put the leftover on the last share, or add a `mode` parameter nobody requested.

specfreeze asks first, with closed questions: where do leftover cents go, does a negative total raise `ValueError`, does `people < 1` raise `ValueError`? The answers freeze `split_cents(total: int, people: int) -> list[int]`, its error behaviour and its examples. A later repair that adds `*, mode: str = "front"` is rejected because the signature moved. A repair that uses integer division and puts the extra cents on the first shares is kept, because the tests improve and the signature stays.

## Who it is for

Developers who let a code model write or repair functions and want the interface to stay the one they decided on. It is overhead for a one-line change; the README says it earns its keep when the failure mode is "the model picked a reasonable design you did not ask for". The `verify` gate also works on edits made by people or any other tool.

## How it works

1. **Ask.** A decision model answers a catalog of closed questions (`yes_no`, `choice` with 2 to 6 options, `score` with 2 to 5 levels), with follow-ups when an answer or its confidence matches a rule. Low-confidence answers use the catalog's conservative default when one is set. The stage stops at 100 questions.
2. **Spec and freeze.** A decomposition lists the module, constants and functions. The answers are distilled into a specification and a frozen contract (`contract.json`, `contract.md`, `header.py`, `FROZEN`). The digest covers the module name, constants, and each function's signature, errors, examples and calls; loading a contract whose digest does not match is an error.
3. **Build.** One generated function per file, assembled into a module against the frozen header.
4. **Repair.** `fix` runs pytest in a temporary directory with the candidate on `PYTHONPATH`, with `shell=False`. A candidate is kept only when failures go down and passes do not. Signature changes, new public functions and reassigned frozen constants are rejected before tests run. Without `--apply`, an accepted repair is written to `preview/` and `preview.diff`.
5. **Verify.** `specfreeze verify` checks any later edit against the contract.

## Key features

- **A static gate.** `verify` parses the file with `ast`; it never imports or runs it and needs no key or network. It checks signatures, missing, changed or reassigned frozen constants, calls that cannot match a frozen signature, async drift and public names that are not in the contract, with the source line where there is one. Exit 1 reports problems, with Markdown output available. A CI template, `examples/github-actions/contract-gate.yml`, is included.
- **An offline demo.** `specfreeze demo` replays the story with a recorded provider: the first implementation drops the remainder, the first repair adds a parameter and is discarded, the second matches the contract and 10 tests pass. It writes only under its output directory.
- **Question catalogs you can check.** `specfreeze catalog print` outputs the shipped general catalog; `catalog check` validates catalogs before a paid run.
- **Several roles, any endpoint.** Decision, spec and code roles can use different models and URLs. Any OpenAI-compatible chat-completions endpoint works; there is no default URL, key or model, and a missing live setting exits with status 2 before any socket is opened. Retries cover 408, 409, 429 and 5xx responses; a 401 or 403 stops the run.
- **Secrets stay out of the logs.** Keys, and values of environment variables whose names end in `_API_KEY`, `_TOKEN`, `_SECRET` or `_PASSWORD`, are redacted from the generation log and the saved prompts.
- **A complete record of each run** in the output directory: answers with confidence, the contract, one file per generated part, a JSONL log of model calls, redacted prompts and responses, the repair report and a summary.

## Standards and platforms

specfreeze does not map to a compliance framework; it is a developer tool, and the README places it among its neighbours instead:

- **Python 3.11 or newer**, the `ast` module for static checks, **pytest** for the repair loop and **YAML** catalogs (version 1).
- **OpenAI-compatible chat-completions** endpoints for the model roles.
- **GitHub Actions** for the contract gate.
- Compared in the README with Aider, GPT-Engineer, GitHub Spec Kit, MetaGPT and Kiro: it is a local CLI whose contract is enforced by the checker in this repository, not by an editor or by instructions to an agent.

## Tech stack, tests and CI

Python package `specfreeze` (CLI `specfreeze`), version 0.2.0, MIT licensed. The suite uses a fake provider and never uses the network. GitHub Actions runs it on Python 3.11, 3.12 and 3.13, then the offline demo and `specfreeze verify` against the demo output. A separate workflow runs gitleaks, zizmor and ruff.

specfreeze is read-only toward your project until you opt in: it reads the specification, catalog and tests you pass, writes only inside `--out` plus the single path given to `--write`, and generated code runs only when tests run, in a temporary directory. A live command talks only to the endpoint you configured. There is no telemetry.

## Limits and next steps

- A confidence value is whatever the model reports; it is not a calibrated probability.
- Version 0.2 does not edit a frozen header: when a failure says an attribute is missing, specfreeze asks whether the function or the header should change, and choosing the header only records the decision.
- Detection of failures that span several functions uses the traceback span only.
- The header may contain only a module docstring, imports and literal assignments of `UPPER_CASE` names.
- The contract covers signatures, errors, examples and calls, not every behaviour: the tests still have to say what the code must do.
- The roadmap lists the next steps and good first issues.
